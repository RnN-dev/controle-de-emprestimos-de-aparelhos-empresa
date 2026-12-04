# Controle de Empréstimos

Fiz esse projeto pra controlar equipamentos emprestados. Dá pra cadastrar um item, registrar quem retirou, ver o que está atrasado e marcar a devolução.

No PowerShell, com Python 3.11 ou mais recente:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn emprestimos.main:app --reload --port 8001
```

Abra [o painel](http://127.0.0.1:8001) ou [o Swagger](http://127.0.0.1:8001/docs). Os dados ficam em `data/equipamentos.sqlite3`.

Pra rodar os testes:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```
