# -*- coding: utf-8 -*-
"""Gera o LEIA-ME.md do acervo, com todo numero contado do banco.

Este arquivo existe porque o LEIA-ME envelheceu QUATRO vezes. Ele trazia
quinze numeros escritos a mao -- volumes, eixos, decadas, especies, criterios
de selecao -- e cada coleta nova os deixava errados sem dar erro nenhum. Um
registro errado nao quebra: so informa errado, e quem o le nao tem como
desconfiar.

A mesma licao ja estava escrita no `INSTRUCOES_MCP.md` deste projeto, depois
que a cobertura, o tamanho do recorte, as instrucoes do servidor e o manifesto
do .mcpb erraram pelo mesmo motivo: a resposta e CONTAR, nao escrever.

Duas armadilhas medidas em 18/11/2026, que esta rotina resolve de vez:

1. `tem_texto=1` NAO e "tem inteiro teor". Sao 22.579 contra 23.429 -- a
   diferenca sao os 850 PDFs sem camada de texto, digitalizacao sem OCR. O
   servidor define o inteiro teor por TER PAGINA (`acervo.py`:138), e e essa
   definicao que se usa aqui. O LEIA-ME antigo misturava as duas.

2. Os arquivos de falha existem em DUAS copias. A viva fica junto aos PDFs
   (`caminhos.BASE`), porque e o coletor que a escreve; a que estava na pasta
   dos registros parou em 02/08 e dizia 38 documentos recusados quando a viva
   ja tinha 39. O LEIA-ME lia a parada.

    python leia_me.py            grava
    python leia_me.py --conferir so compara e acusa divergencia
"""
import collections
import os
import sqlite3
import sys

from caminhos import BASE, DB, REGISTROS

# Quem tem inteiro teor e quem tem pagina lida. Mesma definicao do servidor.
COM_PAGINA = "(SELECT codigo FROM paginas GROUP BY codigo)"

PORTAL = "https://documentacao.pge.rj.gov.br/bnportal/pt-BR/"


def br(n):
    return "{:,}".format(n).replace(",", ".")


def recusados():
    """Os documentos que o portal nao entrega, lidos do arquivo VIVO.

    Um codigo reaparece a cada coleta que tenta de novo, entao linha nao e
    documento: conta-se codigo distinto. Hoje sao 77 linhas para 39
    documentos.
    """
    por_codigo = {}
    for nome in ("_falhas_download.txt", "_falhas_download_resto.txt"):
        caminho = os.path.join(BASE, nome)
        if not os.path.exists(caminho):
            continue
        with open(caminho, encoding="utf-8", errors="replace") as f:
            for linha in f:
                campos = linha.rstrip("\n").rstrip("\r").split("\t")
                if len(campos) < 4 or not campos[0].strip().isdigit():
                    continue
                por_codigo[int(campos[0])] = campos[3]
    erros = collections.Counter()
    for motivo in por_codigo.values():
        erros["404" if "404" in motivo else "403" if "403" in motivo else "outro"] += 1
    return por_codigo, erros


def medir(con):
    q = lambda s: con.execute(s).fetchone()[0]  # noqa: E731
    d = {
        "integral": q("SELECT COUNT(*) FROM documentos"),
        "recorte": q("SELECT COUNT(*) FROM documentos WHERE no_recorte=1"),
        "teor": q("SELECT COUNT(*) FROM documentos WHERE codigo IN %s" % COM_PAGINA),
        "so_ficha": q("SELECT COUNT(*) FROM documentos WHERE codigo NOT IN %s" % COM_PAGINA),
        "sem_camada": q("SELECT COUNT(*) FROM documentos WHERE codigo IN %s AND tem_texto=0"
                        % COM_PAGINA),
        "recorte_teor": q("SELECT COUNT(*) FROM documentos WHERE no_recorte=1 AND codigo IN %s"
                          % COM_PAGINA),
        "recorte_ficha": q("SELECT COUNT(*) FROM documentos WHERE no_recorte=1 "
                           "AND codigo NOT IN %s" % COM_PAGINA),
        "paginas": q("SELECT COUNT(*) FROM paginas"),
    }
    d["ano_min"], d["ano_max"] = con.execute(
        "SELECT MIN(ano), MAX(ano) FROM documentos WHERE ano > 0").fetchone()
    d["criterios"] = con.execute(
        "SELECT criterio, COUNT(*) FROM documentos WHERE no_recorte=1 "
        "GROUP BY criterio ORDER BY 2 DESC").fetchall()
    d["decadas"] = con.execute(
        "SELECT (ano/10)*10, COUNT(*) FROM documentos WHERE no_recorte=1 AND ano>0 "
        "GROUP BY 1 ORDER BY 1").fetchall()
    d["tipos"] = con.execute(
        "SELECT tipo, COUNT(*) FROM documentos WHERE no_recorte=1 AND tipo IS NOT NULL "
        "GROUP BY tipo ORDER BY 2 DESC LIMIT 8").fetchall()
    # Os eixos vivem num campo unico, separados por ';' -- nao por '|'. Dividir
    # pelo separador errado nao da erro: devolve as COMBINACOES como se fossem
    # eixos ("Licitacao; Contratacao direta"), e a tabela sai plausivel e falsa.
    eixos = collections.Counter()
    for (e,) in con.execute("SELECT eixos FROM documentos WHERE no_recorte=1 "
                            "AND eixos IS NOT NULL AND eixos <> ''"):
        for x in e.split(";"):
            if x.strip():
                eixos[x.strip()] += 1
    d["eixos"] = eixos.most_common()
    d["sem_eixo"] = q("SELECT COUNT(*) FROM documentos WHERE no_recorte=1 "
                      "AND (eixos IS NULL OR eixos = '')")
    return d


def montar(d, coletado_em, recusa, erros):
    tabela = lambda pares: "\n".join(  # noqa: E731
        "| %s | %s |" % (k, br(v)) for k, v in pares)
    decadas = ", ".join("%s dos anos %d" % (br(v), k) for k, v in d["decadas"])
    # Sem tentar pluralizar: "7.936 parecer" sai errado e "7.936 pareceres"
    # exige saber o plural de cada especie que a PGE vier a cadastrar.
    especies = ", ".join("%s (%s)" % (k.lower(), br(v)) for k, v in d["tipos"])
    criterios = {k: v for k, v in d["criterios"]}
    motivos = []
    if erros.get("403"):
        motivos.append("%d com HTTP 403 (acesso restrito do próprio sistema)" % erros["403"])
    if erros.get("404"):
        motivos.append("%d com HTTP 404 (ficha cadastrada, arquivo sumido do portal)"
                       % erros["404"])

    return """# Pareceres da PGE-RJ sobre contratações, acordos e parcerias

Extraído do acervo público da Procuradoria-Geral do Estado do Rio de Janeiro
(<{portal}>) em **{coleta}**.

> Os números deste arquivo são **contados do banco**, não escritos à mão.
> Ele envelheceu quatro vezes antes disso. Para regerá-lo:
> `cd pipeline && python leia_me.py`.

## O que tem aqui

| Arquivo | Conteúdo |
|---|---|
| `01_nucleo_contratacoes_parcerias.csv` | **{recorte} documentos** sobre contratação, acordos e parcerias. É o arquivo de trabalho. |
| `02_acervo_integral_PGE-RJ.csv` | **{integral} documentos** — o acervo inteiro da PGE-RJ, para conferência e para buscas fora do tema. |
| `.jsonl` correspondentes | Mesmos dados em formato estruturado (assuntos, membros e anexos como listas). |
| `PDFs/<ano>/` | **{teor} inteiros teores** — moraram aqui até 23/08/2026 e estão em `D:\\PGE-RJ_Pareceres_Contratacoes\\PDFs`, no HD externo. Um arquivo por documento, `<código>_<nome original>.pdf`, em subpastas por ano ({ano_min} a {ano_max}). |
| `_falhas_download*.txt` | Os documentos que o portal recusa servir. **A cópia viva fica com os PDFs, em `D:\\PGE-RJ_Pareceres_Contratacoes`** — é o coletor que a escreve. A que está aqui pode estar parada. |

CSV com separador `;` e codificação UTF-8 com BOM — abre direto no Excel em português.

## Volumes

| | |
|---|---|
| Documentos no acervo integral | {integral} |
| No recorte de contratações | {recorte} |
| Com inteiro teor (PDF lido) | {teor} |
| Só ficha e ementa, sem PDF no portal | {so_ficha} |
| PDF existe mas é digitalização sem camada de texto | {sem_camada} |
| Páginas indexadas | {paginas} |
| Período | {ano_min} a {ano_max} |

"Com inteiro teor" é quem tem página lida — a mesma definição que o servidor
usa. Não confunda com `tem_texto`: os {sem_camada} documentos digitalizados sem
OCR têm PDF e não têm texto, e contá-los de um jeito ou de outro muda o número
em {sem_camada} unidades.

## Colunas

`codigo` · `tipo` · `titulo` · `numero` · `data` · `ano` · `eixos` · `criterio` · `ementa` ·
`assuntos` (vocabulário indexado pela PGE, inclusive as normas citadas) · `procuradores` ·
`setores` · `orgao_interessado` · `processo` (nº SEI) · `precedentes` (pareceres citados) ·
`tem_pdf` · `arquivos` · `url_pdf` (link direto ao inteiro teor) · `url_ficha`.

## Eixos temáticos

Um documento pode ter mais de um; {sem_eixo} do recorte não têm nenhum. Os
rótulos vão **sem acento, exatamente como estão gravados** na coluna `eixos` —
é por essa grafia que se filtra o CSV, e no campo eles vêm separados por `;`.

| Eixo | Documentos |
|---|---|
{eixos}

Cobertura temporal do recorte: {decadas}.
Por espécie: {especies}.

## Como a seleção foi feita — e por que isso importa

A busca do portal varre o texto integral, então uma consulta por "licitação" ou "contrato"
devolve muito parecer que apenas menciona a palavra de passagem: projeto de lei sobre merenda
escolar, averbação de tempo de serviço, regime de recuperação fiscal. Numa primeira tentativa,
46% do resultado era ruído desse tipo.

Por isso o método foi outro: **baixei os metadados do acervo inteiro ({integral} registros) e fiz
a seleção localmente**, sobre a ementa, os assuntos indexados pelos bibliotecários da PGE e as
normas citadas. A coluna `criterio` diz por que cada documento entrou:

- **`descritor forte`** ({c_forte}) — a ementa ou os assuntos trazem expressão que por si só
  caracteriza a matéria: licitação, pregão, termo aditivo, inexigibilidade, contrato de gestão,
  termo de fomento, concessão de serviço público, etc.
- **`lei de regencia`** ({c_lei}) — cita 8.666/93, 14.133/21, 10.520/02, 13.019/14, 8.987/95,
  11.079/04, 9.637/98, 9.790/99, 12.462/11, 13.303/16, 11.107/05.
- **`termo ambiguo corroborado`** ({c_ambiguo}) — termo genérico ("contrato", "prorrogação",
  "concessão") acompanhado de vocabulário de contratação. **É a faixa menos precisa.** Ainda há
  ruído aqui: reajuste de gratificação de servidor, crédito tributário, posse de imóvel. Se
  quiser trabalhar só com o que é seguro, filtre a coluna `criterio` pelas duas primeiras.

Testei o recall em onze temas-chave (organização social, contrato de gestão, termo de
fomento/colaboração, convênio, licitação, OSCIP, PPP, termo aditivo, dispensa e inexigibilidade,
concessão de serviço público, cessão e permissão de uso): **nenhum documento cuja ementa
menciona esses temas ficou de fora** da seleção.

## Limites

- Os `eixos` e o `criterio` são classificação minha, não da PGE. Servem para filtrar, não para
  citar.
- {recorte_ficha} documentos do recorte não têm PDF no portal — só a ficha e a ementa. A coluna
  `tem_pdf` identifica quais.
- **{recusados} documentos têm PDF cadastrado e o portal recusa entregá-lo**: {motivos}. Não é
  falha de rede: as tentativas se repetem a cada coleta. A ementa deles continua no CSV.
- Parecer da PGE-RJ vincula a Administração estadual fluminense nos termos da legislação própria;
  para um município é precedente persuasivo, não norma. E parecer envelhece: {anteriores} dos
  {integral} documentos são anteriores a 2021. Confira a data e a norma de regência antes de
  usar em peça.
""".format(
        portal=PORTAL,
        coleta=coletado_em,
        integral=br(d["integral"]),
        recorte=br(d["recorte"]),
        teor=br(d["teor"]),
        so_ficha=br(d["so_ficha"]),
        sem_camada=br(d["sem_camada"]),
        paginas=br(d["paginas"]),
        ano_min=d["ano_min"],
        ano_max=d["ano_max"],
        eixos=tabela(d["eixos"]),
        sem_eixo=br(d["sem_eixo"]),
        decadas=decadas,
        especies=especies,
        c_forte=br(criterios.get("descritor forte", 0)),
        c_lei=br(criterios.get("lei de regencia", 0)),
        c_ambiguo=br(criterios.get("termo ambiguo corroborado", 0)),
        recorte_ficha=br(d["recorte_ficha"]),
        recusados=len(recusa),
        motivos="; ".join(motivos) or "motivo não registrado",
        anteriores=br(d["anteriores"]),
    )


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    d = medir(con)
    d["anteriores"] = con.execute(
        "SELECT COUNT(*) FROM documentos WHERE ano > 0 AND ano < 2021").fetchone()[0]
    con.close()

    aqui = os.path.dirname(os.path.abspath(__file__))
    coletado = os.path.join(aqui, "coletado_em.txt")
    quando = (open(coletado, encoding="utf-8").read().strip()
              if os.path.exists(coletado) else "data desconhecida")
    if "-" in quando:
        a, m, dia = quando.split("-")
        quando = "%s/%s/%s" % (dia, m, a)

    recusa, erros = recusados()
    texto = montar(d, quando, recusa, erros)
    destino = os.path.join(REGISTROS, "LEIA-ME.md")

    if "--conferir" in sys.argv:
        antigo = (open(destino, encoding="utf-8").read()
                  if os.path.exists(destino) else "")
        if antigo == texto:
            print("LEIA-ME.md esta em dia.")
            return 0
        print("LEIA-ME.md DIVERGE do banco. Rode sem --conferir para regerar.",
              file=sys.stderr)
        return 1

    with open(destino, "w", encoding="utf-8") as f:
        f.write(texto)
    print("gravado: %s" % destino)
    print("  %s documentos | %s com inteiro teor | %s paginas | coleta de %s"
          % (br(d["integral"]), br(d["teor"]), br(d["paginas"]), quando))
    print("  recorte: %s | so ficha: %s | recusados pelo portal: %d"
          % (br(d["recorte"]), br(d["so_ficha"]), len(recusa)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
