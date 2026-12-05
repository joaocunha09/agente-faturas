"""Testes das fotografias sintéticas (S1.8, parte 2)."""

import numpy as np
import pytest

from agente_faturas.configuracao import carregar_contexto, carregar_empresa
from agente_faturas.sintetico import foto
from agente_faturas.sintetico.dados import FaturaSintetica, gerar_faturas, texto_qr
from agente_faturas.sintetico.foto import fotografar, ler_codigos, pagina_em_imagem
from agente_faturas.sintetico.pdf import desenhar_pdf

# Geram ou fotografam documentos: no dia a dia, saltar com pytest -m "not lento"
pytestmark = pytest.mark.lento


@pytest.fixture(scope="module")
def fatura() -> FaturaSintetica:
    return gerar_faturas(carregar_empresa(), carregar_contexto(), seed=42)[0]


@pytest.fixture(scope="module")
def pagina(fatura) -> np.ndarray:
    return pagina_em_imagem(desenhar_pdf(fatura))


def test_mesma_semente_mesmos_bytes(pagina):
    assert fotografar(pagina, semente=1, intensidade=1.0) == fotografar(
        pagina, semente=1, intensidade=1.0
    )


def test_outra_semente_outra_fotografia(pagina):
    assert fotografar(pagina, semente=1, intensidade=1.0) != fotografar(
        pagina, semente=2, intensidade=1.0
    )


def test_e_um_jpeg(pagina):
    assert fotografar(pagina, semente=1, intensidade=1.0).startswith(b"\xff\xd8\xff")


def test_sem_distorcao_o_qr_le_se(pagina, fatura):
    jpeg = fotografar(pagina, semente=1, intensidade=0.0)
    assert texto_qr(fatura) in ler_codigos(jpeg)


def test_com_muita_desfocagem_o_qr_nao_se_le(pagina):
    jpeg = fotografar(pagina, semente=1, intensidade=1.0, desfocagem=12.0)
    assert ler_codigos(jpeg) == []


def test_foto_legivel_tem_o_qr_certo(fatura):
    jpeg = foto.foto_legivel(desenhar_pdf(fatura), texto_qr(fatura), semente=1)
    assert texto_qr(fatura) in ler_codigos(jpeg)


def test_foto_legivel_falha_se_o_qr_nunca_se_ler(fatura):
    # Um texto que não está no QR nunca é lido: esgotam-se as tentativas
    with pytest.raises(RuntimeError, match="não se lê"):
        foto.foto_legivel(desenhar_pdf(fatura), "A:000000000*B:texto errado", semente=1)


def test_foto_desfocada_falha_se_o_qr_se_ler_sempre(fatura, monkeypatch):
    # Sem desfocagem nenhuma, o QR lê-se: esgotam-se as tentativas
    monkeypatch.setattr(foto, "DESFOCAGENS", (0.0,))
    with pytest.raises(RuntimeError, match="ainda se lê"):
        foto.foto_desfocada(desenhar_pdf(fatura), semente=1)
