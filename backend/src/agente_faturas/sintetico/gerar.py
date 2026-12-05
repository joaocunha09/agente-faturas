"""Escreve os documentos da avaliação e o gabarito (PLANO.md, S1.8)."""

from pathlib import Path

from agente_faturas.configuracao import carregar_contexto, carregar_empresa
from agente_faturas.sintetico.dados import Categoria, FaturaSintetica, gerar_faturas, texto_qr
from agente_faturas.sintetico.foto import foto_desfocada, foto_legivel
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
    for numero, fatura in enumerate(faturas, start=1):
        # As fotografias são de uma fatura impressa, por isso também começam num PDF
        pdf = desenhar_pdf(fatura)
        semente = seed * 1000 + numero  # uma semente própria para cada fotografia
        if fatura.categoria is Categoria.FOTO_QR:
            conteudo = foto_legivel(pdf, texto_qr(fatura), semente)
        elif fatura.categoria is Categoria.FOTO_DESFOCADA:
            conteudo = foto_desfocada(pdf, semente)
        else:
            conteudo = pdf
        (saida / fatura.ficheiro).write_bytes(conteudo)

    gabarito = gabarito if gabarito is not None else saida.parent / "gabarito.jsonl"
    linhas = [fatura.gabarito().model_dump_json() for fatura in faturas]
    # newline="\n": o mesmo ficheiro, byte a byte, em Windows e em Linux
    gabarito.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")
    return faturas
