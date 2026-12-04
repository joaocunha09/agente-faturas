"""Gera as faturas sintéticas e o gabarito da avaliação (PLANO.md, S1.8).

Uso, a partir de backend/:
    uv run python scripts/gerar_faturas.py --seed 42 --saida ../eval/faturas
"""

import argparse
from pathlib import Path

from agente_faturas.sintetico.gerar import gerar


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera as faturas sintéticas e o gabarito.")
    parser.add_argument("--seed", type=int, default=42, help="semente (por defeito, 42)")
    parser.add_argument("--saida", type=Path, required=True, help="pasta dos documentos")
    parser.add_argument(
        "--gabarito",
        type=Path,
        help="ficheiro do gabarito (por defeito, gabarito.jsonl na pasta acima da saída)",
    )
    args = parser.parse_args()

    faturas = gerar(args.saida, args.seed, args.gabarito)
    print(f"{len(faturas)} documentos no gabarito; ficheiros em {args.saida.resolve()}")


if __name__ == "__main__":
    main()
