# Relatório: grupos de pesquisa da UPE no Diretório do CNPq

Extração feita em 23/11/2026 a partir do Diretório dos Grupos de Pesquisa do CNPq (dgp.cnpq.br), com o filtro Nordeste > Pernambuco > Universidade de Pernambuco e todos os outros filtros em "Todos".

## Objetivo

Reunir, para cada grupo de pesquisa ligado à UPE, todas as informações da página pública do grupo (o "espelho"), e não só a lista resumida que o botão Exportar do site oferece.

## Como foi feito

- O CNPq não tem API pública do Diretório de Grupos. O botão Exportar só traz nome do grupo, líderes e área.
- Foi feito um script em Python com Playwright (navegador automático), em `extrair_grupos_dgp.py`:
  1. **Busca:** preenche a consulta parametrizada como uma pessoa faria e anota o endereço permanente de cada grupo.
  2. **Páginas dos grupos:** baixa a página de cada grupo, com uma pausa de 1,5 s entre os pedidos para não sobrecarregar o site, e extrai todas as seções.
  3. **Planilhas:** junta tudo em CSVs e em um JSON.
- O script retoma de onde parou se cair no meio. A execução completa leva cerca de 25 minutos.
- Cuidado encontrado: o site devolve o último grupo visitado na mesma sessão. Por isso as páginas são baixadas sem cookies, uma a uma.

## O que foi extraído

| Arquivo | Conteúdo | Linhas |
|---|---|---|
| `grupos.csv` | Um grupo por linha: identificação (situação, ano de formação, líderes, área, unidade), endereço e contato, texto de repercussões | 262 |
| `linhas_de_pesquisa.csv` | Linhas de pesquisa, com quantidade de estudantes e pesquisadores | 1.252 |
| `membros.csv` | Pesquisadores, estudantes, técnicos e colaboradores estrangeiros, atuais e egressos, com titulação e datas | 17.793 |
| `instituicoes_parceiras.csv` | Instituições parceiras relatadas | 299 |
| `incts_parceiras.csv` | INCTs parceiras | 4 |
| `indicadores_rh.csv` | Indicadores de RH por formação acadêmica | 1.207 |
| `redes_e_sites.csv` | Redes de pesquisa e sites | 42 |
| `grupos.json` | Tudo junto, seção por seção | 262 grupos |

Os arquivos ficam em `saida/`, fora do repositório (está no `.gitignore`), porque trazem nomes de pessoas (dados públicos do CNPq, mas pessoais).

## Primeiros números

- **262 grupos** ligados à UPE: 232 certificados, 28 em preenchimento e 2 aguardando certificação. Dos certificados, 8 estão marcados como não atualizados há mais de 12 meses.
- **Por grande área:** Ciências da Saúde 100, Ciências Humanas 53, Ciências Biológicas 29, Ciências Sociais Aplicadas 27, Engenharias 20, Ciências Exatas e da Terra 18, Linguística, Letras e Artes 13, Ciências Agrárias 1, outra 1.
- **Ano de formação:** 5 grupos antes de 2000, 60 nos anos 2000, 103 nos anos 2010 e 94 a partir de 2020.
- **Pessoas:** 2.614 vínculos de pesquisadores atuais (1.872 nomes distintos), 4.955 estudantes atuais, 275 técnicos e 65 colaboradores estrangeiros. Os egressos somam 1.842 pesquisadores e 8.042 estudantes.

## Pontos de atenção nos dados

- **Unidade sem padrão:** 58 grupos não informam a unidade. Os outros usam nomes livres, como "Campus Benfica", "Conselho de Ensino, Pesquisa e Extensão" ou "Fundação Universidade de Pernambuco". Para cruzar com as 20 unidades do sistema, será preciso uma tabela de equivalência.
- **Pesquisador não é só docente da UPE:** os 1.872 pesquisadores incluem pessoas de outras instituições. Para ligar aos docentes do sistema, o caminho seria o currículo Lattes, mas a página do grupo não expõe o ID Lattes em link direto (o botão abre o currículo por um formulário do site).
- **Nomes repetidos:** dois nomes de grupo aparecem duas vezes, com endereços diferentes. São grupos distintos no CNPq.
- O layout do site do CNPq pode mudar. Se isso acontecer, o script precisa de ajuste na parte que lê as páginas.

## Próximos passos possíveis

- Decidir se esses dados entram no Sistema de Gestão de Pesquisa (por exemplo, uma tela de grupos de pesquisa) ou no painel do Observatório.
- Montar a equivalência entre as unidades do CNPq e as 20 unidades do sistema.
- Perguntar à PROPEGI se, como dirigente institucional, a UPE tem acesso a relatórios oficiais do Diretório que dispensem o raspador.
- Rodar o script periodicamente (por exemplo, uma vez por semestre) para acompanhar a evolução.

## Como rodar de novo

```bash
cd scraper-dgp
rm saida/lista_grupos.json            # só se quiser refazer a busca
~/.venvs/playwright/bin/python -I extrair_grupos_dgp.py
```

Para testar rápido: `--limite 3`. Para ver o navegador trabalhando: `--ver`.
