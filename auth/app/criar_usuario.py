import os
from getpass import getpass

import bcrypt
import psycopg

login = input("Login: ").strip()
senha = getpass("Senha: ")
papel = input("Papel (cliente/administrador): ").strip().lower()

if not login or not senha or papel not in ("cliente", "administrador"):
    raise SystemExit("Dados inválidos.")

senha_hash = bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()

try:
    with psycopg.connect(os.environ["AUTH_DB_URL"]) as conexao:
        conexao.execute(
            "INSERT INTO usuarios (login, senha_hash, papel) VALUES (%s, %s, %s)",
            (login, senha_hash, papel),
        )
except psycopg.errors.UniqueViolation:
    raise SystemExit("Esse login já existe.")

print("Usuário criado.")