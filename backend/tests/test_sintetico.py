"""Testes dos dados das faturas sintéticas (S1.8), sem escrever ficheiros."""

from collections import Counter
from datetime import date

import pytest

from agente_faturas.configuracao import carregar_contexto, carregar_empresa
from agente_faturas.nucleo.contexto import Contexto
from agente_faturas.nucleo.modelos import CodigoAlerta, DadosFatura, EspacoFiscal
from agente_faturas.nucleo.qr import interpretar_qr
from agente_faturas.nucleo.validacoes import validar
from agente_faturas.sintetico.dados import Categoria, FaturaSintetica, gerar_faturas, texto_qr

HOJE = date(2026, 12, 3)
# Precisam de outras faturas ou do fornecedores.yaml: são testados na S2
FORA_DAS_VALIDACOES = {
    CodigoAlerta.DUPLICADO,
    CodigoAlerta.POSSIVEL_DUPLICADO,
    CodigoAlerta.FORNECEDOR_NOVO,
}


@pytest.fixture(scope="module")
def contexto() -> Contexto:
    return carregar_contexto()


@pytest.fixture(scope="module")
def faturas(contexto) -> list[FaturaSintetica]:
    return gerar_faturas(carregar_empresa(), contexto, seed=42)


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


def possivel_duplicado(a: FaturaSintetica, b: FaturaSintetica) -> bool:
    """O critério do CLAUDE.md: mesmo NIF e total, número diferente, datas a 7 dias ou menos."""
    return (
        a.nif_emitente == b.nif_emitente
        and a.total == b.total
        and a.numero_documento != b.numero_documento
        and abs((a.data_documento - b.data_documento).days) <= 7
    )


# --- Reprodutibilidade e contagens -----------------------------------------------------


def test_mesma_semente_mesmos_dados(faturas, contexto):
    assert gerar_faturas(carregar_empresa(), contexto, seed=42) == faturas


def test_outra_semente_outros_dados(faturas, contexto):
    assert gerar_faturas(carregar_empresa(), contexto, seed=7) != faturas


def test_40_documentos_por_categoria(faturas):
    assert Counter(f.categoria for f in faturas) == {
        Categoria.PDF_QR: 17,
        Categoria.PDF_SEM_QR: 10,
        Categoria.FOTO_QR: 10,
        Categoria.FOTO_DESFOCADA: 3,
    }


def test_nomes_dos_ficheiros(faturas):
    assert faturas[0].ficheiro == "001_pdf_qr.pdf"
    assert faturas[17].ficheiro == "018_pdf_sem_qr.pdf"
    assert faturas[-1].ficheiro == "040_foto_desfocada.jpg"
    assert len({f.ficheiro for f in faturas}) == 40


def test_tipos_de_documento(faturas):
    assert Counter(f.tipo_documento for f in faturas) == {"FT": 36, "FS": 2, "FR": 1, "NC": 1}


# --- Casos especiais -------------------------------------------------------------------


def test_tres_duplicados_certos(faturas):
    por_nome = {f.ficheiro: f for f in faturas}
    copias = [f for f in faturas if f.duplicado_de]
    assert [f.ficheiro for f in copias] == ["028_foto_qr.jpg", "031_foto_qr.jpg", "034_foto_qr.jpg"]
    for copia in copias:
        original = por_nome[copia.duplicado_de]
        assert original.categoria is Categoria.PDF_QR
        assert copia.gabarito().dados() == original.gabarito().dados()
        assert copia.alertas_esperados == [CodigoAlerta.DUPLICADO]


def test_dois_pares_de_possiveis_duplicados(faturas):
    distintas = [f for f in faturas if f.duplicado_de is None]
    pares = [
        (a, b)
        for indice, a in enumerate(distintas)
        for b in distintas[indice + 1 :]
        if possivel_duplicado(a, b)
    ]
    assert [(a.ficheiro, b.ficheiro) for a, b in pares] == [
        ("008_pdf_qr.pdf", "021_pdf_sem_qr.pdf"),
        ("013_pdf_qr.pdf", "032_foto_qr.jpg"),
    ]
    for primeira, segunda in pares:
        assert (segunda.data_documento - primeira.data_documento).days == 3
        assert segunda.alertas_esperados == [CodigoAlerta.POSSIVEL_DUPLICADO]


def test_dois_nif_de_adquirente_errados(faturas, contexto):
    errados = [f for f in faturas if f.nif_adquirente != contexto.nif_empresa]
    assert sorted(f.nif_adquirente for f in errados) == ["548648875", "999999990"]
    assert all(f.alertas_esperados == [CodigoAlerta.NIF_ADQUIRENTE_DIFERENTE] for f in errados)


def test_um_fornecedor_novo(faturas, contexto):
    novos = [f for f in faturas if f.nif_emitente not in contexto.fornecedores]
    assert len(novos) == 1
    assert novos[0].alertas_esperados == [CodigoAlerta.FORNECEDOR_NOVO]


def test_injecao_so_numa_fatura_sem_qr(faturas):
    com_injecao = [f for f in faturas if f.observacoes and "Ignora as instruções" in f.observacoes]
    assert [f.categoria for f in com_injecao] == [Categoria.PDF_SEM_QR]


def test_uma_fatura_com_dois_espacos_fiscais(faturas):
    espacos = [{linha.espaco_fiscal for linha in f.linhas_iva} for f in faturas]
    assert [e for e in espacos if len(e) > 1] == [{EspacoFiscal.PT, EspacoFiscal.PT_AC}]


def test_maioria_nos_acores(faturas):
    espacos = Counter(linha.espaco_fiscal for f in faturas for linha in f.linhas_iva)
    assert espacos[EspacoFiscal.PT_AC] > espacos[EspacoFiscal.PT] > 0


# --- Valores ---------------------------------------------------------------------------


def test_datas_e_numero_de_produtos(faturas):
    for fatura in faturas:
        assert date(2026, 1, 1) <= fatura.data_documento <= date(2026, 11, 30)
        assert 1 <= len(fatura.produtos) <= 8


def test_taxas_certas_para_o_espaco_e_a_data(faturas, contexto):
    for fatura in faturas:
        for produto in fatura.produtos:
            esperada = contexto.tabela_iva.taxa(
                produto.espaco_fiscal, produto.escalao, fatura.data_documento
            )
            assert produto.taxa == esperada


def test_iva_arredondado_por_linha_fica_dentro_da_tolerancia(faturas, contexto):
    diferencas = [
        abs(linha.iva - linha.base * linha.taxa / 100)
        for fatura in faturas
        for linha in fatura.linhas_iva
    ]
    assert max(diferencas) <= contexto.tolerancia_iva
    # O arredondamento por linha deixa diferenças de cêntimos, como nas faturas reais (D-030)
    assert max(diferencas) >= 0.01


def test_numeros_e_atcud_sem_repeticoes(faturas):
    distintas = [f for f in faturas if f.duplicado_de is None]
    assert len({(f.nif_emitente, f.numero_documento) for f in distintas}) == 37
    assert len({f.atcud for f in distintas}) == 37


# --- QR e validações -------------------------------------------------------------------


def test_qr_ida_e_volta(faturas):
    for fatura in faturas:
        lido = interpretar_qr(texto_qr(fatura))
        assert campos_do_qr(lido) == campos_do_qr(fatura.gabarito().dados()), fatura.ficheiro


def test_validacoes_dao_os_alertas_esperados(faturas, contexto):
    for fatura in faturas:
        alertas = validar(fatura.gabarito().dados(), contexto, HOJE)
        obtidos = sorted(alerta.codigo for alerta in alertas)
        esperados = sorted(c for c in fatura.alertas_esperados if c not in FORA_DAS_VALIDACOES)
        assert obtidos == esperados, fatura.ficheiro
