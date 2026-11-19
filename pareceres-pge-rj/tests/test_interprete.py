# -*- coding: utf-8 -*-
"""O interpretador que os orquestradores usam para lançar filhos.

Três scripts deste projeto lançam processos filhos, e os três usavam
`sys.executable`. No Python da Microsoft Store — o único desta máquina com
PyMuPDF — esse caminho é um atalho de execução que não é arquivo, e o
`CreateProcess` morre com WinError 2. O pipeline parava na etapa 4 sem ter
aberto o banco, e o traceback acusava o `subprocess` da stdlib.

O que se trava aqui não é um caminho: é a propriedade. O que a função devolve
tem de se conseguir lançar.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interprete import interpretador  # noqa: E402


def test_o_interpretador_existe_em_disco():
    assert os.path.exists(interpretador())


def test_o_interpretador_lanca_um_filho_de_verdade():
    """A prova que `sys.executable` não passa.

    `os.path.exists` sozinho não basta: o que interessa é o `CreateProcess`,
    e foi ele quem falhou. Então o teste lança mesmo.
    """
    r = subprocess.run([interpretador(), "-c", "print('vivo')"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "vivo" in r.stdout


def test_os_orquestradores_nao_lancam_por_sys_executable():
    """Guarda contra a reintrodução, que é o modo normal de isto voltar.

    O defeito não dá erro de sintaxe nem falha em teste de unidade: aparece
    só quando o script roda sob o interpretador da Store, meses depois, no
    meio de uma coleta. Quem o reintroduzir escreve uma linha de aparência
    perfeitamente razoável.
    """
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    alvos = [
        os.path.join(raiz, "pipeline", "incrementar.py"),
        os.path.join(raiz, "pipeline", "reindexar_tudo.py"),
        os.path.join(raiz, "empacotar_mcpb.py"),
    ]
    for caminho in alvos:
        with open(caminho, encoding="utf-8") as f:
            codigo = f.read()
        for n, linha in enumerate(codigo.splitlines(), 1):
            crua = linha.strip()
            if crua.startswith("#") or "sys.executable" not in crua:
                continue
            # A trava é absoluta, e não "não passe ao subprocess": hoje
            # nenhum dos três precisa de `sys.executable` para nada, e a
            # versão fraca (procurar `subprocess` na MESMA linha) deixa
            # passar a chamada quebrada em duas — que é como ela costuma
            # ser escrita. Quem precisar do valor para uma mensagem usa
            # `anunciar`, que já o imprime.
            raise AssertionError(
                "%s:%d usa sys.executable; para lançar filho use "
                "interprete.interpretador(): %s"
                % (os.path.basename(caminho), n, crua))
