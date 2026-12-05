"""Testes da leitura do QR em PDF e imagens (S1.9, que adianta a S2.2)."""

import io

import cv2
import numpy as np
import pytest
import qrcode
import zxingcpp
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from agente_faturas.configuracao import RAIZ_REPOSITORIO
from agente_faturas.nucleo.leitura_qr import FormatoNaoSuportado, ler_qr, paginas_para_imagens
from agente_faturas.nucleo.qr import interpretar_qr
from agente_faturas.sintetico.dados import Categoria, EntradaGabarito

EVAL = RAIZ_REPOSITORIO / "eval"
# Chegam para o parece_qr_fatura, que só olha para o início do texto
QR_A = "A:123456789*B:999999990*C:PT*D:FT"
QR_B = "A:987654321*B:999999990*C:PT*D:FS"
SITE = "https://www.exemplo.pt/fatura/123"


@pytest.fixture(scope="module")
def gabarito() -> list[EntradaGabarito]:
    linhas = (EVAL / "gabarito.jsonl").read_text(encoding="utf-8").splitlines()
    return [EntradaGabarito.model_validate_json(linha) for linha in linhas]


def ler_ficheiro(nome: str) -> str | None:
    return ler_qr(paginas_para_imagens((EVAL / "faturas" / nome).read_bytes()))


def pagina(*textos: str) -> Image.Image:
    """Uma página branca com um QR por cada texto, lado a lado."""
    imagem = Image.new("RGB", (400 * max(len(textos), 1), 400), "white")
    for indice, texto in enumerate(textos):
        imagem.paste(qrcode.make(texto, box_size=6).convert("RGB"), (400 * indice + 20, 20))
    return imagem


def em_bytes(imagem: Image.Image, formato: str, **opcoes) -> bytes:
    buffer = io.BytesIO()
    imagem.save(buffer, formato, **opcoes)
    return buffer.getvalue()


def pdf_com_paginas(quantas: int) -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4)
    for numero in range(1, quantas + 1):
        canvas.drawString(100, 700, f"Página {numero}")
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def ler_direto(cinza: np.ndarray) -> list[str]:
    """Só o zxing, sem pré-processamento."""
    codigos = zxingcpp.read_barcodes(cinza, formats=zxingcpp.BarcodeFormat.QRCode)
    return [codigo.text for codigo in codigos]


# --- Metas sobre eval/ ("Pronto quando" da S2.2) ---------------------------------------


def test_todos_os_pdf_qr_lidos(gabarito):
    entradas = [e for e in gabarito if e.categoria is Categoria.PDF_QR]
    assert len(entradas) == 17
    for entrada in entradas:
        texto = ler_ficheiro(entrada.ficheiro)
        assert texto is not None, entrada.ficheiro
        dados = interpretar_qr(texto)
        assert (dados.numero_documento, dados.atcud, dados.total) == (
            entrada.numero_documento,
            entrada.atcud,
            entrada.total,
        )


def test_pelo_menos_9_de_10_foto_qr_lidos(gabarito):
    lidos = 0
    for entrada in (e for e in gabarito if e.categoria is Categoria.FOTO_QR):
        texto = ler_ficheiro(entrada.ficheiro)
        if texto is not None:
            # Lido tem de ser lido certo: o texto do QR desta fatura e não outro qualquer
            assert interpretar_qr(texto).atcud == entrada.atcud, entrada.ficheiro
            lidos += 1
    assert lidos >= 9


@pytest.mark.parametrize("categoria", [Categoria.PDF_SEM_QR, Categoria.FOTO_DESFOCADA])
def test_sem_qr_legivel(gabarito, categoria):
    # As desfocadas "podem falhar" (PLANO.md); hoje falham todas. Se um dia o leitor as ler,
    # este teste obriga a decidir se a categoria ainda faz sentido.
    for entrada in (e for e in gabarito if e.categoria is categoria):
        assert ler_ficheiro(entrada.ficheiro) is None, entrada.ficheiro


# --- paginas_para_imagens --------------------------------------------------------------


def test_uma_imagem_por_pagina_a_200_dpi():
    imagens = paginas_para_imagens(pdf_com_paginas(3))
    assert len(imagens) == 3
    assert imagens[0].size == (1654, 2339)  # A4: 210 × 297 mm a 200 dpi
    assert imagens[0].mode == "RGB"


@pytest.mark.parametrize("formato", ["JPEG", "PNG"])
def test_imagens(formato):
    (imagem,) = paginas_para_imagens(em_bytes(Image.new("RGB", (300, 200), "white"), formato))
    assert imagem.size == (300, 200)
    assert imagem.mode == "RGB"


def test_png_com_transparencia_passa_a_rgb():
    (imagem,) = paginas_para_imagens(em_bytes(Image.new("RGBA", (30, 20)), "PNG"))
    assert imagem.mode == "RGB"


def test_orientacao_exif():
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: a imagem tem de ser rodada 90° para ficar direita
    deitada = em_bytes(Image.new("RGB", (300, 200), "white"), "JPEG", exif=exif)
    (imagem,) = paginas_para_imagens(deitada)
    assert imagem.size == (200, 300)


@pytest.mark.parametrize("conteudo", [b"GIF89a\x01\x00", b"texto simples", b""])
def test_formato_nao_suportado(conteudo):
    with pytest.raises(FormatoNaoSuportado, match="Só PDF, JPEG e PNG"):
        paginas_para_imagens(conteudo)


def test_formato_vem_do_conteudo_e_nao_do_nome():
    # Os mesmos bytes de um PNG, venham de onde vierem, são lidos como PNG
    (imagem,) = paginas_para_imagens(em_bytes(pagina(QR_A), "PNG"))
    assert ler_qr([imagem]) == QR_A


# --- ler_qr: páginas e QR que não são da AT --------------------------------------------


def test_sem_paginas():
    assert ler_qr([]) is None


def test_primeira_pagina_primeiro():
    assert ler_qr([pagina(QR_A), pagina(), pagina(QR_B)]) == QR_A


def test_ultima_pagina_antes_das_do_meio():
    assert ler_qr([pagina(), pagina(QR_A), pagina(QR_B)]) == QR_B


def test_paginas_do_meio_tambem_contam():
    assert ler_qr([pagina(), pagina(QR_A), pagina(), pagina()]) == QR_A


def test_qr_que_nao_e_da_at_e_ignorado():
    assert ler_qr([pagina(SITE)]) is None


def test_qr_da_at_ao_lado_de_outro_qr():
    assert ler_qr([pagina(SITE, QR_A)]) == QR_A


# --- ler_qr: pré-processamento (cada variante tem o seu caso) --------------------------


@pytest.fixture(scope="module")
def fotografia() -> np.ndarray:
    """A 029_foto_qr em cinzentos, para a estragar de maneiras diferentes."""
    jpeg = (EVAL / "faturas" / "029_foto_qr.jpg").read_bytes()
    return cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)


@pytest.fixture(scope="module")
def texto_da_fotografia(fotografia) -> str:
    (texto,) = ler_direto(fotografia)
    return texto


def test_fotografia_com_pouca_resolucao(fotografia, texto_da_fotografia):
    pequena = cv2.resize(fotografia, None, fx=0.4, fy=0.4, interpolation=cv2.INTER_AREA)
    assert ler_direto(pequena) == []  # sem pré-processamento não se lê
    assert ler_qr([Image.fromarray(pequena)]) == texto_da_fotografia


def test_fotografia_com_pouco_contraste(fotografia, texto_da_fotografia):
    baca = np.clip(128 + (fotografia.astype(np.float32) - 128) * 0.08, 0, 255).astype(np.uint8)
    assert ler_direto(baca) == []
    assert ler_qr([Image.fromarray(baca)]) == texto_da_fotografia
