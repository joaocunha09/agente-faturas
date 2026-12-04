"""Escreve os documentos da avaliação e o gabarito (PLANO.md, S1.8)."""

from pathlib import Path

from agente_faturas.configuracao import carregar_contexto, carregar_empresa
from agente_faturas.sintetico.dados import Categoria, FaturaSintetica, gerar_faturas
from agente_faturas.sintetico.pdf import desenhar_pdf


def gerar(
    saida: Path,
    seed: int,
    gabarito: Path | None = None,
    pasta_config: Path | None = None,
) -> list[FaturaSintetica]:
    """Escreve os documentos em `saida` e o gabarito (por defeito, `saida/../gabarito.jsonl`)."""
    faturas = gerar_faturas(carregar_empresa(pasta_config), carregar_contexto(pasta_config), seed)

    saida.mkdir(parents=True, exist_ok=True)
    for fatura in faturas:
        if fatura.categoria in (Categoria.PDF_QR, Categoria.PDF_SEM_QR):
            (saida / fatura.ficheiro).write_bytes(desenhar_pdf(fatura))
        # As fotografias (foto_qr e foto_desfocada) entram na parte 2 da S1.8

    gabarito = gabarito if gabarito is not None else saida.parent / "gabarito.jsonl"
    linhas = [fatura.gabarito().model_dump_json() for fatura in faturas]
    # newline="\n": o mesmo ficheiro, byte a byte, em Windows e em Linux
    gabarito.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")
    return faturas
