# scraper-dgp

Extrai do [Diretório dos Grupos de Pesquisa do CNPq](http://dgp.cnpq.br) todos os grupos de uma instituição (por padrão, a Universidade de Pernambuco) com a página completa de cada um (o "espelho"): identificação, linhas de pesquisa, membros, instituições parceiras, indicadores e redes.

Faz parte do trabalho da PROPEGI/UPE. O **Sistema de Gestão de Pesquisa** chama este extrator de tempos em tempos para saber o que mudou no CNPq.

## Por que um raspador

O CNPq não tem API pública do Diretório, e o botão Exportar do site traz só o nome, os líderes e a área. A busca é JSF/PrimeFaces com estado de sessão, então só funciona com navegador (Playwright).

## Como rodar

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium

.venv/bin/python extrair_grupos_dgp.py --limite 3   # teste rápido
.venv/bin/python extrair_grupos_dgp.py              # extração completa (~25 min)
.venv/bin/python extrair_grupos_dgp.py --atualizar  # verificação periódica
```

Opções: `--instituicao`, `--uf`, `--regiao` (padrão: Universidade de Pernambuco, Pernambuco, Nordeste), `--limite N` e `--ver` (mostra o navegador).

A extração retoma de onde parou se cair no meio: a lista fica em `saida/lista_grupos.json` e cada grupo em `saida/cache/<id>.json`.

## Verificação periódica (`--atualizar`)

1. Faz uma extração nova em `saida/rodadas/AAAA-MM-DD/` (rodar duas vezes no mesmo dia continua a mesma rodada).
2. Compara com a rodada anterior usando `comparar.py`.
3. Grava `novidades.json` na rodada e imprime o resumo em JSON na **última linha** da saída:

```json
{"rodada": "2026-12-01", "anterior": "saida/rodadas/2026-11-23/grupos.json", "novos": 2, "removidos": 0, "alterados": 14, "total_atual": 264}
```

O `novidades.json` lista os grupos novos, os removidos e, para os alterados, quais seções mudaram.

### Com Docker

```bash
docker build -t scraper-dgp .
docker run --rm -v "$PWD/saida:/app/saida" scraper-dgp               # --atualizar
docker run --rm -v "$PWD/saida:/app/saida" scraper-dgp --limite 3    # outras opções
```

Sugestão de uso: o Sistema de Gestão de Pesquisa agenda a execução (uma vez por mês é suficiente: os grupos mudam pouco), lê a última linha e, se houver novidades, importa o `novidades.json`.

## Execução automática (GitHub Actions)

O workflow [`.github/workflows/atualizar-grupos.yml`](.github/workflows/atualizar-grupos.yml) roda **todo dia 1, às 05:00 UTC**, e também sob demanda (aba Actions, "Run workflow").

1. Copia a última rodada guardada em `cache/ultima-rodada/grupos.json` para servir de comparação (o runner começa vazio).
2. Roda `extrair_grupos_dgp.py --atualizar` (cerca de 25 min).
3. Se a extração trouxe pelo menos 80% dos grupos da anterior, troca o cache e grava no repositório:
   - `cache/ultima-rodada/grupos.json`: os grupos da rodada (a próxima comparação parte daqui);
   - `cache/ultima-rodada/novidades.json`: o que mudou (novos, removidos, alterados);
   - `cache/ultima-rodada/resumo.json`: a linha de resumo.
4. Guarda a rodada completa (planilhas) como artefato por 30 dias.

O **Sistema de Gestão de Pesquisa** pode ler `cache/ultima-rodada/novidades.json` (ou o `resumo.json`, mais leve) em vez de rodar o extrator.

No teste manual, o campo `limite` roda só alguns grupos e **não** atualiza o cache.

> O `cache/` tem nomes de líderes e membros (dados públicos do Diretório do CNPq). O repositório deve ficar **privado**.

## Saída

Em `saida/` (separador `;`, UTF-8 com BOM): `grupos.csv`, `linhas_de_pesquisa.csv`, `membros.csv`, `instituicoes_parceiras.csv`, `incts_parceiras.csv`, `indicadores_rh.csv`, `redes_e_sites.csv` e `grupos.json`.

> **Dados pessoais:** a saída tem nomes de pessoas (dados públicos do CNPq, mas pessoais). A pasta `saida/` está no `.gitignore` e **não deve ser versionada** nem publicada.

## Cuidados com o site do CNPq

- Pausa de 1,5 s entre os pedidos, para não sobrecarregar o site.
- Na mesma sessão, o endereço permanente (`dgp.cnpq.br/dgp/espelhogrupo/<id>`) devolve o último grupo visitado. Por isso as páginas dos grupos são baixadas com `urllib`, sem cookies, e lidas com `page.set_content`.
- Se o layout do site mudar, ajuste a função `EXTRAIR` em `extrair_grupos_dgp.py`.

## Testes

```bash
python -m pytest tests
```

## Documentação

- [`docs/2026-11-23_relatorio_grupos-dgp.md`](docs/2026-11-23_relatorio_grupos-dgp.md): relatório da primeira extração (números agregados).
- [`docs/2026-11-24_como-funciona.html`](docs/2026-11-24_como-funciona.html): explicação visual do funcionamento.
