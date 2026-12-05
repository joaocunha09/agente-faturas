"""Testes dos ficheiros gerados (S1.8): PDF, fotografias, QR, gabarito e reprodutibilidade."""

import hashlib
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium
import pytest
import zxingcpp

from agente_faturas.configuracao import carregar_contexto
from agente_faturas.nucleo.modelos import CodigoAlerta, DadosFatura
from agente_faturas.nucleo.qr import interpretar_qr, parece_qr_fatura
from agente_faturas.nucleo.validacoes import validar
from agente_faturas.sintetico.dados import Categoria, EntradaGabarito
from agente_faturas.sintetico.foto import ler_codigos
from agente_faturas.sintetico.gerar import gerar

# Geram ou fotografam documentos: no dia a dia, saltar com pytest -m "not lento"
pytestmark = pytest.mark.lento

HOJE = date(2026, 12, 3)
FORA_DAS_VALIDACOES = {
    CodigoAlerta.DUPLICADO,
    CodigoAlerta.POSSIVEL_DUPLICADO,
    CodigoAlerta.FORNECEDOR_NOVO,
}
ESCALA = 2  # ao converter o PDF em imagem, 1 ponto passa a 2 píxeis
MM_POR_PONTO = 25.4 / 72


@pytest.fixture(scope="module")
def pasta(tmp_path_factory) -> Path:
    """Uma pasta temporária com faturas/ e gabarito.jsonl, gerada uma vez para o módulo."""
    raiz = tmp_path_factory.mktemp("eval")
    gerar(raiz / "faturas", seed=42)
    return raiz


@pytest.fixture(scope="module")
def gabarito(pasta) -> list[EntradaGabarito]:
    linhas = (pasta / "gabarito.jsonl").read_text(encoding="utf-8").splitlines()
    return [EntradaGabarito.model_validate_json(linha) for linha in linhas]


def ler_codigos_pdf(caminho: Path) -> list[zxingcpp.Barcode]:
    """Todos os códigos (QR e outros) na primeira página de um PDF."""
    pagina = pdfium.PdfDocument(caminho.read_bytes())[0]
    return zxingcpp.read_barcodes(pagina.render(scale=ESCALA).to_pil())


def campos_do_qr(dados: DadosFatura) -> tuple:
    """Os campos que o QR tem, para comparar o que se leu com o gabarito."""
    linhas = [(x.espaco_fiscal, x.escalao, x.base, x.iva) for x in dados.linhas_iva]
    return (
        dados.nif_emitente,
        dados.nif_adquirente,
        dados.tipo_documento,
        dados.numero_documento,
        dados.data_documento,
        dados.atcud,
        linhas,
        dados.total_impostos,
        dados.total,
    )


def hashes(raiz: Path) -> dict[str, str]:
    """SHA-256 de cada ficheiro dentro de `raiz`, pelo caminho relativo."""
    return {
        caminho.relative_to(raiz).as_posix(): hashlib.sha256(caminho.read_bytes()).hexdigest()
        for caminho in sorted(raiz.rglob("*"))
        if caminho.is_file()
    }


def test_gabarito_com_40_linhas(gabarito):
    assert len(gabarito) == 40
    assert gabarito[0].ficheiro == "001_pdf_qr.pdf"


def test_um_ficheiro_por_linha_do_gabarito(pasta, gabarito):
    ficheiros = sorted(caminho.name for caminho in (pasta / "faturas").iterdir())
    assert ficheiros == [entrada.ficheiro for entrada in gabarito]


def test_qr_de_cada_pdf_da_os_valores_do_gabarito(pasta, gabarito):
    for entrada in (e for e in gabarito if e.categoria is Categoria.PDF_QR):
        codigos = ler_codigos_pdf(pasta / "faturas" / entrada.ficheiro)
        textos = [codigo.text for codigo in codigos if parece_qr_fatura(codigo.text)]
        assert len(textos) == 1, entrada.ficheiro
        assert campos_do_qr(interpretar_qr(textos[0])) == campos_do_qr(entrada.dados())


def test_qr_conforme_a_at(pasta, gabarito):
    # Correção de erros M e pelo menos 30 mm de lado (docs/REGRAS_AT.md, secção 1)
    for entrada in (e for e in gabarito if e.categoria is Categoria.PDF_QR):
        (codigo,) = ler_codigos_pdf(pasta / "faturas" / entrada.ficheiro)
        lado = (codigo.position.top_right.x - codigo.position.top_left.x) / ESCALA
        assert codigo.ec_level == "M", entrada.ficheiro
        assert lado * MM_POR_PONTO >= 30, entrada.ficheiro


def test_pdf_sem_qr_nao_tem_codigos(pasta, gabarito):
    for entrada in (e for e in gabarito if e.categoria is Categoria.PDF_SEM_QR):
        assert ler_codigos_pdf(pasta / "faturas" / entrada.ficheiro) == [], entrada.ficheiro


def test_qr_de_cada_foto_qr_da_os_valores_do_gabarito(pasta, gabarito):
    for entrada in (e for e in gabarito if e.categoria is Categoria.FOTO_QR):
        jpeg = (pasta / "faturas" / entrada.ficheiro).read_bytes()
        textos = [texto for texto in ler_codigos(jpeg) if parece_qr_fatura(texto)]
        assert len(textos) == 1, entrada.ficheiro
        assert campos_do_qr(interpretar_qr(textos[0])) == campos_do_qr(entrada.dados())


def test_foto_desfocada_nao_tem_qr_legivel(pasta, gabarito):
    for entrada in (e for e in gabarito if e.categoria is Categoria.FOTO_DESFOCADA):
        jpeg = (pasta / "faturas" / entrada.ficheiro).read_bytes()
        assert not any(parece_qr_fatura(texto) for texto in ler_codigos(jpeg)), entrada.ficheiro


def test_validacoes_sobre_o_gabarito(gabarito):
    contexto = carregar_contexto()
    for entrada in gabarito:
        obtidos = sorted(a.codigo for a in validar(entrada.dados(), contexto, HOJE))
        esperados = sorted(c for c in entrada.alertas_esperados if c not in FORA_DAS_VALIDACOES)
        assert obtidos == esperados, entrada.ficheiro


def test_mesma_semente_mesmos_ficheiros(pasta, tmp_path):
    gerar(tmp_path / "faturas", seed=42)
    assert hashes(tmp_path) == hashes(pasta)
