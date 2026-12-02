"""Testes das validações (S1.7): cada alerta tem um caso que o provoca e um que não."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from agente_faturas.configuracao import carregar_tabela_iva
from agente_faturas.nucleo.contexto import Contexto
from agente_faturas.nucleo.modelos import CodigoAlerta, DadosFatura, LinhaIVA, Severidade
from agente_faturas.nucleo.qr import interpretar_qr
from agente_faturas.nucleo.validacoes import validar

HOJE = date(2026, 12, 2)
NIF_EMPRESA = "509999999"  # fictício, com dígito de controlo válido
NIF_FORNECEDOR = "123456789"  # o do exemplo da AT (docs/REGRAS_AT.md)
OUTRO_NIF = "501234560"  # fictício, válido, mas não é o da empresa

# Exemplo 1 da especificação técnica da AT (o mesmo de test_qr.py)
EXEMPLO_AT = (
    "A:123456789*B:999999990*C:PT*D:FT*E:N*F:20191231*G:FT AB2019/0035*H:CSDF7T5H-0035"
    "*I1:PT*I2:12000.00*I3:15000.00*I4:900.00*I5:50000.00*I6:6500.00*I7:80000.00*I8:18400.00"
    "*J1:PT-AC*J2:10000.00*J3:25000.56*J4:1000.02*J5:75000.00*J6:6750.00*J7:100000.00"
    "*J8:18000.00*K1:PT-MA*K2:5000.00*K3:12500.00*K4:625.00*K5:25000.00*K6:3000.00"
    "*K7:40000.00*K8:8800.00*L:100.00*M:25.00*N:64000.02*O:513600.58*P:100.00*Q:kLp0*R:9999"
    "*S:TB;PT00000000000000000000000;513500.58"
)

C = CodigoAlerta


@pytest.fixture(scope="module")
def contexto() -> Contexto:
    return Contexto(nif_empresa=NIF_EMPRESA, tabela_iva=carregar_tabela_iva())


def linha(base="100.00", iva="16.00", espaco="PT-AC", escalao="normal") -> LinhaIVA:
    return LinhaIVA(espaco_fiscal=espaco, escalao=escalao, base=Decimal(base), iva=Decimal(iva))


def fatura(linhas=None, **alteracoes) -> DadosFatura:
    """Uma fatura correta (nenhum alerta). Os totais são calculados a partir das linhas.

    `alteracoes` muda os campos que cada teste quer estragar.
    """
    linhas = [linha()] if linhas is None else linhas
    impostos = sum((x.iva for x in linhas), Decimal("0"))
    campos = {
        "tipo_documento": "FT",
        "nif_emitente": NIF_FORNECEDOR,
        "nif_adquirente": NIF_EMPRESA,
        "numero_documento": "FT A/1",
        "data_documento": date(2026, 11, 20),
        "atcud": "ABCD1234-1",
        "linhas_iva": linhas,
        "total_impostos": impostos,
        "total": sum((x.base for x in linhas), Decimal("0")) + impostos,
        **alteracoes,
    }
    return DadosFatura(**campos)


def codigos(dados: DadosFatura, contexto: Contexto, hoje: date = HOJE) -> list[CodigoAlerta]:
    return [alerta.codigo for alerta in validar(dados, contexto, hoje)]


# --- Sem alertas -----------------------------------------------------------------------


def test_fatura_correta_nao_tem_alertas(contexto):
    assert validar(fatura(), contexto, HOJE) == []


def test_exemplo_oficial_da_at_nao_tem_alertas():
    # "Pronto quando" do PLANO.md: com a empresa = 999999990 e as taxas de 2019
    contexto_at = Contexto(nif_empresa="999999990", tabela_iva=carregar_tabela_iva())
    assert validar(interpretar_qr(EXEMPLO_AT), contexto_at, HOJE) == []


def test_fatura_vazia_so_tem_os_alertas_de_falta(contexto):
    # Regra geral: sem dados, a regra não corre. Exceções: NIF do adquirente e ATCUD
    assert codigos(DadosFatura(), contexto) == [C.NIF_ADQUIRENTE_DIFERENTE, C.ATCUD_FORMATO]


# --- NIF_EMITENTE_INVALIDO -------------------------------------------------------------


def test_nif_emitente_invalido(contexto):
    assert codigos(fatura(nif_emitente="123456780"), contexto) == [C.NIF_EMITENTE_INVALIDO]


@pytest.mark.parametrize("nif", ["123456789", "PT 123 456 789", None])
def test_nif_emitente_sem_alerta(contexto, nif):
    assert codigos(fatura(nif_emitente=nif), contexto) == []


# --- NIF_ADQUIRENTE_DIFERENTE ----------------------------------------------------------


@pytest.mark.parametrize("nif", [OUTRO_NIF, "999999990", "123"])
def test_nif_adquirente_diferente(contexto, nif):
    alertas = validar(fatura(nif_adquirente=nif), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.NIF_ADQUIRENTE_DIFERENTE]
    assert alertas[0].severidade is Severidade.BLOQUEANTE
    assert nif in alertas[0].mensagem


@pytest.mark.parametrize("nif", [None, ""])
def test_nif_adquirente_em_falta(contexto, nif):
    alertas = validar(fatura(nif_adquirente=nif), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.NIF_ADQUIRENTE_DIFERENTE]
    assert "em falta" in alertas[0].mensagem


def test_nif_adquirente_igual_com_espacos_e_prefixo(contexto):
    assert codigos(fatura(nif_adquirente="PT 509 999 999"), contexto) == []


# --- SOMA_NAO_BATE ---------------------------------------------------------------------


@pytest.mark.parametrize("total", ["116.01", "115.99"])
def test_total_dentro_da_tolerancia(contexto, total):
    assert codigos(fatura(total=Decimal(total)), contexto) == []


@pytest.mark.parametrize("total", ["116.02", "115.98", "120.00"])
def test_total_nao_bate(contexto, total):
    assert codigos(fatura(total=Decimal(total)), contexto) == [C.SOMA_NAO_BATE]


def test_total_de_impostos_nao_bate(contexto):
    # N = 16,02 mas o IVA das linhas é 16,00; O = 100 + 16,02 bate
    dados = fatura(total_impostos=Decimal("16.02"), total=Decimal("116.02"))
    alertas = validar(dados, contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.SOMA_NAO_BATE]
    assert "imposto do selo" in alertas[0].mensagem


def test_as_duas_somas_falham(contexto):
    dados = fatura(total_impostos=Decimal("20.00"), total=Decimal("200.00"))
    assert codigos(dados, contexto) == [C.SOMA_NAO_BATE, C.SOMA_NAO_BATE]


def test_somas_com_selo_e_nao_sujeito(contexto):
    dados = fatura(
        imposto_selo=Decimal("1.00"),
        nao_sujeito=Decimal("50.00"),
        total_impostos=Decimal("17.00"),
        total=Decimal("167.00"),
    )
    assert codigos(dados, contexto) == []


def test_retencao_nao_entra_no_total(contexto):
    assert codigos(fatura(retencao=Decimal("10.00")), contexto) == []


@pytest.mark.parametrize("campo", ["total", "total_impostos"])
def test_sem_totais_nao_verifica_as_somas(contexto, campo):
    assert codigos(fatura(**{campo: None}), contexto) == []


# --- IVA_NAO_BATE ----------------------------------------------------------------------


@pytest.mark.parametrize("iva", ["16.05", "15.95", "16.00"])
def test_iva_dentro_da_tolerancia(contexto, iva):
    assert codigos(fatura([linha(iva=iva)]), contexto) == []


@pytest.mark.parametrize("iva", ["16.06", "15.94", "18.00"])
def test_iva_nao_bate(contexto, iva):
    alertas = validar(fatura([linha(iva=iva)]), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.IVA_NAO_BATE]
    assert "esperado 16.00" in alertas[0].mensagem


def test_iva_com_a_taxa_da_data(contexto):
    # Em 2019 a taxa normal dos Açores era 18 %: 18,00 está certo e 16,00 está errado
    em_2019 = date(2019, 12, 31)
    assert codigos(fatura([linha(iva="18.00")], data_documento=em_2019), contexto) == []
    assert codigos(fatura([linha(iva="16.00")], data_documento=em_2019), contexto) == [
        C.IVA_NAO_BATE
    ]


def test_base_isenta(contexto):
    assert codigos(fatura([linha(escalao="isenta", iva="0")]), contexto) == []
    assert codigos(fatura([linha(escalao="isenta", iva="1.00")]), contexto) == [C.IVA_NAO_BATE]


def test_um_alerta_por_linha_errada(contexto):
    linhas = [
        linha(iva="20.00"),
        linha(base="50.00", iva="2.00", escalao="reduzida"),
        linha(base="10.00", iva="5.00", escalao="intermedia"),
    ]
    assert codigos(fatura(linhas), contexto) == [C.IVA_NAO_BATE, C.IVA_NAO_BATE]


def test_tolerancia_do_iva_configuravel():
    contexto_largo = Contexto(
        nif_empresa=NIF_EMPRESA, tabela_iva=carregar_tabela_iva(), tolerancia_iva=Decimal("0.10")
    )
    assert codigos(fatura([linha(iva="16.10")]), contexto_largo) == []
    assert codigos(fatura([linha(iva="16.11")]), contexto_largo) == [C.IVA_NAO_BATE]


# --- IVA_NAO_VERIFICADO ----------------------------------------------------------------


def test_espaco_fiscal_de_outro_pais(contexto):
    alertas = validar(fatura([linha(espaco="ES", iva="21.00")]), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.IVA_NAO_VERIFICADO]
    assert "ES" in alertas[0].mensagem


def test_data_anterior_a_tabela(contexto):
    dados = fatura([linha(iva="18.00")], data_documento=date(2019, 12, 30))
    assert codigos(dados, contexto) == [C.IVA_NAO_VERIFICADO]


def test_sem_data_um_so_alerta(contexto):
    dados = fatura([linha(), linha(base="50.00", iva="2.00", escalao="reduzida")])
    dados.data_documento = None
    assert codigos(dados, contexto) == [C.IVA_NAO_VERIFICADO]


def test_sem_linhas_e_sem_data_nao_ha_iva_a_verificar(contexto):
    dados = fatura([], nao_sujeito=Decimal("50.00"), total=Decimal("50.00"), data_documento=None)
    assert codigos(dados, contexto) == []


# --- DATA_FUTURA -----------------------------------------------------------------------


def test_data_de_hoje_nao_e_futura(contexto):
    assert codigos(fatura(data_documento=HOJE), contexto) == []


def test_data_de_amanha_e_futura(contexto):
    amanha = HOJE + timedelta(days=1)
    assert codigos(fatura(data_documento=amanha), contexto) == [C.DATA_FUTURA]


def test_hoje_vem_de_fora(contexto):
    # A mesma fatura é futura ou não conforme o dia em que é validada
    dados = fatura(data_documento=date(2026, 12, 10))
    assert codigos(dados, contexto, hoje=date(2026, 12, 9)) == [C.DATA_FUTURA]
    assert codigos(dados, contexto, hoje=date(2026, 12, 10)) == []


# --- ATCUD_FORMATO ---------------------------------------------------------------------


@pytest.mark.parametrize("atcud", ["CSDF7T5H-0035", "ABCD1234-12", "csdf7t5h-35", "0-0"])
def test_atcud_valido(contexto, atcud):
    assert codigos(fatura(atcud=atcud), contexto) == []


@pytest.mark.parametrize(
    "atcud",
    [
        "CSDF7T5H0035",  # sem hífen
        "CSDF7T5H-",  # sem número
        "-0035",  # sem código
        "CSDF 7T5H-0035",  # espaço
        "CSDF7T5H-0035-1",  # dois hífenes
        "CSDF7T5H-00A5",  # letra no número
        "ÇSDF-1",  # letra fora de A-Z
        "CSDF7T5H-\u0663\u0665",  # algarismos árabes
        "CSDF7T5H-0035\n",  # quebra de linha no fim
    ],
)
def test_atcud_formato_invalido(contexto, atcud):
    assert codigos(fatura(atcud=atcud), contexto) == [C.ATCUD_FORMATO]


@pytest.mark.parametrize("atcud", [None, ""])
def test_atcud_em_falta(contexto, atcud):
    alertas = validar(fatura(atcud=atcud), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.ATCUD_FORMATO]
    assert "em falta" in alertas[0].mensagem


# --- TIPO_NAO_SUPORTADO e FATURA_RECIBO ------------------------------------------------


@pytest.mark.parametrize("tipo", ["FT", "FS", "ft", " fs ", None])
def test_tipo_suportado(contexto, tipo):
    assert codigos(fatura(tipo_documento=tipo), contexto) == []


@pytest.mark.parametrize("tipo", ["NC", "ND", "XX"])
def test_tipo_nao_suportado(contexto, tipo):
    assert codigos(fatura(tipo_documento=tipo), contexto) == [C.TIPO_NAO_SUPORTADO]


def test_fatura_recibo(contexto):
    alertas = validar(fatura(tipo_documento="FR"), contexto, HOJE)
    assert [a.codigo for a in alertas] == [C.FATURA_RECIBO]
    assert alertas[0].severidade is Severidade.INFO


# --- Ordem e contexto ------------------------------------------------------------------


def test_varios_alertas_sempre_pela_mesma_ordem(contexto):
    dados = fatura(
        [linha(iva="20.00")],
        tipo_documento="NC",
        nif_emitente="123456780",
        nif_adquirente=OUTRO_NIF,
        data_documento=HOJE + timedelta(days=1),
        atcud="sem-formato",
        total=Decimal("999.00"),
    )
    esperado = [
        C.NIF_EMITENTE_INVALIDO,
        C.NIF_ADQUIRENTE_DIFERENTE,
        C.SOMA_NAO_BATE,
        C.IVA_NAO_BATE,
        C.DATA_FUTURA,
        C.ATCUD_FORMATO,
        C.TIPO_NAO_SUPORTADO,
    ]
    assert codigos(dados, contexto) == esperado
    assert codigos(dados, contexto) == esperado


def test_contexto_normaliza_o_nif_da_empresa():
    contexto = Contexto(nif_empresa="PT 509 999 999", tabela_iva=carregar_tabela_iva())
    assert contexto.nif_empresa == NIF_EMPRESA


@pytest.mark.parametrize("nif", ["509999990", "123", ""])
def test_contexto_recusa_nif_da_empresa_invalido(nif):
    with pytest.raises(ValidationError, match="NIF da empresa"):
        Contexto(nif_empresa=nif, tabela_iva=carregar_tabela_iva())


def test_contexto_recusa_tolerancia_negativa():
    with pytest.raises(ValidationError):
        Contexto(nif_empresa=NIF_EMPRESA, tabela_iva=carregar_tabela_iva(), tolerancia_iva="-0.01")
