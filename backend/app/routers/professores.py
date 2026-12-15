from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Usuario
from ..schemas import ProfessorOut
from ..security import usuario_atual

router = APIRouter(prefix="/professores", tags=["professores"])


@router.get("", response_model=list[ProfessorOut])
def listar(_: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    return db.query(Usuario).filter(Usuario.tipo == "professor", Usuario.ativo == True  # noqa: E712
                                    ).order_by(Usuario.nome).all()
