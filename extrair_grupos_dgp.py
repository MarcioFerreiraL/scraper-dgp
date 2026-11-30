"""Extrai do Diretório de Grupos de Pesquisa do CNPq (dgp.cnpq.br) todos os
grupos de uma instituição e a página completa ("espelho") de cada um.

Uso:
    ~/.venvs/playwright/bin/python -I extrair_grupos_dgp.py            # tudo
    ~/.venvs/playwright/bin/python -I extrair_grupos_dgp.py --limite 5 # teste

Etapas (cada uma reaproveita o que já foi feito, então dá para rodar de novo
se cair no meio):
  1. Busca: faz a consulta parametrizada e salva a lista em saida/lista_grupos.json.
  2. Espelhos: abre a página de cada grupo e salva os dados em saida/cache/<id>.json.
  3. Planilhas: junta tudo em CSVs e em saida/grupos.json.

Para refazer a busca do zero, apague saida/lista_grupos.json.

Modo de verificação periódica (para o Sistema de Gestão de Pesquisa chamar):
    python extrair_grupos_dgp.py --atualizar
  Faz uma extração nova em saida/rodadas/AAAA-MM-DD/, compara com a rodada
  anterior e grava novidades.json na rodada. A última linha impressa é o
  resumo em JSON ({"rodada": ..., "novos": n, "removidos": n, "alterados": n}).
Os arquivos de saida/ têm nomes de pessoas (dados públicos do CNPq, mas pessoais):
não os coloque em repositório.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

os.environ.setdefault("PLAYWRIGHT_HOST_PLATFORM_OVERRIDE", "ubuntu24.04-x64")

URL_BUSCA = "http://dgp.cnpq.br/dgp/faces/consulta/consulta_parametrizada.jsf"
F = "#idFormConsultaParametrizada\\:"
PAUSA = 1.5  # segundos entre um grupo e outro, para não sobrecarregar o CNPq

BASE = Path(__file__).resolve().parent / "saida"
PASTA = BASE
CACHE = PASTA / "cache"
LISTA = PASTA / "lista_grupos.json"


def usar_pasta(pasta):
    global PASTA, CACHE, LISTA
    PASTA = Path(pasta)
    CACHE = PASTA / "cache"
    LISTA = PASTA / "lista_grupos.json"


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- etapa 1
def escolher(pg, campo, rotulo):
    """Escolhe uma opção num seletor do PrimeFaces (Região, UF, Instituição)."""
    pg.click(f"{F}{campo} label")
    pg.wait_for_timeout(500)
    painel = pg.locator(f"[id='idFormConsultaParametrizada:{campo}_panel'] li")
    painel.get_by_text(rotulo, exact=True).click()
    pg.wait_for_timeout(2500)


def buscar_lista(ctx, regiao, uf, instituicao, limite):
    pg = ctx.new_page()
    pg.goto(URL_BUSCA, timeout=90000)
    pg.select_option(F + "unidAnalise", "1")  # Consultar por: Grupo
    pg.wait_for_timeout(1500)
    pg.click(F + "buscaRefinada")  # abre os filtros
    pg.wait_for_timeout(3000)
    escolher(pg, "idRegiao", regiao)
    escolher(pg, "idUF", uf)
    escolher(pg, "idInst", instituicao)
    pg.click(F + "idPesquisar")
    pg.wait_for_selector("text=Total de registros", timeout=90000)
    total = int(re.search(r"Total de registros:\s*(\d+)", pg.inner_text("body")).group(1))
    log(f"Busca: {total} grupos encontrados")

    # 100 por página para percorrer menos páginas
    pg.select_option("select.ui-paginator-rpp-options", "100")
    pg.wait_for_timeout(4000)

    grupos = []
    while True:
        links = pg.locator("a[id$=':idBtnVisualizarEspelhoGrupo']")
        for i in range(links.count()):
            if limite and len(grupos) >= limite:
                break
            link = links.nth(i)
            nome = link.inner_text().strip()
            with ctx.expect_page(timeout=60000) as nova:
                link.click()
            espelho = nova.value
            espelho.wait_for_load_state("domcontentloaded", timeout=90000)
            texto = espelho.inner_text("body")
            m = re.search(r"dgp\.cnpq\.br/dgp/espelhogrupo/(\d+)", texto)
            espelho.close()
            if not m:
                log(f"  ! sem endereço permanente: {nome}")
                continue
            grupos.append({"id": m.group(1), "nome": nome,
                           "url": f"http://dgp.cnpq.br/dgp/espelhogrupo/{m.group(1)}"})
            log(f"  {len(grupos)}/{total} {nome[:70]}")
            time.sleep(PAUSA)
        if limite and len(grupos) >= limite:
            break
        proxima = pg.locator(".ui-paginator-next:not(.ui-state-disabled)").first
        if proxima.count() == 0:
            break
        primeiro = links.first.inner_text()
        proxima.click()
        pg.wait_for_function(
            "t => document.querySelector(\"a[id$=':idBtnVisualizarEspelhoGrupo']\")?.innerText !== t",
            arg=primeiro, timeout=90000)
    pg.close()
    if not limite and len(grupos) != total:
        log(f"Atenção: a busca diz {total} grupos, mas foram lidos {len(grupos)}.")
    return grupos


# ---------------------------------------------------------------- etapa 2
EXTRAIR = r"""() => {
  const limpo = s => (s || '').replace(/\s+/g, ' ').trim();
  const h1 = [...document.querySelectorAll('h1')];
  const titulo = limpo(h1[h1.length - 1]?.innerText);
  const secoes = [...document.querySelectorAll('fieldset')].map(f => {
    const campos = {};
    f.querySelectorAll('.control-group').forEach(g => {
      const rotulo = limpo(g.querySelector('label')?.innerText).replace(/:$/, '');
      const c = g.querySelector('.controls');
      if (!rotulo || !c) return;
      const copia = c.cloneNode(true);
      copia.querySelectorAll('button, script, .ui-tooltip').forEach(e => e.remove());
      copia.querySelectorAll('br').forEach(e => e.replaceWith('\n'));
      campos[rotulo] = copia.innerText.split('\n').map(limpo).filter(Boolean).join('; ');
    });
    const tabelas = [...f.querySelectorAll('table')].map(t => {
      const cab = [...t.querySelectorAll('thead th')].map(x => limpo(x.innerText));
      const linhas = [...t.querySelectorAll('tbody tr')].map(tr => {
        const cel = [...tr.querySelectorAll('td')];
        if (cel.length < 2 && /Nenhum registro/i.test(tr.innerText)) return null;
        const valores = cel.map(td => {
          const copia = td.cloneNode(true);
          copia.querySelectorAll('button, script, .ui-tooltip, a').forEach(e => e.remove());
          return limpo(copia.innerText);
        });
        return {valores};
      }).filter(Boolean);
      return {cabecalho: cab, linhas};
    });
    const copia = f.cloneNode(true);
    copia.querySelectorAll('legend, table, .control-group, script, button').forEach(e => e.remove());
    return {secao: limpo(f.querySelector('legend')?.innerText), campos, tabelas,
            texto: limpo(copia.innerText)};
  });
  return {titulo, secoes};
}"""


def extrair_espelhos(ctx, grupos):
    CACHE.mkdir(parents=True, exist_ok=True)
    pg = ctx.new_page()
    pg.route("**/*", lambda rota: rota.abort())  # não carrega CSS/JS externos
    feitos = 0
    for n, g in enumerate(grupos, 1):
        arq = CACHE / f"{g['id']}.json"
        if arq.exists():
            continue
        for tentativa in range(3):
            try:
                # Download sem cookies: na mesma sessão o site devolve o último
                # grupo visitado em vez do grupo do endereço.
                req = urllib.request.Request(g["url"], headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    html = r.read().decode("utf-8", errors="replace")
                pg.set_content(html, wait_until="domcontentloaded")
                dados = pg.evaluate(EXTRAIR)
                if not dados["secoes"]:
                    raise RuntimeError("página sem seções")
                break
            except Exception as e:  # rede instável: tenta de novo
                log(f"  ! erro em {g['id']} (tentativa {tentativa + 1}): {e}")
                time.sleep(5)
        else:
            continue
        dados.update(id=g["id"], url=g["url"], nome_busca=g["nome"])
        arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        feitos += 1
        log(f"  {n}/{len(grupos)} {g['nome'][:70]}")
        time.sleep(PAUSA)
    pg.close()
    log(f"Espelhos: {feitos} baixados agora, {len(list(CACHE.glob('*.json')))} no total")


# ---------------------------------------------------------------- etapa 3
TIPOS_MEMBRO = {"Pesquisadores": "Pesquisador", "Estudantes": "Estudante",
                "Técnicos": "Técnico", "Colaboradores estrangeiros": "Colaborador estrangeiro"}


def gravar_csv(nome, linhas, colunas=None):
    if colunas is None:
        colunas = []
        for l in linhas:
            for k in l:
                if k not in colunas:
                    colunas.append(k)
    with open(PASTA / nome, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=colunas, delimiter=";")
        w.writeheader()
        w.writerows(linhas)
    log(f"  {nome}: {len(linhas)} linhas")


def montar_planilhas(grupos):
    todos, g_linhas, linhas_pesq, membros, parceiras, incts, indicadores, redes = ([] for _ in range(8))
    for g in grupos:
        arq = CACHE / f"{g['id']}.json"
        if not arq.exists():
            continue
        d = json.loads(arq.read_text(encoding="utf-8"))
        todos.append(d)
        base = {"grupo_id": d["id"], "grupo": d["titulo"] or d["nome_busca"]}
        linha = {"id": d["id"], "nome": base["grupo"], "url": d["url"]}
        for s in d["secoes"]:
            sec = s["secao"]
            for k, v in s["campos"].items():
                linha[k] = v
            if sec.startswith("Repercuss") and s["texto"]:  # texto livre da seção
                linha["Repercussões (texto)"] = s["texto"]
            for t in s["tabelas"]:
                cab = t["cabecalho"]
                for l in t["linhas"]:
                    v = l["valores"]
                    if sec.startswith("Linhas de pesquisa"):
                        linhas_pesq.append({**base, "linha": v[0],
                                            "estudantes": v[1] if len(v) > 1 else "",
                                            "pesquisadores": v[2] if len(v) > 2 else ""})
                    elif sec.startswith("Recursos humanos") and cab and cab[0] in TIPOS_MEMBRO:
                        egresso = any("Período" in c for c in cab)
                        membros.append({**base, "tipo": TIPOS_MEMBRO[cab[0]],
                                        "situacao": "Egresso" if egresso else "Atual",
                                        "nome": v[0],
                                        "formacao_ou_pais": "" if egresso else (v[1] if len(v) > 1 else ""),
                                        "data_inclusao": "" if egresso else (v[2] if len(v) > 2 else ""),
                                        "periodo": v[1] if egresso and len(v) > 1 else ""})
                    elif sec.startswith("Instituições parceiras"):
                        parceiras.append({**base, "instituicao": v[0],
                                          "sigla": v[1] if len(v) > 1 else "",
                                          "uf": v[2] if len(v) > 2 else ""})
                    elif sec.startswith("INCTs"):
                        incts.append({**base, "inct": v[0]})
                    elif sec.startswith("Indicadores"):
                        indicadores.append({**base, **{c: v[i] for i, c in enumerate(cab) if i < len(v)}})
                    elif sec.startswith("Repercuss"):
                        redes.append({**base, **{c or f"col{i}": v[i] for i, c in enumerate(cab) if i < len(v)}})
        g_linhas.append(linha)

    log("Planilhas em " + str(PASTA))
    gravar_csv("grupos.csv", g_linhas)
    gravar_csv("linhas_de_pesquisa.csv", linhas_pesq,
               ["grupo_id", "grupo", "linha", "estudantes", "pesquisadores"])
    gravar_csv("membros.csv", membros,
               ["grupo_id", "grupo", "tipo", "situacao", "nome", "formacao_ou_pais",
                "data_inclusao", "periodo"])
    gravar_csv("instituicoes_parceiras.csv", parceiras, ["grupo_id", "grupo", "instituicao", "sigla", "uf"])
    gravar_csv("incts_parceiras.csv", incts, ["grupo_id", "grupo", "inct"])
    gravar_csv("indicadores_rh.csv", indicadores)
    gravar_csv("redes_e_sites.csv", redes)
    (PASTA / "grupos.json").write_text(json.dumps(todos, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  grupos.json: {len(todos)} grupos")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instituicao", default="Universidade de Pernambuco")
    ap.add_argument("--uf", default="Pernambuco")
    ap.add_argument("--regiao", default="Nordeste")
    ap.add_argument("--limite", type=int, default=0, help="só os N primeiros grupos (teste)")
    ap.add_argument("--ver", action="store_true", help="mostra o navegador")
    ap.add_argument("--atualizar", action="store_true",
                    help="extração nova em saida/rodadas/<hoje> e comparação com a anterior")
    a = ap.parse_args()
    anterior = None
    if a.atualizar:
        rodadas = BASE / "rodadas"
        hoje = time.strftime("%Y-%m-%d")
        anteriores = sorted(p for p in rodadas.glob("*/grupos.json") if p.parent.name != hoje)
        if anteriores:
            anterior = anteriores[-1]
        elif (BASE / "grupos.json").exists():
            anterior = BASE / "grupos.json"
        usar_pasta(rodadas / hoje)
    PASTA.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        nav = p.chromium.launch(headless=not a.ver)
        ctx = nav.new_context(locale="pt-BR")
        ctx.set_default_timeout(90000)
        if LISTA.exists():
            grupos = json.loads(LISTA.read_text(encoding="utf-8"))
            log(f"Busca: usando a lista salva ({len(grupos)} grupos). Apague {LISTA.name} para buscar de novo.")
        else:
            log("1/3 Buscando os grupos...")
            grupos = buscar_lista(ctx, a.regiao, a.uf, a.instituicao, a.limite)
            if not a.limite:  # um teste com --limite não deve virar a lista oficial
                LISTA.write_text(json.dumps(grupos, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.limite:
            grupos = grupos[: a.limite]
        log("2/3 Lendo a página de cada grupo...")
        extrair_espelhos(ctx, grupos)
        nav.close()
    log("3/3 Montando as planilhas...")
    montar_planilhas(grupos)
    if a.atualizar:
        resumo = {"rodada": PASTA.name, "anterior": str(anterior) if anterior else None}
        if anterior:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from comparar import comparar
            atual = json.loads((PASTA / "grupos.json").read_text(encoding="utf-8"))
            novidades = comparar(json.loads(anterior.read_text(encoding="utf-8")), atual)
            (PASTA / "novidades.json").write_text(
                json.dumps(novidades, ensure_ascii=False, indent=1), encoding="utf-8")
            resumo.update(novidades["resumo"])
        print(json.dumps(resumo, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    sys.exit(main())
