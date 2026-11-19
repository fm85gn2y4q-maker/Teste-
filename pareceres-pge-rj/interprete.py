# -*- coding: utf-8 -*-
"""Qual python usar para lancar um processo filho.

`sys.executable` parece a resposta obvia e esta errada no interpretador que
este projeto usa. O PyMuPDF so esta instalado no Python 3.12 da Microsoft
Store, entao e por ele que o pipeline roda nesta maquina -- e la
`sys.executable` aponta para o atalho de execucao em AppData, sob
WindowsApps, que nao e um arquivo:

    sys.executable  = ...AppData/Local/Microsoft/WindowsApps/.../python.exe
    os.path.exists  = False
    CreateProcess   = WinError 2, "nao pode encontrar o arquivo especificado"

Medido em 18/11/2026: o `incrementar.py` morria na etapa 4 sem nunca ter
aberto o banco, e o traceback acusava o `subprocess` da stdlib. Com memoria
apertada e um `disk 153` recente na maquina, a leitura natural do erro era
disco ou memoria. Nao era nem um nem outro: era o lancamento do filho.

O executavel de verdade fica na pasta da stdlib, que `sys.base_prefix`
aponta. Derivar dali e deliberado: escrever o caminho a mao embute a versao
do pacote da Store ("3.12.2800.0"), e e exatamente isso que quebra na
atualizacao seguinte -- ja aconteceu com o venv deste projeto.

Tres scripts lancavam filhos por `sys.executable`: `pipeline/incrementar.py`,
`pipeline/reindexar_tudo.py` e `empacotar_mcpb.py`. O ultimo e o mais
traicoeiro: ele instala as dependencias do pacote com `pip`, e quando o
lancamento falha ele avisa "sem pacotes para 3.12" e segue. O erro aponta
para o PyPI; a causa esta aqui.
"""
import os
import sys


def interpretador():
    """Um caminho de python que o `subprocess` consiga de fato executar."""
    for candidato in (sys.executable, getattr(sys, "_base_executable", None)):
        if candidato and os.path.exists(candidato):
            return candidato
    for nome in ("python.exe", "python3.exe", "python"):
        real = os.path.join(sys.base_prefix, nome)
        if os.path.exists(real):
            return real
    raise SystemExit(
        "nenhum interpretador executavel: sys.executable=%r, base_prefix=%r"
        % (sys.executable, sys.base_prefix))


def anunciar(python):
    """Imprime o desvio, quando houver. Silencio quando nao ha nada a dizer."""
    if python != sys.executable:
        print("interpretador: %s\n  (sys.executable nao e executavel: %s)"
              % (python, sys.executable), flush=True)
