from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DispositivoPush, Notificacao
from ..schemas import DispositivoIn, NotificacaoOut

router = APIRouter(tags=["notificacoes"])


@router.get("/notificacoes", response_model=list[NotificacaoOut])
def listar(desde: Optional[datetime] = None, recurso: Optional[str] = None, limite: int = 50,
           db: Session = Depends(get_db)):
    """Publico (sao noticias publicas da UFC). O app guarda localmente o que ja foi lido
    e usa `desde` para contar apenas as novas."""
    q = db.query(Notificacao)
    if desde:
        q = q.filter(Notificacao.data > desde.replace(tzinfo=None))
    if recurso:
        q = q.filter(Notificacao.recurso == recurso)
    return q.order_by(Notificacao.data.desc()).limit(min(limite, 200)).all()


@router.post("/dispositivos", status_code=204)
def registrar_dispositivo(dados: DispositivoIn, db: Session = Depends(get_db)):
    d = db.query(DispositivoPush).filter(DispositivoPush.token == dados.token).first()
    if d:
        d.ativo = True
    else:
        db.add(DispositivoPush(token=dados.token, plataforma=dados.plataforma))
    db.commit()


@router.delete("/dispositivos", status_code=204)
def remover_dispositivo(token: str, db: Session = Depends(get_db)):
    db.query(DispositivoPush).filter(DispositivoPush.token == token).update({"ativo": False})
    db.commit()
