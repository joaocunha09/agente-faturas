"""O contexto que o núcleo recebe: a configuração da empresa (CLAUDE.md, Arquitetura).

Vai crescendo com as tarefas: os fornecedores e os centros de custo entram mais tarde.
"""

from decimal import Decimal

from pydantic import Field, field_validator

from agente_faturas.nucleo.iva import TabelaIVA
from agente_faturas.nucleo.modelos import Modelo
from agente_faturas.nucleo.nif import nif_valido, normalizar_nif


class Contexto(Modelo):
    """A configuração de que as validações precisam."""

    nif_empresa: str
    tabela_iva: TabelaIVA
    # Diferença máxima aceite entre o IVA de uma linha e base × taxa (arredondamentos)
    tolerancia_iva: Decimal = Field(default=Decimal("0.05"), ge=0)

    @field_validator("nif_empresa")
    @classmethod
    def _nif_empresa_valido(cls, valor: str) -> str:
        # Um NIF mal escrito na configuração tem de falhar já, não fatura a fatura
        valor = normalizar_nif(valor)
        if not nif_valido(valor):
            raise ValueError(f"NIF da empresa inválido: {valor!r}")
        return valor
