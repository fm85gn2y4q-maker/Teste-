# -*- coding: utf-8 -*-
"""O LEIA-ME do acervo, que passou a ser gerado em vez de escrito.

Ele envelheceu quatro vezes: cobertura, tamanho do recorte, instruções do
servidor e ele próprio. O remédio deste projeto é sempre o mesmo — contar.

O que estes testes guardam não é o texto: é a **definição** de cada número.
Duas armadilhas medidas em 18/11/2026, as duas capazes de produzir um
arquivo plausível e falso:

1. "com inteiro teor" tem duas definições concorrentes no banco, e elas
   diferem em 850 documentos. Escolher a errada não dá erro.
2. A coluna `eixos` guarda vários eixos num campo separado por `;`. Dividir
   por `|` devolve as COMBINAÇÕES como se fossem eixos, e a tabela sai com
   cara de certa.
"""
import os
import sqlite3
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))


@pytest.fixture(scope="module")
def medido():
    import caminhos
    from leia_me import medir
    if not os.path.exists(caminhos.DB):
        pytest.skip("banco do acervo ausente")
    con = sqlite3.connect("file:%s?mode=ro" % caminhos.DB.replace("\\", "/"), uri=True)
    try:
        yield medir(con)
    finally:
        con.close()


def test_inteiro_teor_e_quem_tem_pagina_nao_quem_tem_tem_texto(medido):
    """A armadilha que custou a medição errada.

    `tem_texto=1` exclui os PDFs digitalizados sem OCR; "tem inteiro teor"
    os inclui, porque o PDF existe. O servidor define por página
    (`pareceres/acervo.py`, `inteiro_teor_disponivel`), e o LEIA-ME tem de
    dizer a mesma coisa que o servidor — senão o registro e a ferramenta
    discordam sobre o mesmo acervo.
    """
    import caminhos
    con = sqlite3.connect("file:%s?mode=ro" % caminhos.DB.replace("\\", "/"), uri=True)
    com_tem_texto = con.execute(
        "SELECT COUNT(*) FROM documentos WHERE tem_texto=1").fetchone()[0]
    con.close()
    assert medido["teor"] == com_tem_texto + medido["sem_camada"], (
        "teor=%d, tem_texto=%d, sem_camada=%d: a conta não fecha, então uma "
        "das definições mudou" % (medido["teor"], com_tem_texto, medido["sem_camada"]))
    assert medido["sem_camada"] > 0, (
        "sem nenhum PDF sem camada de texto as duas definições coincidem e "
        "este teste deixa de provar algo — confira se a coluna mudou")


def test_os_tres_baldes_somam_o_acervo(medido):
    assert medido["teor"] + medido["so_ficha"] == medido["integral"]
    assert medido["recorte_teor"] + medido["recorte_ficha"] == medido["recorte"]
    assert medido["recorte"] <= medido["integral"]


def test_eixos_sao_eixos_e_nao_combinacoes(medido):
    """Nenhum rótulo pode conter o separador: se contiver, a divisão falhou."""
    assert medido["eixos"], "nenhum eixo contado"
    for rotulo, _ in medido["eixos"]:
        assert ";" not in rotulo, "rótulo com separador dentro: %r" % rotulo
    # Um eixo não pode aparecer em mais documentos do que o recorte tem.
    for rotulo, n in medido["eixos"]:
        assert n <= medido["recorte"], "%s conta %d em recorte de %d" % (
            rotulo, n, medido["recorte"])


def test_o_servidor_e_o_leia_me_contam_o_mesmo_acervo(medido):
    """Registro e ferramenta não podem divergir sobre o mesmo banco."""
    from pareceres.servidor import construir
    texto = construir().instructions or ""
    from leia_me import br
    for chave in ("integral", "teor", "paginas"):
        assert br(medido[chave]) in texto, (
            "as instruções do servidor não trazem %s=%s"
            % (chave, br(medido[chave])))


def test_falhas_sao_contadas_do_arquivo_que_o_coletor_escreve():
    """A cópia viva fica com os PDFs, não com os registros.

    A que estava na pasta dos registros parou em 02/08 e dizia 38 documentos
    recusados quando a viva já tinha 39 — e o LEIA-ME lia a parada. Linha não
    é documento: o mesmo código reaparece a cada coleta que tenta de novo.
    """
    import caminhos
    from leia_me import recusados
    por_codigo, erros = recusados()
    if not por_codigo:
        pytest.skip("nenhum arquivo de falhas em %s" % caminhos.BASE)
    assert sum(erros.values()) == len(por_codigo)
    assert all(isinstance(c, int) for c in por_codigo)
