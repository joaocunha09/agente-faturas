"""Testes do Contexto e da configuração do hotel fictício (S1.8)."""

import pytest
import yaml
from pydantic import ValidationError

from agente_faturas.configuracao import carregar_contexto, carregar_empresa, carregar_tabela_iva
from agente_faturas.nucleo.contexto import Contexto, Empresa
from agente_faturas.nucleo.iva import TabelaIVA

NIF_EMPRESA = "515881392"
NIF_FORNECEDOR = "598698795"
SPA = {"nome": "Spa Fictício", "centro_custo": "spa"}


@pytest.fixture(scope="module")
def tabela() -> TabelaIVA:
    return carregar_tabela_iva()


# --- config/*.yaml ---------------------------------------------------------------------


def test_empresa_da_demo():
    empresa = carregar_empresa()
    assert empresa.nome == "Hotel Exemplo da Terceira, Lda."
    assert empresa.nif == NIF_EMPRESA


def test_contexto_da_demo():
    contexto = carregar_contexto()
    assert contexto.nif_empresa == NIF_EMPRESA
    assert len(contexto.fornecedores) == 10
    assert set(contexto.centros_custo) == {
        "quartos",
        "restauracao",
        "spa",
        "manutencao",
        "lavandaria",
        "administrativo",
    }


def test_todos_os_centros_tem_fornecedor():
    contexto = carregar_contexto()
    usados = {fornecedor.centro_custo for fornecedor in contexto.fornecedores.values()}
    assert usados == set(contexto.centros_custo)


# --- Contexto --------------------------------------------------------------------------


def test_nif_do_fornecedor_e_normalizado(tabela):
    contexto = Contexto(
        nif_empresa=NIF_EMPRESA,
        tabela_iva=tabela,
        fornecedores={"PT 598 698 795": SPA},
        centros_custo={"spa": "Spa"},
    )
    assert list(contexto.fornecedores) == [NIF_FORNECEDOR]


def test_fornecedor_com_nif_invalido(tabela):
    with pytest.raises(ValidationError, match="NIF inválido"):
        Contexto(
            nif_empresa=NIF_EMPRESA,
            tabela_iva=tabela,
            fornecedores={"598698790": SPA},
            centros_custo={"spa": "Spa"},
        )


def test_fornecedor_com_centro_desconhecido(tabela):
    with pytest.raises(ValidationError, match="centro de custo desconhecido 'spa'"):
        Contexto(
            nif_empresa=NIF_EMPRESA,
            tabela_iva=tabela,
            fornecedores={NIF_FORNECEDOR: SPA},
            centros_custo={"quartos": "Quartos"},
        )


def test_nif_sem_aspas_no_yaml_e_recusado(tabela):
    # Sem aspas, o YAML lê o NIF como um número inteiro, e o Contexto recusa-o
    lido = yaml.safe_load(f"{NIF_FORNECEDOR}:\n  nome: Spa Fictício\n  centro_custo: spa\n")
    assert list(lido) == [int(NIF_FORNECEDOR)]
    with pytest.raises(ValidationError):
        Contexto(
            nif_empresa=NIF_EMPRESA,
            tabela_iva=tabela,
            fornecedores=lido,
            centros_custo={"spa": "Spa"},
        )


def test_empresa_com_nif_invalido():
    with pytest.raises(ValidationError, match="NIF inválido"):
        Empresa(nome="Hotel Fictício", nif="515881390", morada="Rua do Exemplo, 1")
