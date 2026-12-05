"""Leitura do QR code a partir de PDF e de imagens (PLANO.md, S2.2, feita na S1.9).

`paginas_para_imagens` converte o ficheiro em imagens, uma por página, e `ler_qr` procura
nelas o QR da AT. Interpretar o texto do QR é com nucleo/qr.py.
"""

import io
from collections.abc import Callable

import cv2
import numpy as np
import pypdfium2 as pdfium
import zxingcpp
from PIL import Image, ImageOps

from agente_faturas.nucleo.qr import parece_qr_fatura


DPI = 200
_ESCALA = DPI / 72 # o PDF mede em pontos, 72 por polegada
_JPEG = b"\xff\xd8\xff"
_PNG = b"\x89PNG\r\n\x1a\n"


class FormatoNaoSuportado(ValueError):
    """O ficheiro não é PDF, JPEG nem PNG."""


def paginas_para_imagens(conteudo: bytes) -> list[Image.Image]:
    """Uma imagem RGB por página. O formato vê-se pelos primeiros bytes, não pelo nome (D-032)."""
    if conteudo.startswith(b"%PDF-"):
        documento = pdfium.PdfDocument(conteudo)
        return [pagina.render(scale=_ESCALA).to_pil().convert("RGB") for pagina in documento]
    if conteudo.startswith((_JPEG, _PNG)):
        imagem = Image.open(io.BytesIO(conteudo))
        # Os telemóveis gravam a fotografia deitada e indicam no EXIF como a rodar
        return [ImageOps.exif_transpose(imagem).convert("RGB")]
    raise FormatoNaoSuportado(f"Só PDF, JPEG e PNG; os primeiros bytes são {conteudo[:8]!r}")


def ler_qr(imagens: list[Image.Image]) -> str | None:
    """O texto do QR da AT, ou None. Procura na primeira página, na última e nas restantes."""
    for imagem in _ordem_de_procura(imagens):
        texto = _ler_pagina(imagem)
        if texto is not None:
            return texto
    return None


def _ordem_de_procura(imagens: list[Image.Image]) -> list[Image.Image]:
    """[1, 2, 3, 4] passa a [1, 4, 2, 3]: o QR deve estar na primeira ou na última página."""
    if len(imagens) <= 2:
        return list(imagens)
    return [imagens[0], imagens[-1], *imagens[1:-1]]


def _sem_alteracao(cinza: np.ndarray) -> np.ndarray:
    return cinza


def _ampliar_e_limiar(cinza: np.ndarray) -> np.ndarray:
    """QR pequeno (fotografia de pouca resolução): ampliar 2× e só depois pôr a preto e branco."""
    ampliada = cv2.resize(cinza, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return cv2.adaptiveThreshold(
        ampliada, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )


def _contraste_local(cinza: np.ndarray) -> np.ndarray:
    """Pouco contraste (papel cinzento, pouca luz): equalização de contraste local (CLAHE)."""
    return cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(cinza)


# Pela ordem: a primeira que encontrar o QR da AT fica. Cada uma resolve um caso testado (D-033)
VARIANTES: tuple[Callable[[np.ndarray], np.ndarray], ...] = (
    _sem_alteracao,
    _ampliar_e_limiar,
    _contraste_local,
)


def _ler_pagina(imagem: Image.Image) -> str | None:
    cinza = np.asarray(imagem.convert("L"))
    for variante in VARIANTES:
        # Só QR codes: nada de códigos de barras de produtos ou de referências de pagamento
        codigos = zxingcpp.read_barcodes(variante(cinza), formats=zxingcpp.BarcodeFormat.QRCode)
        for codigo in codigos:
            if parece_qr_fatura(codigo.text):
                return codigo.text
    return None
