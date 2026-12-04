import sqlite3
from contextlib import closing, contextmanager


@contextmanager
def conectar(caminho):
    with closing(sqlite3.connect(caminho)) as conexao, conexao:
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        yield conexao


def preparar_banco(caminho):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with conectar(caminho) as conexao:
        conexao.executescript("""
            CREATE TABLE IF NOT EXISTS equipamentos (
                id INTEGER PRIMARY KEY,
                nome TEXT NOT NULL,
                patrimonio TEXT NOT NULL UNIQUE,
                categoria TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS emprestimos (
                id INTEGER PRIMARY KEY,
                equipamento_id INTEGER NOT NULL REFERENCES equipamentos(id),
                responsavel TEXT NOT NULL,
                retirada_em TEXT NOT NULL,
                prazo TEXT NOT NULL,
                devolvido_em TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS emprestimo_em_aberto
                ON emprestimos(equipamento_id) WHERE devolvido_em IS NULL;
        """)
