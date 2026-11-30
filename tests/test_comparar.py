import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from comparar import comparar  # noqa: E402


def grupo(id_, secoes):
    return {"id": id_, "titulo": f"Grupo {id_}", "url": f"u/{id_}",
            "secoes": [{"secao": n, "campos": c, "tabelas": [], "texto": ""} for n, c in secoes.items()]}


def test_sem_mudancas():
    g = [grupo("1", {"Identificação": {"Situação": "Certificado"}})]
    r = comparar(g, g)
    assert r["resumo"] == {"novos": 0, "removidos": 0, "alterados": 0, "total_atual": 1}


def test_novo_removido_e_alterado():
    antes = [grupo("1", {"Identificação": {"Situação": "Em preenchimento"}}),
             grupo("2", {"Identificação": {}})]
    depois = [grupo("1", {"Identificação": {"Situação": "Certificado"}}),
              grupo("3", {"Identificação": {}})]
    r = comparar(antes, depois)
    assert [g["id"] for g in r["novos"]] == ["3"]
    assert [g["id"] for g in r["removidos"]] == ["2"]
    assert r["alterados"] == [{"id": "1", "nome": "Grupo 1", "url": "u/1", "secoes": ["Identificação"]}]


def test_secao_nova_conta_como_alteracao():
    antes = [grupo("1", {"Identificação": {}})]
    depois = [grupo("1", {"Identificação": {}, "Linhas de pesquisa": {}})]
    assert comparar(antes, depois)["alterados"][0]["secoes"] == ["Linhas de pesquisa"]
