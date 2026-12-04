"""Desenho das faturas sintéticas em PDF, com o reportlab.

Três layouts com QR (0, 1 e 2) e um de fatura de tipografia, sem QR (LAYOUT_MANUAL).
"""

from decimal import Decimal
from io import BytesIO
from typing import NamedTuple

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import Color, HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from agente_faturas.sintetico.dados import LAYOUT_MANUAL, FaturaSintetica, texto_qr

LARGURA, ALTURA = A4
MARGEM = 18 * mm
TAMANHO_QR = 32 * mm  # a AT pede pelo menos 30 mm (docs/REGRAS_AT.md, secção 1)
AVISO = "Documento fictício, gerado para testes do projeto agente-faturas."

NOMES_TIPO = {
    "FT": "Fatura",
    "FS": "Fatura simplificada",
    "FR": "Fatura-recibo",
    "NC": "Nota de crédito",
}
NOMES_ESPACO = {"PT": "Continente", "PT-AC": "Açores", "PT-MA": "Madeira"}
NEGRITO = {"Helvetica": "Helvetica-Bold", "Times-Roman": "Times-Bold", "Courier": "Courier-Bold"}


class Estilo(NamedTuple):
    cor: Color  # cor de destaque
    faixa: bool  # cabeçalho numa faixa colorida
    qr_a_direita: bool  # QR no canto inferior direito (senão, à esquerda)
    fonte: str
    corpo: float  # tamanho da letra do texto


ESTILOS = (
    Estilo(HexColor("#1f4e79"), faixa=False, qr_a_direita=False, fonte="Helvetica", corpo=9),
    Estilo(HexColor("#2e7d32"), faixa=True, qr_a_direita=True, fonte="Helvetica", corpo=9),
    Estilo(HexColor("#7b1fa2"), faixa=False, qr_a_direita=True, fonte="Times-Roman", corpo=10),
)
ESTILO_MANUAL = Estilo(black, faixa=False, qr_a_direita=False, fonte="Courier", corpo=9)


def euros(valor: Decimal) -> str:
    """Decimal('1234.5') → '1 234,50 €' (formato português)."""
    texto = f"{valor:,.2f}"  # '1,234.50'
    return texto.replace(",", " ").replace(".", ",") + " €"


def desenhar_pdf(fatura: FaturaSintetica) -> bytes:
    """O PDF de uma página da fatura, sempre com os mesmos bytes para os mesmos dados."""
    buffer = BytesIO()
    # invariant: sem a data de criação nem um identificador aleatório (D-029)
    canvas = Canvas(buffer, pagesize=A4, invariant=True)
    if fatura.layout == LAYOUT_MANUAL:
        _desenhar(canvas, fatura, ESTILO_MANUAL, com_qr=False)
    else:
        _desenhar(canvas, fatura, ESTILOS[fatura.layout], com_qr=True)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _desenhar(canvas: Canvas, fatura: FaturaSintetica, estilo: Estilo, com_qr: bool) -> None:
    fonte, negrito, corpo = estilo.fonte, NEGRITO[estilo.fonte], estilo.corpo
    topo = ALTURA - MARGEM

    # Cabeçalho: emitente à esquerda, documento à direita
    if estilo.faixa:
        canvas.setFillColor(estilo.cor)
        canvas.rect(0, ALTURA - 38 * mm, LARGURA, 38 * mm, fill=1, stroke=0)
        canvas.setFillColor(white)
    else:
        canvas.setFillColor(estilo.cor)
    canvas.setFont(negrito, 14)
    canvas.drawString(MARGEM, topo, fatura.fornecedor_nome)
    canvas.setFont(fonte, corpo)
    canvas.drawString(MARGEM, topo - 6 * mm, fatura.morada_emitente)
    canvas.drawString(MARGEM, topo - 11 * mm, f"NIF: {fatura.nif_emitente}")
    canvas.setFont(negrito, 13)
    canvas.drawRightString(LARGURA - MARGEM, topo, NOMES_TIPO[fatura.tipo_documento])
    canvas.setFont(fonte, corpo)
    canvas.drawRightString(LARGURA - MARGEM, topo - 6 * mm, f"N.º {fatura.numero_documento}")
    canvas.drawRightString(
        LARGURA - MARGEM, topo - 11 * mm, f"Data: {fatura.data_documento:%d/%m/%Y}"
    )
    if not com_qr:
        # Numa fatura de tipografia o ATCUD vem impresso no cabeçalho
        canvas.drawRightString(LARGURA - MARGEM, topo - 16 * mm, f"ATCUD: {fatura.atcud}")

    # Cliente
    canvas.setFillColor(black)
    y = ALTURA - 52 * mm
    canvas.setFont(negrito, corpo)
    canvas.drawString(MARGEM, y, "Cliente")
    canvas.setFont(fonte, corpo)
    canvas.drawString(MARGEM, y - 5 * mm, fatura.adquirente_nome)
    canvas.drawString(MARGEM, y - 10 * mm, fatura.morada_adquirente)
    canvas.drawString(MARGEM, y - 15 * mm, f"NIF: {fatura.nif_adquirente}")

    y = _tabela_produtos(canvas, fatura, estilo, ALTURA - 80 * mm)
    y = _resumo_iva(canvas, fatura, estilo, y - 8 * mm)
    y = _totais(canvas, fatura, estilo, y - 6 * mm)
    if fatura.observacoes:
        canvas.setFont(fonte, corpo)
        canvas.drawString(MARGEM, y - 8 * mm, f"Observações: {fatura.observacoes}")

    if com_qr:
        # O ATCUD fica imediatamente antes do QR (docs/REGRAS_AT.md, secção 1)
        x = LARGURA - MARGEM - TAMANHO_QR if estilo.qr_a_direita else MARGEM
        y_qr = 22 * mm
        canvas.setFont(negrito, corpo)
        canvas.drawString(x, y_qr + TAMANHO_QR + 5 * mm, f"ATCUD: {fatura.atcud}")
        _qr(canvas, texto_qr(fatura), x, y_qr)
        rodape = (
            f"{fatura.hash_qr} - Processado por programa certificado n.º {fatura.certificado}/AT"
        )
    else:
        rodape = "Impresso em tipografia autorizada: Tipografia Fictícia, Lda., autorização n.º 123"
    canvas.setFont(fonte, 7)
    canvas.drawCentredString(LARGURA / 2, 14 * mm, rodape)
    canvas.drawCentredString(LARGURA / 2, 10 * mm, AVISO)


def _tabela_produtos(canvas: Canvas, fatura: FaturaSintetica, estilo: Estilo, y: float) -> float:
    """Desenha a tabela dos produtos a partir da altura `y`; devolve a altura onde acabou."""
    fonte, negrito, corpo = estilo.fonte, NEGRITO[estilo.fonte], estilo.corpo
    colunas = (115 * mm, 145 * mm, 160 * mm, LARGURA - MARGEM)  # Qtd., Preço, IVA, Valor
    canvas.setFont(negrito, corpo)
    canvas.drawString(MARGEM, y, "Descrição")
    for x, titulo in zip(colunas, ("Qtd.", "Preço unit.", "IVA", "Valor"), strict=True):
        canvas.drawRightString(x, y, titulo)
    canvas.setStrokeColor(estilo.cor)
    canvas.line(MARGEM, y - 2 * mm, LARGURA - MARGEM, y - 2 * mm)

    canvas.setFont(fonte, corpo)
    for produto in fatura.produtos:
        y -= 6 * mm
        valores = (
            f"{produto.quantidade} {produto.unidade}",
            euros(produto.preco_unitario),
            f"{produto.taxa} %",
            euros(produto.base),
        )
        canvas.drawString(MARGEM, y, produto.descricao)
        for x, valor in zip(colunas, valores, strict=True):
            canvas.drawRightString(x, y, valor)
    canvas.line(MARGEM, y - 3 * mm, LARGURA - MARGEM, y - 3 * mm)
    return y - 3 * mm


def _resumo_iva(canvas: Canvas, fatura: FaturaSintetica, estilo: Estilo, y: float) -> float:
    """Uma linha por espaço fiscal e taxa: base e IVA."""
    fonte, negrito, corpo = estilo.fonte, NEGRITO[estilo.fonte], estilo.corpo
    canvas.setFont(negrito, corpo)
    canvas.drawString(MARGEM, y, "Resumo do IVA")
    canvas.drawRightString(115 * mm, y, "Base")
    canvas.drawRightString(145 * mm, y, "IVA")
    canvas.setFont(fonte, corpo)
    for linha in fatura.linhas_iva:
        y -= 5 * mm
        taxa = "Isento" if linha.taxa == 0 else f"{linha.taxa} %"
        canvas.drawString(MARGEM, y, f"{NOMES_ESPACO[linha.espaco_fiscal]}: {taxa}")
        canvas.drawRightString(115 * mm, y, euros(linha.base))
        canvas.drawRightString(145 * mm, y, euros(linha.iva))
    return y


def _totais(canvas: Canvas, fatura: FaturaSintetica, estilo: Estilo, y: float) -> float:
    fonte, negrito, corpo = estilo.fonte, NEGRITO[estilo.fonte], estilo.corpo
    linhas = (
        ("Total ilíquido", fatura.total - fatura.total_impostos, fonte),
        ("Total do IVA", fatura.total_impostos, fonte),
        ("Total a pagar", fatura.total, negrito),
    )
    for titulo, valor, letra in linhas:
        canvas.setFont(letra, corpo + 1)
        canvas.drawRightString(160 * mm, y, titulo)
        canvas.drawRightString(LARGURA - MARGEM, y, euros(valor))
        y -= 5 * mm
    return y


def _qr(canvas: Canvas, texto: str, x: float, y: float) -> None:
    """O QR com correção de erros M (especificação da AT), vetorial, com TAMANHO_QR de lado."""
    widget = QrCodeWidget(texto, barLevel="M", barBorder=0)
    x1, y1, x2, y2 = widget.getBounds()
    escala_x, escala_y = TAMANHO_QR / (x2 - x1), TAMANHO_QR / (y2 - y1)
    desenho = Drawing(TAMANHO_QR, TAMANHO_QR, transform=[escala_x, 0, 0, escala_y, 0, 0])
    desenho.add(widget)
    renderPDF.draw(desenho, canvas, x, y)
