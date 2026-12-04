import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi import Path as Parametro
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from .banco import conectar, preparar_banco


PASTA = Path(__file__).resolve().parent
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Identificador = Annotated[int, Parametro(ge=1, le=2**63 - 1)]

CONSULTA_EMPRESTIMOS = """
    SELECT e.*, q.nome AS equipamento, q.patrimonio,
           CASE WHEN e.devolvido_em IS NOT NULL THEN 'devolvido'
                WHEN e.prazo < ? THEN 'atrasado'
                ELSE 'em_aberto' END AS status
    FROM emprestimos AS e
    JOIN equipamentos AS q ON q.id = e.equipamento_id
"""


class CadastroEquipamento(BaseModel):
    nome: Texto
    patrimonio: Texto
    categoria: Texto


class Retirada(BaseModel):
    responsavel: Texto
    prazo: date


def agora():
    return datetime.now(timezone.utc).isoformat()


def encontrar_emprestimo(conexao, emprestimo_id, hoje):
    linha = conexao.execute(
        CONSULTA_EMPRESTIMOS + " WHERE e.id = ?", (hoje, emprestimo_id)
    ).fetchone()
    if linha is None:
        raise HTTPException(404, "Empréstimo não encontrado.")
    return dict(linha)


def criar_app(caminho_banco=None, hoje=date.today):
    caminho = caminho_banco or PASTA.parent / "data" / "equipamentos.sqlite3"

    @asynccontextmanager
    async def lifespan(_app):
        preparar_banco(caminho)
        yield

    app = FastAPI(title="Controle de Empréstimos", lifespan=lifespan)

    @app.get("/api/equipamentos")
    def listar_equipamentos():
        with conectar(caminho) as conexao:
            linhas = conexao.execute("""
                SELECT q.*, e.id AS emprestimo_aberto
                FROM equipamentos AS q
                LEFT JOIN emprestimos AS e
                    ON e.equipamento_id = q.id AND e.devolvido_em IS NULL
                ORDER BY q.nome COLLATE NOCASE, q.id
            """)
            return [dict(linha) for linha in linhas]

    @app.post("/api/equipamentos", status_code=201)
    def cadastrar_equipamento(dados: CadastroEquipamento):
        with conectar(caminho) as conexao:
            try:
                linha = conexao.execute("""
                    INSERT INTO equipamentos (nome, patrimonio, categoria)
                    VALUES (?, ?, ?) RETURNING *
                """, (dados.nome, dados.patrimonio.upper(), dados.categoria)).fetchone()
            except sqlite3.IntegrityError as erro:
                if erro.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                    raise HTTPException(409, "Já existe um equipamento com esse patrimônio.") from erro
                raise
            return dict(linha)

    @app.get("/api/emprestimos")
    def listar_emprestimos():
        with conectar(caminho) as conexao:
            linhas = conexao.execute(CONSULTA_EMPRESTIMOS + " ORDER BY e.id DESC", (hoje().isoformat(),))
            return [dict(linha) for linha in linhas]

    @app.post("/api/equipamentos/{equipamento_id}/emprestimos", status_code=201)
    def emprestar(equipamento_id: Identificador, dados: Retirada):
        data_atual = hoje()
        if dados.prazo < data_atual:
            raise HTTPException(422, "O prazo de devolução precisa ser hoje ou uma data futura.")

        with conectar(caminho) as conexao:
            try:
                cursor = conexao.execute("""
                    INSERT INTO emprestimos (equipamento_id, responsavel, retirada_em, prazo)
                    VALUES (?, ?, ?, ?)
                """, (equipamento_id, dados.responsavel, agora(), dados.prazo.isoformat()))
            except sqlite3.IntegrityError as erro:
                if erro.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
                    raise HTTPException(404, "Equipamento não encontrado.") from erro
                if erro.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                    raise HTTPException(409, "Esse equipamento já está emprestado.") from erro
                raise
            return encontrar_emprestimo(conexao, cursor.lastrowid, data_atual.isoformat())

    @app.patch("/api/emprestimos/{emprestimo_id}/devolucao")
    def devolver(emprestimo_id: Identificador):
        with conectar(caminho) as conexao:
            cursor = conexao.execute("""
                UPDATE emprestimos SET devolvido_em = ?
                WHERE id = ? AND devolvido_em IS NULL
            """, (agora(), emprestimo_id))
            registro = encontrar_emprestimo(conexao, emprestimo_id, hoje().isoformat())
            if not cursor.rowcount:
                raise HTTPException(409, "A devolução desse empréstimo já foi registrada.")
            return registro

    app.mount("/", StaticFiles(directory=PASTA / "web", html=True), name="web")
    return app


app = criar_app()
