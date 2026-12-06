"""Empacota o Ementário como extensão do Claude Desktop (.mcpb).

Plano B para quando o conector HTTP não estiver disponível na conta: a
extensão roda o servidor localmente por stdio, instalada com um duplo clique,
sem túnel e sem depender do PC estar publicando nada.

O pacote leva as dependências junto (`server/lib`), porque o Claude Desktop
não instala nada: só executa o que está dentro.

O ACERVO NÃO VAI DENTRO. A extensão o aponta por `EMENTARIO_BANCO`, porque a
base passa de 2 GiB: embutí-la dobraria o uso de disco e a congelaria na
versão do dia do empacotamento. Por referência, a extensão serve sempre a base
atual, e recoletar não exige reinstalar nada. Para um pacote portável, que se
leve a outra máquina, use `--com-acervo`.

    python empacotar_mcpb.py --python <interpretador>

Gera `dist/ementario.mcpb`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

# Sem console, o stdout do Windows e cp1252 e qualquer acentuacao desta saida
# derruba o script -- aqui derrubou DEPOIS de o pacote estar pronto, com codigo
# de erro, o que faria uma automacao concluir que o empacotamento falhou.
for _f in (sys.stdout, sys.stderr):
    try:
        _f.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

RAIZ = Path(__file__).resolve().parent
CONSTRUCAO = RAIZ / "build" / "mcpb"
DESTINO = RAIZ / "dist" / "ementario.mcpb"
BANCO = RAIZ / "base" / "tcerj.sqlite"

# Versões de Python para as quais as dependências são empacotadas quando NÃO
# se fixa o interpretador. O Claude Desktop, nesse caso, pega o primeiro
# `python` do PATH dele, e não se sabe qual é: `pydantic_core` é binário
# compilado, um .pyd de cp312 não carrega no 3.13, daí um conjunto por versão.
#
# Com `--python`, esta lista NÃO é usada: o conjunto é o da versão daquele
# interpretador, consultada nele. Cravar as duas coisas em lugares diferentes
# já custou um pacote inútil — o de julho saiu com py312/py313/py314 e o
# manifesto fixado no 3.11 da Store, que procura lib/py311, não acha e
# encerra. Instala limpo e morre na primeira pergunta.
VERSOES = ("3.12", "3.13", "3.14")

ENTRADA = '''"""Ponto de entrada da extensão: sobe o Ementário por stdio."""
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent

# As dependências viajam dentro do pacote, separadas por versão de Python:
# `pydantic_core` é compilado, e o binário de uma versão não serve para outra.
MARCA = f"py{sys.version_info.major}{sys.version_info.minor}"
BIBLIOTECAS = AQUI / "lib" / MARCA
if not BIBLIOTECAS.is_dir():
    disponiveis = sorted(p.name for p in (AQUI / "lib").glob("py*"))
    print(
        f"Ementário: sem dependências para Python {sys.version_info.major}."
        f"{sys.version_info.minor}. O pacote traz: {', '.join(disponiveis) or 'nenhuma'}.",
        file=sys.stderr,
    )
    raise SystemExit(1)

sys.path.insert(0, str(BIBLIOTECAS))
sys.path.insert(0, str(AQUI))

# O `mcp` importa `pywintypes` no Windows. Instalado com `pip --target`, o
# pywin32 não roda seu pós-instalação: os módulos ficam em `win32/lib` e as
# DLLs em `pywin32_system32`, nenhum dos dois alcançável por padrão.
for _extra in ("win32", "pythonwin"):
    _caminho = BIBLIOTECAS / _extra
    if _caminho.is_dir():
        sys.path.insert(0, str(_caminho))
_lib_win32 = BIBLIOTECAS / "win32" / "lib"
if _lib_win32.is_dir():
    sys.path.insert(0, str(_lib_win32))

_dlls = BIBLIOTECAS / "pywin32_system32"
if _dlls.is_dir():
    os.add_dll_directory(str(_dlls))
    os.environ["PATH"] = str(_dlls) + os.pathsep + os.environ.get("PATH", "")

os.environ.setdefault("EMENTARIO_BANCO", str(AQUI.parent / "dados" / "tcerj.sqlite"))

from ementario.servidor import construir  # noqa: E402

construir().run(transport="stdio")
'''

MANIFESTO = {
    "manifest_version": "0.2",
    "name": "ementario",
    "display_name": "Ementário",
    "version": "1.0.0",
    "description": "Jurisprudência do TCE-RJ: acórdãos, súmulas e respostas a consulta.",
    "long_description": (
        "Consulta o acervo de jurisprudência do Tribunal de Contas do Estado do "
        "Rio de Janeiro coletado do portal público — ementas de acórdãos, "
        "súmulas, respostas a consulta e questões de ordem. Cada resultado traz "
        "a citação no formato de peça e o link do inteiro teor para conferência."
    ),
    "author": {"name": "Matheus Menegatti"},
    "server": {
        "type": "python",
        "entry_point": "server/main.py",
        "mcp_config": {
            # Trocado por um caminho absoluto quando se passa --python. O
            # Claude Desktop resolve "python" pelo PATH dele, e o primeiro
            # encontrado pode não servir — o desta máquina, 3.13, está com a
            # biblioteca padrão incompleta.
            "command": "python",
            "args": ["${__dirname}/server/main.py"],
            "env": {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
        },
    },
    # As dez que o servidor registra SEM o acervo normativo. As sete de norma
    # (pesquisar_normas, pesquisar_dispositivos, notas_tecnicas_sobre,
    # situacao_do_ato, historico_do_ato, ler_norma, listar_normas) só existem
    # quando NORMAS_BANCO aponta para um arquivo que exista, e não há cópia
    # local dele: declará-las aqui anunciaria ferramenta que não vai subir.
    "tools": [
        {"name": "pesquisar_jurisprudencia",
         "description": "Pesquisa a jurisprudência do TCE-RJ por palavras da ementa."},
        {"name": "pesquisar_inteiro_teor",
         "description": "Procura no texto integral dos acórdãos, não só na ementa."},
        {"name": "panorama_do_tema",
         "description": "Como o Tribunal decidiu um tema, por ano e por relator."},
        {"name": "sumulas_sobre",
         "description": "Súmulas do TCE-RJ sobre um assunto."},
        {"name": "ler_paginas",
         "description": "Lê páginas do inteiro teor de um documento."},
        {"name": "obter_documento",
         "description": "Devolve a ementa completa de um documento localizado."},
        {"name": "listar_documentos",
         "description": "Lista documentos por espécie, ano ou relator."},
        {"name": "cobertura_do_acervo",
         "description": "Volumes, período, relatores e limites da base."},
        {"name": "search", "description": "Busca compatível com pesquisa profunda."},
        {"name": "fetch", "description": "Recupera um documento pelo identificador."},
    ],
    "keywords": ["jurisprudência", "TCE-RJ", "direito", "contas públicas"],
    # `compatibility` fica de fora de propósito. É opcional, e foi o único
    # ponto que o Claude Desktop recusou ("Unrecognized key(s): python_version").
    # Sem um validador funcionando aqui para conferir a forma correta, declarar
    # menos é mais seguro do que chutar outra chave e falhar de novo na
    # instalação — que é onde o erro aparece.
}


def _exigencias() -> list[str]:
    """Lê o pin de `requirements-servidor.txt` em vez de repeti-lo aqui.

    Repetir custou caro duas vezes. Primeiro nos deploys: o requisito dizia
    `mcp>=1.28`, sem teto, a 2.0.0 saiu sem `mcp.server.fastmcp` e a imagem
    passou a falhar — corrigido em e4ab140. Mas a correção alcançou só o
    requirements; **esta linha aqui continuou pedindo `mcp>=1.28`**, e o
    próximo .mcpb sairia com a 2.0.0 mesmo com o deploy já consertado. Um
    pacote assim zipa, instala e só quebra na primeira pergunta do usuário,
    num log que ele não lê.

    É o defeito se repetindo pela mesma causa: duas declarações da mesma
    dependência divergem em silêncio. Agora existe uma só.
    """
    arquivo = RAIZ / "requirements-servidor.txt"
    linhas = [l.split("#")[0].strip()
              for l in arquivo.read_text(encoding="utf-8").splitlines()]
    exigencias = [l for l in linhas if l]
    if not exigencias:
        raise SystemExit(f"{arquivo} não declara nenhuma dependência.")
    return exigencias


def validar(pasta: Path) -> bool:
    """Passa o manifesto pelo validador oficial, se houver Node por perto.

    Empacotar não prova nada: um manifesto com uma chave fora do lugar zipa
    igual e só falha na hora de instalar, com uma mensagem que aparece na tela
    do usuário e não no build.

    Validador indisponível não é manifesto inválido: se o `npx` não roda, o que
    se sabe é que não se sabe — o pacote sai, com aviso.
    """
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        print("  aviso: npx ausente, manifesto NÃO validado.")
        return True

    resultado = subprocess.run(
        [npx, "--yes", "@anthropic-ai/mcpb", "validate", str(pasta / "manifest.json")],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    saida = (resultado.stdout + resultado.stderr).strip()
    if resultado.returncode == 0:
        print("  manifesto válido.")
        return True

    veredito = any(
        marca in saida.lower()
        for marca in ("invalid manifest", "unrecognized key", "validation")
    )
    if veredito:
        print("  " + "\n  ".join(saida.splitlines()[-8:]))
        return False

    print("  aviso: o validador não pôde ser executado; manifesto NÃO validado.")
    return True


def sem_espacos(caminho: str) -> str | None:
    """Devolve o caminho na forma curta 8.3 quando ele tiver espaços.

    O Claude Desktop quebra o `command` do manifesto nos espaços: um
    interpretador em "C:\\Users\\Fulano Silva\\..." vira o comando
    "C:\\Users\\Fulano" com o resto virando argumento. O nome curto do Windows
    ("FULANO~1") contorna isso sem depender de aspas que não são interpretadas.
    """
    if " " not in caminho:
        return caminho

    import ctypes

    buffer = ctypes.create_unicode_buffer(1024)
    tamanho = ctypes.windll.kernel32.GetShortPathNameW(caminho, buffer, 1024)
    curto = buffer.value if tamanho else ""
    # A geração de nomes 8.3 pode estar desligada no volume: sem conferir, o
    # que sai é um caminho que não existe.
    if curto and " " not in curto and Path(curto).exists():
        return curto
    return None


def conferir_interpretador(exe: str) -> bool:
    """Recusa um interpretador que não consiga importar o que o servidor usa.

    Um Python com a biblioteca padrão incompleta instala e roda `--version`
    sem reclamar, e só falha quando o servidor sobe — dentro do Claude, onde o
    erro fica escondido num log.
    """
    prova = "import html.entities, sqlite3, asyncio, json; print('ok')"
    resultado = subprocess.run([exe, "-I", "-c", prova],
                               capture_output=True, text=True)
    if resultado.returncode == 0:
        return True
    print(f"  {exe}\n  não serve: "
          f"{resultado.stderr.strip().splitlines()[-1][:110]}", file=sys.stderr)
    return False


def empacotar(python: str | None = None, com_acervo: bool = False) -> int:
    if python:
        if not Path(python).exists():
            print(f"Interpretador não encontrado: {python}", file=sys.stderr)
            return 1
        print("Conferindo o interpretador escolhido…")
        if not conferir_interpretador(python):
            return 1

        comando = sem_espacos(python)
        if comando is None:
            print(
                f"  O caminho tem espaços e não há nome curto 8.3 para ele:\n"
                f"    {python}\n"
                f"  O Claude Desktop quebraria o comando no primeiro espaço. "
                f"Aponte um interpretador em caminho sem espaços.",
                file=sys.stderr,
            )
            return 1
        if comando != python:
            print(f"  caminho tem espaço; usando o nome curto: {comando}")
            if not conferir_interpretador(comando):
                return 1

        MANIFESTO["server"]["mcp_config"]["command"] = comando
        versao = subprocess.run([comando, "--version"], capture_output=True,
                                text=True).stdout.strip()
        print(f"  fixado em {versao}")

        # A versão vem DELE, não de uma lista escrita aqui. É a única forma de
        # o conjunto de dependências não divergir do interpretador que vai
        # executá-las — e a divergência não aparece no build, aparece na
        # primeira pergunta do usuário.
        curta = subprocess.run(
            [comando, "-I", "-c",
             "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture_output=True, text=True).stdout.strip()
        if not curta:
            print("  não consegui ler a versão do interpretador.", file=sys.stderr)
            return 1
        versoes = (curta,)
        print(f"  dependências serão empacotadas só para {curta}")
    else:
        versoes = VERSOES

    if not BANCO.exists():
        print(f"Acervo não encontrado em {BANCO}. Rode a coleta antes.", file=sys.stderr)
        return 1

    if CONSTRUCAO.exists():
        shutil.rmtree(CONSTRUCAO)
    servidor = CONSTRUCAO / "server"
    servidor.mkdir(parents=True)

    print("Copiando o pacote…")
    shutil.copytree(
        RAIZ / "ementario", servidor / "ementario",
        ignore=shutil.ignore_patterns("__pycache__", "publicar.py"),
    )
    (servidor / "main.py").write_text(ENTRADA, encoding="utf-8")

    exigencias = _exigencias()
    print("  dependências:", ", ".join(exigencias))
    for versao in versoes:
        marca = "py" + versao.replace(".", "")
        print(f"Instalando as dependências para Python {versao}…")
        resultado = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet",
             "--target", str(servidor / "lib" / marca),
             "--python-version", versao, "--only-binary=:all:", *exigencias],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if resultado.returncode != 0:
            shutil.rmtree(servidor / "lib" / marca, ignore_errors=True)
            if len(versoes) == 1:
                # Com o interpretador fixado há uma só versão que importa, e
                # sem ela o pacote sobe sem poder importar nada. Falhar aqui,
                # não na máquina dele.
                print(f"  sem pacotes para {versao}: "
                      f"{resultado.stderr.strip()[-200:]}", file=sys.stderr)
                return 1
            # Uma versão sem rodas publicadas ainda não é motivo para desistir:
            # o pacote continua servindo as demais.
            print(f"  aviso: sem pacotes para {versao}, seguindo sem ela.")

    disponiveis = sorted(p.name for p in (servidor / "lib").glob("py*"))
    if not disponiveis:
        print("Nenhuma dependência empacotada.", file=sys.stderr)
        return 1
    print("  versões no pacote:", ", ".join(disponiveis))

    if com_acervo:
        tamanho = BANCO.stat().st_size / 2**30
        print(f"Copiando o acervo ({tamanho:.2f} GiB)…")
        (CONSTRUCAO / "dados").mkdir()
        shutil.copy2(BANCO, CONSTRUCAO / "dados" / "tcerj.sqlite")
    else:
        # O acervo fica onde está e a extensão o aponta. Copiar 2 GiB para
        # dentro do .mcpb dobra o uso de disco e, pior, CONGELA a base: cada
        # recoleta passaria a exigir reempacotar e reinstalar centenas de MB.
        # Por referência, o que a extensão serve é sempre a base atual.
        #
        # O caminho vai na forma curta quando tiver espaço. O Claude Desktop
        # quebra o `command` do manifesto nos espaços; se fizer o mesmo com o
        # valor de uma variável, o servidor sobe apontando para um arquivo que
        # não existe — e o sintoma seria acervo vazio, não erro.
        referencia = sem_espacos(str(BANCO.resolve()))
        if referencia is None:
            print(
                f"  O caminho do acervo tem espaços e não há nome curto 8.3:\n"
                f"    {BANCO}\n"
                f"  Use --com-acervo para embutir a base no pacote.",
                file=sys.stderr,
            )
            return 1
        MANIFESTO["server"]["mcp_config"]["env"]["EMENTARIO_BANCO"] = referencia
        print(f"Acervo por referência: {referencia}")
        print(f"  ({BANCO.stat().st_size / 2**30:.2f} GiB, fora do pacote)")

    (CONSTRUCAO / "manifest.json").write_text(
        json.dumps(MANIFESTO, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("Validando o manifesto…")
    if not validar(CONSTRUCAO):
        print("\nManifesto inválido; nada foi empacotado.", file=sys.stderr)
        return 1

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    if DESTINO.exists():
        DESTINO.unlink()
    print("Compactando…")
    with zipfile.ZipFile(DESTINO, "w", zipfile.ZIP_DEFLATED) as pacote:
        for caminho in sorted(CONSTRUCAO.rglob("*")):
            if caminho.is_file() and "__pycache__" not in caminho.parts:
                pacote.write(caminho, caminho.relative_to(CONSTRUCAO))

    tamanho = DESTINO.stat().st_size / 1024 / 1024
    print(f"\n{DESTINO}  ({tamanho:.1f} MB)")
    print("Instale arrastando o arquivo para Configurações → Extensões do Claude.")
    return 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        prog="python empacotar_mcpb.py",
        description="Empacota o Ementário como extensão do Claude Desktop.",
    )
    parser.add_argument(
        "--python",
        metavar="EXE",
        help="fixa o interpretador no manifesto, em vez de deixar o Claude "
             "escolher pelo PATH. Use quando o Python que ele acha primeiro "
             "não servir.",
    )
    parser.add_argument(
        "--com-acervo",
        action="store_true",
        help="embute a base no pacote em vez de apontá-la por EMENTARIO_BANCO. "
             "Pacote portável, mas pesado, e o acervo nele não acompanha as "
             "recoletas seguintes.",
    )
    argumentos = parser.parse_args()
    raise SystemExit(empacotar(argumentos.python, argumentos.com_acervo))
