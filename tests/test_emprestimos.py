from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from fastapi.testclient import TestClient

from emprestimos.main import criar_app


EQUIPAMENTO = {"nome": "Notebook", "patrimonio": "PC-01", "categoria": "Informática"}
RETIRADA = {"responsavel": "Ana", "prazo": "2026-12-05"}


@pytest.fixture
def sistema(tmp_path):
    banco = tmp_path / "teste.sqlite3"
    calendario = [date(2026, 12, 4)]
    app = criar_app(banco, hoje=lambda: calendario[0])
    with TestClient(app) as cliente:
        yield cliente, calendario


def cadastrar(cliente):
    resposta = cliente.post("/api/equipamentos", json=EQUIPAMENTO)
    assert resposta.status_code == 201
    return resposta.json()["id"]


def test_cadastro_e_validacao(sistema):
    cliente, _ = sistema
    equipamento = cadastrar(cliente)
    repetido = EQUIPAMENTO | {"patrimonio": " pc-01 "}
    assert cliente.post("/api/equipamentos", json=repetido).status_code == 409
    assert cliente.post("/api/equipamentos", json=EQUIPAMENTO | {"nome": " "}).status_code == 422
    assert cliente.get("/api/equipamentos").json() == [
        EQUIPAMENTO | {"id": equipamento, "emprestimo_aberto": None},
    ]


def test_emprestimo_atraso_devolucao_e_nova_retirada(sistema):
    cliente, calendario = sistema
    equipamento = cadastrar(cliente)
    url = f"/api/equipamentos/{equipamento}/emprestimos"
    resposta = cliente.post(url, json=RETIRADA)
    assert resposta.status_code == 201
    emprestimo = resposta.json()["id"]
    assert resposta.json()["status"] == "em_aberto"
    assert cliente.post(url, json=RETIRADA).status_code == 409

    calendario[0] = date(2026, 12, 5)
    assert cliente.get("/api/emprestimos").json()[0]["status"] == "em_aberto"
    calendario[0] = date(2026, 12, 6)
    assert cliente.get("/api/emprestimos").json()[0]["status"] == "atrasado"

    devolucao = f"/api/emprestimos/{emprestimo}/devolucao"
    assert cliente.patch(devolucao).json()["status"] == "devolvido"
    assert cliente.patch(devolucao).status_code == 409
    assert cliente.get("/api/equipamentos").json()[0]["emprestimo_aberto"] is None
    assert cliente.post(url, json=RETIRADA | {"prazo": "2026-12-06"}).status_code == 201
    assert [item["status"] for item in cliente.get("/api/emprestimos").json()] == [
        "em_aberto", "devolvido",
    ]


def test_rejeita_prazo_passado_e_equipamento_inexistente(sistema):
    cliente, _ = sistema
    equipamento = cadastrar(cliente)
    resposta = cliente.post(
        f"/api/equipamentos/{equipamento}/emprestimos", json=RETIRADA | {"prazo": "2026-12-03"}
    )
    assert resposta.status_code == 422
    assert cliente.post("/api/equipamentos/999/emprestimos", json=RETIRADA).status_code == 404
    assert cliente.patch("/api/emprestimos/999/devolucao").status_code == 404
    assert cliente.get("/api/emprestimos").json() == []


def test_duas_retiradas_simultaneas(sistema):
    cliente, _ = sistema
    equipamento = cadastrar(cliente)
    with ThreadPoolExecutor(max_workers=2) as executor:
        respostas = executor.map(
            lambda nome: cliente.post(
                f"/api/equipamentos/{equipamento}/emprestimos", json=RETIRADA | {"responsavel": nome}
            ).status_code,
            ("Ana", "Bruno"),
        )
        assert sorted(respostas) == [201, 409]
    assert len(cliente.get("/api/emprestimos").json()) == 1


def test_interface_e_persistencia(tmp_path):
    banco = tmp_path / "teste.sqlite3"
    with TestClient(criar_app(banco)) as primeiro:
        assert 'Controle de Empréstimos' in primeiro.get("/").text
        assert primeiro.get("/app.js").status_code == 200
        equipamento = cadastrar(primeiro)
    with TestClient(criar_app(banco)) as segundo:
        assert segundo.get("/api/equipamentos").json()[0]["id"] == equipamento
