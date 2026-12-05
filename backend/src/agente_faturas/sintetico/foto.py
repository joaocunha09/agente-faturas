"""Fotografias das faturas sintéticas: uma página de PDF que parece tirada com um telemóvel.

A página passa a imagem com o pypdfium2 (o mesmo caminho que o pipeline vai usar), e o
OpenCV aplica perspetiva, rotação, sombra, desfocagem, ruído e compressão JPEG.
O gerador lê cada fotografia com o zxing: uma foto_qr tem de se ler, uma foto_desfocada
não (D-031). Tudo depende só da semente, por isso a mesma semente dá os mesmos bytes.
"""

import cv2
import numpy as np
import pypdfium2 as pdfium
import zxingcpp

from agente_faturas.nucleo.qr import parece_qr_fatura

ESCALA = 2  # 144 pontos por polegada: o tamanho de uma fotografia de telemóvel recortada
QUALIDADE_JPEG = 80
# Tentativas pela ordem: a primeira que cumprir a condição fica
INTENSIDADES = (1.0, 0.7, 0.4, 0.2)  # foto_qr: cada vez menos distorção até o QR se ler
DESFOCAGENS = (2.0, 3.0, 4.0, 6.0, 8.0, 12.0)  # foto_desfocada: cada vez mais até não se ler


def pagina_em_imagem(pdf: bytes) -> np.ndarray:
    """A primeira página do PDF como imagem RGB (altura × largura × 3)."""
    pagina = pdfium.PdfDocument(pdf)[0]
    return np.asarray(pagina.render(scale=ESCALA).to_pil().convert("RGB"))


def fotografar(
    pagina: np.ndarray, semente: int, intensidade: float, desfocagem: float = 0.0
) -> bytes:
    """Um JPEG da página pousada numa mesa, fotografada de lado e com luz desigual.

    `intensidade` (0 a 1) controla a perspetiva, a rotação, a sombra e o ruído;
    `desfocagem` é o desvio-padrão do desfoque gaussiano, em píxeis.
    """
    rng = np.random.default_rng(semente)
    altura, largura = pagina.shape[:2]

    # Mesa: um fundo acastanhado com textura, 12 % maior do que a página de cada lado
    margem = int(0.12 * max(altura, largura))
    fundo = np.empty((altura + 2 * margem, largura + 2 * margem, 3), dtype=np.float32)
    fundo[:] = (120, 95, 70)
    fundo += rng.normal(0, 12, fundo.shape[:2])[..., None]

    # Perspetiva e rotação: cada canto da página sai do sítio, mais com mais intensidade
    cantos = np.float32([[0, 0], [largura, 0], [largura, altura], [0, altura]])
    desvio = rng.uniform(-0.05, 0.05, cantos.shape) * intensidade * np.float32([largura, altura])
    angulo = np.deg2rad(rng.uniform(-3, 3) * intensidade)
    rotacao = np.float32([[np.cos(angulo), -np.sin(angulo)], [np.sin(angulo), np.cos(angulo)]])
    centro = np.float32([largura / 2, altura / 2])
    destino = (cantos - centro + desvio) @ rotacao.T + centro + margem
    matriz = cv2.getPerspectiveTransform(cantos, destino.astype(np.float32))
    tamanho = (fundo.shape[1], fundo.shape[0])
    papel = cv2.warpPerspective(pagina.astype(np.float32), matriz, tamanho)
    mascara = cv2.warpPerspective(np.ones((altura, largura), np.float32), matriz, tamanho)
    imagem = papel * mascara[..., None] + fundo * (1 - mascara[..., None])

    # Sombra: a luz cai numa direção ao acaso, de 100 % até (1 - 0,35 × intensidade)
    direcao = rng.uniform(0, 2 * np.pi)
    ys, xs = np.mgrid[0 : tamanho[1], 0 : tamanho[0]].astype(np.float32)
    projecao = xs * np.cos(direcao) + ys * np.sin(direcao)
    projecao = (projecao - projecao.min()) / (projecao.max() - projecao.min())
    imagem *= (1 - 0.35 * intensidade * projecao)[..., None]

    if desfocagem > 0:
        imagem = cv2.GaussianBlur(imagem, (0, 0), desfocagem)
    imagem += rng.normal(0, 6 * intensidade, imagem.shape)

    bgr = cv2.cvtColor(np.clip(imagem, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    sucesso, jpeg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, QUALIDADE_JPEG])
    if not sucesso:
        raise RuntimeError("O OpenCV não conseguiu codificar o JPEG")
    return jpeg.tobytes()


def ler_codigos(jpeg: bytes) -> list[str]:
    """O texto de todos os códigos que o zxing encontra na imagem."""
    imagem = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    return [codigo.text for codigo in zxingcpp.read_barcodes(imagem)]


def foto_legivel(pdf: bytes, texto_qr: str, semente: int) -> bytes:
    """Uma foto_qr: a mais distorcida das INTENSIDADES em que o QR ainda se lê por inteiro."""
    pagina = pagina_em_imagem(pdf)
    for intensidade in INTENSIDADES:
        jpeg = fotografar(pagina, semente, intensidade)
        if texto_qr in ler_codigos(jpeg):
            return jpeg
    raise RuntimeError(f"O QR não se lê em nenhuma intensidade (semente {semente})")


def foto_desfocada(pdf: bytes, semente: int) -> bytes:
    """Uma foto_desfocada: a menos desfocada das DESFOCAGENS em que o QR já não se lê."""
    pagina = pagina_em_imagem(pdf)
    for desfocagem in DESFOCAGENS:
        jpeg = fotografar(pagina, semente, intensidade=1.0, desfocagem=desfocagem)
        if not any(parece_qr_fatura(texto) for texto in ler_codigos(jpeg)):
            return jpeg
    raise RuntimeError(f"O QR ainda se lê com a desfocagem máxima (semente {semente})")
