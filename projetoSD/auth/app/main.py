import os
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

app = FastAPI()
esquema = HTTPBearer(auto_error=False)


class Credenciais(BaseModel):
    login: str
    senha: str


class Cadastro(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    senha: str = Field(min_length=8, max_length=72)


class CadastroAdmin(Cadastro):
    papel: Literal["cliente", "administrador"]


def criar_usuario(login: str, senha: str, papel: str):
    senha_bytes = senha.encode()
    if len(senha_bytes) > 72:  # limite do bcrypt, em bytes
        raise HTTPException(422, "Senha muito longa")
    senha_hash = bcrypt.hashpw(senha_bytes, bcrypt.gensalt()).decode()
    try:
        with psycopg.connect(os.environ["AUTH_DB_URL"]) as conexao:
            conexao.execute(
                "INSERT INTO usuarios (login, senha_hash, papel) VALUES (%s, %s, %s)",
                (login.strip(), senha_hash, papel),
            )
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Esse login já existe")
    return {"login": login.strip(), "papel": papel}


def exigir_admin(credencial: HTTPAuthorizationCredentials | None = Depends(esquema)):
    if credencial is None:
        raise HTTPException(401, "Token ausente")
    try:
        usuario = jwt.decode(
            credencial.credentials,
            os.environ["JWT_SECRET"],
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido ou expirado")
    if usuario.get("papel") != "administrador":
        raise HTTPException(403, "Apenas administradores")
    return usuario


@app.get("/")
def status():
    return {"status": "ok"}


@app.post("/registrar", status_code=201)
def registrar(dados: Cadastro):
    # Cadastro aberto: o papel é sempre cliente, definido pelo servidor
    return criar_usuario(dados.login, dados.senha, "cliente")


@app.post("/usuarios", status_code=201)
def cadastrar_usuario(dados: CadastroAdmin, admin: dict = Depends(exigir_admin)):
    return criar_usuario(dados.login, dados.senha, dados.papel)


@app.post("/login")
def login(dados: Credenciais):
    with psycopg.connect(os.environ["AUTH_DB_URL"]) as conexao:
        usuario = conexao.execute(
            "SELECT senha_hash, papel FROM usuarios WHERE login = %s",
            (dados.login,),
        ).fetchone()

    senha = dados.senha.encode()
    if not usuario or len(senha) > 72 or not bcrypt.checkpw(senha, usuario[0].encode()):
        raise HTTPException(401, "Login ou senha incorretos")

    token = jwt.encode(
        {
            "sub": dados.login,
            "papel": usuario[1],
            "exp": datetime.now(timezone.utc) + timedelta(hours=2),
        },
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )
    return {"token": token, "papel": usuario[1]}
