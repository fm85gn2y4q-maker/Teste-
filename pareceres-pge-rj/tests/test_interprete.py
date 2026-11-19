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


# --------------------------------------------------------------------------
# O interpretador que vai GRAVADO no manifesto da extensao e outro problema:
# nao e o que lanca filho aqui, e o que o Claude Desktop vai lancar na maquina
# do usuario. Erra de um jeito proprio e silencioso.
# --------------------------------------------------------------------------

def test_o_manifesto_nunca_sai_com_o_nome_solto_python():
    """O defeito que instala e nao abre.

    `"command": "python"` resolve no terminal e nao no Claude Desktop, cujo
    PATH e outro. O empacotamento passa, o manifesto valida, o .mcpb instala
    -- e a extensao nao abre, sem erro em lugar nenhum que se pense em olhar.
    Ja aconteceu neste projeto e no acervo-cnj.
    """
    import empacotar_mcpb as emp
    comando = emp.MANIFESTO["server"]["mcp_config"]["command"]
    assert comando not in ("python", "python.exe", "python3", "py"), (
        "o molde do manifesto traz o nome solto %r" % comando)


def test_o_manifesto_recebe_caminho_absoluto_e_sem_espaco():
    """Duas condicoes que o Claude Desktop impoe, e uma que a Store impoe.

    Absoluto porque o PATH do aplicativo nao e o do terminal. Sem espaco
    porque ele quebra o `command` no primeiro deles -- um interpretador em
    "C:/Users/Fulano Silva/..." vira o comando "C:/Users/Fulano". E de
    preferencia fora da Store, porque o caminho do pacote MSIX muda quando a
    Store atualiza, e ai a extensao para de abrir sozinha.
    """
    import os as _os
    import empacotar_mcpb as emp
    escolhido = emp.fixar_interpretador(None)
    assert escolhido, "nenhum interpretador servivel nesta maquina"
    assert _os.path.isabs(escolhido), escolhido
    assert " " not in escolhido, escolhido
    assert _os.path.exists(escolhido), escolhido
    assert "windowsapps" not in escolhido.lower(), (
        "escolheu Python da Store (%s) havendo alternativa; o caminho do "
        "pacote MSIX muda na atualizacao" % escolhido)
