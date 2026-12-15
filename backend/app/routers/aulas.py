import json
from typing import Optional

from fastapi import (APIRouter, Depends, File, Form, HTTPException, UploadFile)
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import storage
from ..config import settings
from ..database import get_db
from ..models import Aula, ArquivoAula, ComentarioAula, LinkAula, Usuario
from ..schemas import AulaOut, ComentarioIn, LinkIO
from ..security import professor_atual, usuario_atual

router = APIRouter(tags=["aulas"])

EXTENSOES = {".pdf", ".ppt", ".pptx", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".png", ".jpg", ".jpeg",
             ".gif", ".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".zip", ".csv", ".odt", ".odp"}


def _out(a: Aula) -> AulaOut:
    return AulaOut(
        id=a.id, titulo=a.titulo, disciplina=a.disciplina, observacoes=a.observacoes,
        professor=a.professor.nome, professor_id=a.professor_id, data_criacao=a.data_criacao,
        arquivos=a.arquivos, links=[LinkIO(titulo=l.titulo, url=l.url) for l in a.links],
        comentarios=a.comentarios)


def _aula_do_professor(db: Session, aula_id: int, prof: Usuario) -> Aula:
    a = db.get(Aula, aula_id)
    if not a:
        raise HTTPException(404, "Aula não encontrada")
    if a.professor_id != prof.id:
        raise HTTPException(403, "Esta aula pertence a outro professor")
    return a


def _links(texto: str) -> list[LinkIO]:
    try:
        return [LinkIO(**l) for l in json.loads(texto or "[]")]
    except Exception:
        raise HTTPException(422, "Formato de links inválido")


def _anexar(db: Session, aula: Aula, arquivos: list[UploadFile]):
    import os
    for up in arquivos:
        if not up.filename:
            continue
        if os.path.splitext(up.filename)[1].lower() not in EXTENSOES:
            raise HTTPException(415, f"Tipo de arquivo não permitido: {up.filename}")
        up.file.seek(0, 2)
        tamanho = up.file.tell()
        up.file.seek(0)
        if tamanho > settings.max_upload_bytes:
            raise HTTPException(413, f"{up.filename} excede {settings.max_upload_bytes // 1024 // 1024} MB")
        ctype = up.content_type or "application/octet-stream"
        chave = storage.salvar(aula.id, up.filename, up.file, ctype)
        db.add(ArquivoAula(aula_id=aula.id, nome=storage.nome_seguro(up.filename), chave=chave,
                           tamanho=tamanho, content_type=ctype))


@router.get("/aulas", response_model=list[AulaOut])
def listar(professor_id: Optional[int] = None, _: Usuario = Depends(usuario_atual),
           db: Session = Depends(get_db)):
    q = db.query(Aula)
    if professor_id:
        q = q.filter(Aula.professor_id == professor_id)
    return [_out(a) for a in q.order_by(Aula.data_criacao.desc()).all()]


@router.get("/aulas/{aula_id}", response_model=AulaOut)
def obter(aula_id: int, _: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    a = db.get(Aula, aula_id)
    if not a:
        raise HTTPException(404, "Aula não encontrada")
    return _out(a)


@router.post("/aulas", response_model=AulaOut, status_code=201)
def criar(titulo: str = Form(..., min_length=1, max_length=255), disciplina: str = Form(""),
          observacoes: str = Form(""), links: str = Form("[]"),
          arquivos: list[UploadFile] = File(default=[]),
          prof: Usuario = Depends(professor_atual), db: Session = Depends(get_db)):
    aula = Aula(titulo=titulo.strip(), disciplina=disciplina.strip(), observacoes=observacoes.strip(),
                professor_id=prof.id)
    aula.links = [LinkAula(titulo=l.titulo.strip(), url=l.url.strip()) for l in _links(links)]
    db.add(aula)
    db.flush()
    try:
        _anexar(db, aula, arquivos)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _out(aula)


@router.put("/aulas/{aula_id}", response_model=AulaOut)
def atualizar(aula_id: int, titulo: str = Form(..., min_length=1, max_length=255),
              disciplina: str = Form(""), observacoes: str = Form(""), links: str = Form("[]"),
              remover_arquivos: str = Form("[]"), arquivos: list[UploadFile] = File(default=[]),
              prof: Usuario = Depends(professor_atual), db: Session = Depends(get_db)):
    aula = _aula_do_professor(db, aula_id, prof)
    aula.titulo, aula.disciplina, aula.observacoes = titulo.strip(), disciplina.strip(), observacoes.strip()
    aula.links = [LinkAula(titulo=l.titulo.strip(), url=l.url.strip()) for l in _links(links)]
    try:
        ids = set(json.loads(remover_arquivos or "[]"))
    except Exception:
        raise HTTPException(422, "Formato de remover_arquivos inválido")
    for a in list(aula.arquivos):
        if a.id in ids:
            storage.apagar(a.chave)
            aula.arquivos.remove(a)
    try:
        _anexar(db, aula, arquivos)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return _out(aula)


@router.delete("/aulas/{aula_id}", status_code=204)
def excluir(aula_id: int, prof: Usuario = Depends(professor_atual), db: Session = Depends(get_db)):
    aula = _aula_do_professor(db, aula_id, prof)
    for a in aula.arquivos:
        storage.apagar(a.chave)
    db.delete(aula)
    db.commit()


@router.post("/aulas/{aula_id}/comentarios", status_code=201)
def comentar(aula_id: int, dados: ComentarioIn, u: Usuario = Depends(usuario_atual),
             db: Session = Depends(get_db)):
    if not db.get(Aula, aula_id):
        raise HTTPException(404, "Aula não encontrada")
    db.add(ComentarioAula(aula_id=aula_id, usuario_id=u.id, nome_aluno=u.nome,
                          comentario=dados.comentario.strip()))
    db.commit()
    return {"mensagem": "Comentário adicionado com sucesso"}


@router.get("/arquivos/{arquivo_id}")
def baixar(arquivo_id: int, _: Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    a = db.get(ArquivoAula, arquivo_id)
    if not a:
        raise HTTPException(404, "Arquivo não encontrado")
    if storage.usa_s3():
        return RedirectResponse(storage.url_s3(a.chave, a.nome))
    try:
        caminho = storage.caminho_local(a.chave)
    except ValueError:
        raise HTTPException(404, "Arquivo não encontrado")
    return FileResponse(caminho, media_type=a.content_type, filename=a.nome)
