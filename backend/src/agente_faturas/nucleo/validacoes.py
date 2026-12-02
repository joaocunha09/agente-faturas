"""Validações de uma fatura: as regras fixas que geram alertas (CLAUDE.md, secção Alertas).

Não rejeitam a fatura (D-011): assinalam o problema para a funcionária o ver.
Só tratam os alertas que dependem da própria fatura; os duplicados, o fornecedor novo,
o e-Fatura e os valores anormais precisam de outros dados e ficam noutros módulos.

Regra geral: sem os dados de que precisa, uma regra não corre (D-023). As exceções são os
casos em que a falta é o próprio problema: o NIF do adquirente, o ATCUD e o IVA sem data.
"""

import re
from datetime import date
from decimal import Decimal

from agente_faturas.nucleo.contexto import Contexto
from agente_faturas.nucleo.iva import SemTaxaIVA
from agente_faturas.nucleo.modelos import Alerta, CodigoAlerta, DadosFatura
from agente_faturas.nucleo.nif import nif_valido, normalizar_nif

TOLERANCIA_SOMA = Decimal("0.01")
TIPOS_SUPORTADOS = {"FT", "FS", "FR"}
# Código de validação da série + '-' + número sequencial (docs/REGRAS_AT.md, secção 2)
_ATCUD = re.compile(r"[A-Za-z0-9]+-[0-9]+")
_ZERO = Decimal("0")


def validar(dados: DadosFatura, contexto: Contexto, hoje: date) -> list[Alerta]:
    """Os alertas que dependem só da própria fatura, sempre pela mesma ordem.

    `hoje` vem de fora (D-019): o núcleo não lê o relógio, e os testes escolhem o dia.
    """
    return [
        *_nif_emitente(dados),
        *_nif_adquirente(dados, contexto),
        *_somas(dados),
        *_iva_por_linha(dados, contexto),
        *_data_futura(dados, hoje),
        *_atcud(dados),
        *_tipo_documento(dados),
    ]


def _nif_emitente(dados: DadosFatura) -> list[Alerta]:
    if not dados.nif_emitente or nif_valido(dados.nif_emitente):
        return []
    return [
        Alerta.novo(
            CodigoAlerta.NIF_EMITENTE_INVALIDO,
            f"O NIF do emitente não é válido: {dados.nif_emitente!r}.",
        )
    ]


def _nif_adquirente(dados: DadosFatura, contexto: Contexto) -> list[Alerta]:
    if not dados.nif_adquirente:
        # Exceção à regra geral: sem este NIF não se prova que a fatura é da empresa
        return [
            Alerta.novo(
                CodigoAlerta.NIF_ADQUIRENTE_DIFERENTE,
                "NIF do adquirente em falta: não se confirma que a fatura é da empresa.",
            )
        ]
    if normalizar_nif(dados.nif_adquirente) == contexto.nif_empresa:
        return []
    return [
        Alerta.novo(
            CodigoAlerta.NIF_ADQUIRENTE_DIFERENTE,
            f"A fatura está em nome do NIF {dados.nif_adquirente}, "
            f"e não da empresa ({contexto.nif_empresa}).",
        )
    ]


def _somas(dados: DadosFatura) -> list[Alerta]:
    """N = soma dos IVA + M; O = soma das bases + L + N (docs/REGRAS_AT.md, secção 1)."""
    if dados.total is None or dados.total_impostos is None:
        return []
    soma_iva = sum((linha.iva for linha in dados.linhas_iva), _ZERO)
    soma_bases = sum((linha.base for linha in dados.linhas_iva), _ZERO)
    selo = dados.imposto_selo or _ZERO
    nao_sujeito = dados.nao_sujeito or _ZERO

    alertas = []
    impostos = soma_iva + selo
    if abs(dados.total_impostos - impostos) > TOLERANCIA_SOMA:
        alertas.append(
            Alerta.novo(
                CodigoAlerta.SOMA_NAO_BATE,
                f"Total de impostos {dados.total_impostos}, "
                f"mas IVA das linhas + imposto do selo = {impostos}.",
            )
        )
    # A retenção na fonte (P) não entra no total
    total = soma_bases + nao_sujeito + dados.total_impostos
    if abs(dados.total - total) > TOLERANCIA_SOMA:
        alertas.append(
            Alerta.novo(
                CodigoAlerta.SOMA_NAO_BATE,
                f"Total {dados.total}, mas bases + não sujeito + total de impostos = {total}.",
            )
        )
    return alertas


def _iva_por_linha(dados: DadosFatura, contexto: Contexto) -> list[Alerta]:
    """Em cada linha, o IVA tem de ser base × taxa, com a taxa da data e do espaço fiscal."""
    if not dados.linhas_iva:
        return []
    if dados.data_documento is None:
        # Exceção à regra geral: sem data não se sabe a taxa, e o IVA fica por verificar
        return [
            Alerta.novo(
                CodigoAlerta.IVA_NAO_VERIFICADO,
                "IVA não verificado: a fatura não tem data.",
            )
        ]

    alertas = []
    for linha in dados.linhas_iva:
        nome = f"{linha.espaco_fiscal} {linha.escalao}"
        try:
            taxa = contexto.tabela_iva.taxa(
                linha.espaco_fiscal, linha.escalao, dados.data_documento
            )
        except SemTaxaIVA as erro:
            alertas.append(
                Alerta.novo(CodigoAlerta.IVA_NAO_VERIFICADO, f"{nome}: IVA não verificado. {erro}.")
            )
            continue
        esperado = linha.base * taxa / 100
        if abs(linha.iva - esperado) > contexto.tolerancia_iva:
            alertas.append(
                Alerta.novo(
                    CodigoAlerta.IVA_NAO_BATE,
                    f"{nome}: IVA {linha.iva}, esperado {esperado:.2f} ({linha.base} × {taxa} %).",
                )
            )
    return alertas


def _data_futura(dados: DadosFatura, hoje: date) -> list[Alerta]:
    if dados.data_documento is None or dados.data_documento <= hoje:
        return []
    return [
        Alerta.novo(
            CodigoAlerta.DATA_FUTURA,
            f"A data do documento ({dados.data_documento.isoformat()}) "
            f"é posterior a hoje ({hoje.isoformat()}).",
        )
    ]


def _atcud(dados: DadosFatura) -> list[Alerta]:
    if not dados.atcud:
        # Exceção à regra geral: o ATCUD é obrigatório em todas as faturas
        return [Alerta.novo(CodigoAlerta.ATCUD_FORMATO, "ATCUD em falta.")]
    # fullmatch e não ^...$: o $ do Python aceitaria um '\n' no fim
    if _ATCUD.fullmatch(dados.atcud):
        return []
    return [
        Alerta.novo(
            CodigoAlerta.ATCUD_FORMATO,
            f"ATCUD com formato inválido: {dados.atcud!r} (esperado, por exemplo, CSDF7T5H-0035).",
        )
    ]


def _tipo_documento(dados: DadosFatura) -> list[Alerta]:
    if not dados.tipo_documento:
        return []
    tipo = dados.tipo_documento.strip().upper()
    if tipo == "FR":
        return [Alerta.novo(CodigoAlerta.FATURA_RECIBO, "Fatura-recibo: já foi paga no ato.")]
    if tipo in TIPOS_SUPORTADOS:
        return []
    return [
        Alerta.novo(
            CodigoAlerta.TIPO_NAO_SUPORTADO,
            f"Tipo de documento {tipo!r} não suportado (só FT, FS e FR).",
        )
    ]
