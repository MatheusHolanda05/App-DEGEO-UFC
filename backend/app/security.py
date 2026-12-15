import hashlib
from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import Usuario, agora

_bearer = HTTPBearer(auto_error=False)


def hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Aceita bcrypt e o SHA-256 legado (dados migrados do app antigo)."""
    if senha_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(senha.encode(), senha_hash.encode())
        except ValueError:
            return False
    return hashlib.sha256(senha.encode()).hexdigest() == senha_hash


def precisa_rehash(senha_hash: str) -> bool:
    return not senha_hash.startswith("$2")


def criar_token(usuario: Usuario) -> str:
    payload = {"sub": str(usuario.id), "exp": agora() + timedelta(days=settings.token_days)}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def usuario_atual(cred: HTTPAuthorizationCredentials = Depends(_bearer),
                  db: Session = Depends(get_db)) -> Usuario:
    erro = HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada")
    if not cred:
        raise erro
    try:
        dados = jwt.decode(cred.credentials, settings.secret_key, algorithms=["HS256"])
        uid = int(dados["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise erro
    usuario = db.get(Usuario, uid)
    if not usuario or not usuario.ativo:
        raise erro
    return usuario


def professor_atual(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    if usuario.tipo != "professor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Apenas professores podem fazer isso")
    return usuario
