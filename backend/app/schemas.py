from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class CadastroIn(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    email: EmailStr
    senha: str = Field(min_length=6, max_length=64)
    tipo: str = Field(default="professor", pattern="^professor$")
    genero: Optional[str] = None
    disciplina: Optional[str] = None
    codigo_convite: Optional[str] = None  # obrigatorio para professor


class LoginIn(BaseModel):
    email: EmailStr
    senha: str = Field(max_length=64)


class UsuarioOut(BaseModel):
    id: int
    nome: str
    email: str
    tipo: str
    genero: Optional[str] = None
    disciplina: Optional[str] = None
    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    token: str
    usuario: UsuarioOut


class EmailIn(BaseModel):
    email: EmailStr


class VerificarCodigoIn(BaseModel):
    email: EmailStr
    codigo: str = Field(min_length=6, max_length=6)


class RedefinirSenhaIn(VerificarCodigoIn):
    nova_senha: str = Field(min_length=6, max_length=64)


class ProfessorOut(BaseModel):
    id: int
    nome: str
    disciplina: Optional[str] = None
    model_config = {"from_attributes": True}


class LinkIO(BaseModel):
    titulo: str = Field(max_length=255)
    url: str = Field(max_length=500)


class ArquivoOut(BaseModel):
    id: int
    nome: str
    tamanho: int = 0
    content_type: str = ""
    model_config = {"from_attributes": True}


class ComentarioIn(BaseModel):
    comentario: str = Field(min_length=1, max_length=2000)


class ComentarioOut(BaseModel):
    nome_aluno: str
    comentario: str
    data: datetime
    model_config = {"from_attributes": True}


class AulaIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=255)
    disciplina: str = Field(default="", max_length=100)
    observacoes: str = ""
    links: list[LinkIO] = []


class AulaOut(BaseModel):
    id: int
    titulo: str
    disciplina: Optional[str] = ""
    observacoes: Optional[str] = ""
    professor: str
    professor_id: int
    data_criacao: datetime
    arquivos: list[ArquivoOut] = []
    links: list[LinkIO] = []
    comentarios: list[ComentarioOut] = []


class NotificacaoOut(BaseModel):
    id: int
    recurso: str
    titulo: str
    mensagem: str = ""
    url: str = ""
    data: datetime
    model_config = {"from_attributes": True}


class DispositivoIn(BaseModel):
    token: str = Field(min_length=10, max_length=512)
    plataforma: str = "android"
