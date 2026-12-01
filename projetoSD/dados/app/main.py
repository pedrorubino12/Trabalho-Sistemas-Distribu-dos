import os
from datetime import datetime
from zoneinfo import ZoneInfo

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from sensor import buscar_leituras

app = FastAPI()
FUSO = ZoneInfo("America/Sao_Paulo")
esquema = HTTPBearer(auto_error=False)


def usuario_atual(credencial: HTTPAuthorizationCredentials | None = Depends(esquema)):
    if credencial is None:
        raise HTTPException(401, "Token ausente")
    try:
        return jwt.decode(
            credencial.credentials,
            os.environ["JWT_SECRET"],
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido ou expirado")


@app.get("/")
def status():
    return {"status": "ok"}


@app.get("/leituras")
def leituras(inicio: datetime, fim: datetime, usuario: dict = Depends(usuario_atual)):
    if inicio.tzinfo is None:
        inicio = inicio.replace(tzinfo=FUSO)
    if fim.tzinfo is None:
        fim = fim.replace(tzinfo=FUSO)
    if inicio >= fim:
        raise HTTPException(422, "O início deve ser anterior ao fim")
    return buscar_leituras(inicio, fim)
