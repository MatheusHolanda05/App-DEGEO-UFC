import hmac
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..email_service import enviar_email
from ..models import CodigoRecuperacao, Usuario, agora
from ..schemas import (CadastroIn, EmailIn, LoginIn, RedefinirSenhaIn, TokenOut,
                       UsuarioOut, VerificarCodigoIn)
from ..security import (criar_token, hash_senha, precisa_rehash, usuario_atual,
                        verificar_senha)

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_TENTATIVAS = 5


@router.post("/cadastro", response_model=TokenOut, status_code=201)
def cadastro(dados: CadastroIn, db: Session = Depends(get_db)):
    if dados.tipo == "professor":
        esperado = settings.professor_invite_code
        if not esperado or not hmac.compare_digest(dados.codigo_convite or "", esperado):
            raise HTTPException(403, "Código de convite de professor inválido")
    email = dados.email.lower()
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(409, "Email já cadastrado")
    u = Usuario(nome=dados.nome.strip(), email=email, senha_hash=hash_senha(dados.senha),
                tipo=dados.tipo, genero=dados.genero, disciplina=dados.disciplina)
    db.add(u)
    db.commit()
    return TokenOut(token=criar_token(u), usuario=UsuarioOut.model_validate(u))


@router.post("/login", response_model=TokenOut)
def login(dados: LoginIn, db: Session = Depends(get_db)):
    u = db.query(Usuario).filter(Usuario.email == dados.email.lower(), Usuario.ativo == True).first()  # noqa: E712
    if not u or not verificar_senha(dados.senha, u.senha_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email ou senha incorretos")
    if precisa_rehash(u.senha_hash):  # migra SHA-256 legado para bcrypt
        u.senha_hash = hash_senha(dados.senha)
        db.commit()
    return TokenOut(token=criar_token(u), usuario=UsuarioOut.model_validate(u))


@router.get("/me", response_model=UsuarioOut)
def me(u: Usuario = Depends(usuario_atual)):
    return u


@router.delete("/me", status_code=204)
def excluir_conta(u: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    from .. import storage
    for aula in u.aulas:
        for a in aula.arquivos:
            storage.apagar(a.chave)
    db.delete(u)
    db.commit()


@router.post("/recuperar-senha")
def recuperar_senha(dados: EmailIn, db: Session = Depends(get_db)):
    """Sempre responde igual, exista o e-mail ou nao (evita enumerar usuarios)."""
    email = dados.email.lower()
    u = db.query(Usuario).filter(Usuario.email == email, Usuario.ativo == True).first()  # noqa: E712
    if u:
        recentes = db.query(CodigoRecuperacao).filter(
            CodigoRecuperacao.email == email,
            CodigoRecuperacao.criado_em > agora() - timedelta(minutes=1)).count()
        if recentes == 0:  # no maximo 1 envio por minuto
            codigo = f"{secrets.randbelow(1_000_000):06d}"
            db.query(CodigoRecuperacao).filter(
                CodigoRecuperacao.email == email, CodigoRecuperacao.utilizado == False  # noqa: E712
            ).update({"utilizado": True})
            db.add(CodigoRecuperacao(email=email, codigo_hash=hash_senha(codigo),
                                     expira_em=agora() + timedelta(minutes=10)))
            db.commit()
            enviar_email(
                email, "Código de Recuperação - DEGEO App",
                f"Olá,\n\nSeu código de recuperação de senha é: {codigo}\n"
                "Ele expira em 10 minutos.\n\nSe você não solicitou, ignore este e-mail.\n\nEquipe DEGEO")
    return {"mensagem": "Se o e-mail estiver cadastrado, enviamos um código de 6 dígitos."}


def _codigo_valido(db: Session, email: str, codigo: str, consumir: bool) -> bool:
    rec = db.query(CodigoRecuperacao).filter(
        CodigoRecuperacao.email == email, CodigoRecuperacao.utilizado == False  # noqa: E712
    ).order_by(CodigoRecuperacao.id.desc()).first()
    if not rec or rec.expira_em < agora() or rec.tentativas >= MAX_TENTATIVAS:
        return False
    if not verificar_senha(codigo, rec.codigo_hash):
        rec.tentativas += 1
        db.commit()
        return False
    if consumir:
        rec.utilizado = True
        db.commit()
    return True


@router.post("/verificar-codigo")
def verificar_codigo(dados: VerificarCodigoIn, db: Session = Depends(get_db)):
    if not _codigo_valido(db, dados.email.lower(), dados.codigo, consumir=False):
        raise HTTPException(400, "Código inválido ou expirado")
    return {"mensagem": "Código válido"}


@router.post("/redefinir-senha")
def redefinir_senha(dados: RedefinirSenhaIn, db: Session = Depends(get_db)):
    email = dados.email.lower()
    if not _codigo_valido(db, email, dados.codigo, consumir=True):
        raise HTTPException(400, "Código inválido ou expirado")
    u = db.query(Usuario).filter(Usuario.email == email).first()
    if not u:
        raise HTTPException(400, "Código inválido ou expirado")
    u.senha_hash = hash_senha(dados.nova_senha)  # aulas do professor ficam intactas
    db.commit()
    return {"mensagem": "Senha alterada com sucesso!"}
