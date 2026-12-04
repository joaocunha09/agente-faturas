"""O contexto que o núcleo recebe: a configuração da empresa (CLAUDE.md, Arquitetura).

Vai crescendo com as tarefas: os fornecedores e os centros de custo entram mais tarde.
"""

from decimal import Decimal
from typing import Annotated, Self

from pydantic import AfterValidator, Field, model_validator

from agente_faturas.nucleo.iva import TabelaIVA
from agente_faturas.nucleo.modelos import Modelo
from agente_faturas.nucleo.nif import nif_valido, normalizar_nif


def _nif_da_configuracao(valor: str) -> str:
    # Um NIF mal escrito na configuração tem de falhar já, não fatura a fatura
    valor = normalizar_nif(valor)
    if not nif_valido(valor):
        raise ValueError(f"NIF inválido: {valor!r}")
    return valor


# Um NIF da configuração: limpo (sem espaços nem 'PT') e com o dígito de controlo certo
NifValido = Annotated[str, AfterValidator(_nif_da_configuracao)]


class Empresa(Modelo):
    """A empresa adquirente (config/empresa.yaml)."""

    nome: str
    nif: NifValido
    morada: str


class Fornecedor(Modelo):
    """Um fornecedor conhecido (config/fornecedores.yaml, indexado pelo NIF)."""

    nome: str
    centro_custo: str


class Contexto(Modelo):
    """A configuração de que o núcleo precisa."""

    nif_empresa: NifValido
    tabela_iva: TabelaIVA
    # Diferença máxima aceite entre o IVA de uma linha e base × taxa (arredondamentos)
    tolerancia_iva: Decimal = Field(default=Decimal("0.05"), ge=0)
    fornecedores: dict[NifValido, Fornecedor] = Field(default_factory=dict)
    # Código do centro → descrição (lista fechada)
    centros_custo: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _centros_dos_fornecedores_existem(self) -> Self:
        for nif, fornecedor in self.fornecedores.items():
            if fornecedor.centro_custo not in self.centros_custo:
                raise ValueError(
                    f"Fornecedor {nif}: centro de custo desconhecido {fornecedor.centro_custo!r}"
                )
        return self
