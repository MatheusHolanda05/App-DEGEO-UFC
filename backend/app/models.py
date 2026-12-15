from datetime import datetime, timezone

from sqlalchemy import (Boolean, Column, DateTime, ForeignKey, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import relationship

from .database import Base


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)  # UTC "naive", consistente em SQLite e Postgres


class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True)
    nome = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    senha_hash = Column(String(100), nullable=False)
    tipo = Column(String(20), nullable=False)  # 'aluno' | 'professor'
    genero = Column(String(20))
    disciplina = Column(String(100))
    ativo = Column(Boolean, default=True)
    data_criacao = Column(DateTime, default=agora)
    aulas = relationship("Aula", back_populates="professor", cascade="all, delete-orphan")


class Aula(Base):
    __tablename__ = "aulas"
    id = Column(Integer, primary_key=True)
    titulo = Column(String(255), nullable=False)
    disciplina = Column(String(100))
    observacoes = Column(Text, default="")
    professor_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    data_criacao = Column(DateTime, default=agora)
    professor = relationship("Usuario", back_populates="aulas")
    arquivos = relationship("ArquivoAula", back_populates="aula", cascade="all, delete-orphan")
    links = relationship("LinkAula", back_populates="aula", cascade="all, delete-orphan")
    comentarios = relationship("ComentarioAula", back_populates="aula", cascade="all, delete-orphan",
                               order_by="ComentarioAula.data")


class ArquivoAula(Base):
    __tablename__ = "arquivos_aula"
    id = Column(Integer, primary_key=True)
    aula_id = Column(Integer, ForeignKey("aulas.id"), nullable=False, index=True)
    nome = Column(String(255), nullable=False)       # nome exibido
    chave = Column(String(500), nullable=False)      # caminho no armazenamento
    tamanho = Column(Integer, default=0)
    content_type = Column(String(120), default="application/octet-stream")
    aula = relationship("Aula", back_populates="arquivos")


class LinkAula(Base):
    __tablename__ = "links_aula"
    id = Column(Integer, primary_key=True)
    aula_id = Column(Integer, ForeignKey("aulas.id"), nullable=False, index=True)
    titulo = Column(String(255), nullable=False)
    url = Column(String(500), nullable=False)
    aula = relationship("Aula", back_populates="links")


class ComentarioAula(Base):
    __tablename__ = "comentarios_aula"
    id = Column(Integer, primary_key=True)
    aula_id = Column(Integer, ForeignKey("aulas.id"), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))
    nome_aluno = Column(String(100), nullable=False)
    comentario = Column(Text, nullable=False)
    data = Column(DateTime, default=agora)
    aula = relationship("Aula", back_populates="comentarios")


class Notificacao(Base):
    """Notificacao global (novidade detectada nos sites da UFC). O estado 'lida' fica no app."""
    __tablename__ = "notificacoes"
    __table_args__ = (UniqueConstraint("recurso", "item_id", name="uq_notificacao_item"),)
    id = Column(Integer, primary_key=True)
    recurso = Column(String(50), nullable=False, index=True)
    item_id = Column(String(500), nullable=False)  # link/ID do item, evita notificar duas vezes
    titulo = Column(String(255), nullable=False)
    mensagem = Column(Text, default="")
    url = Column(String(500), default="")
    data = Column(DateTime, default=agora, index=True)


class EstadoSite(Base):
    __tablename__ = "estado_sites"
    chave = Column(String(50), primary_key=True)
    ultima_verificacao = Column(DateTime)
    iniciado = Column(Boolean, default=False)  # 1a varredura so "aprende", nao notifica
    hash_conteudo = Column(String(64))


class DispositivoPush(Base):
    __tablename__ = "dispositivos_push"
    id = Column(Integer, primary_key=True)
    token = Column(String(512), unique=True, nullable=False)
    plataforma = Column(String(20), default="android")
    ativo = Column(Boolean, default=True)
    data_registro = Column(DateTime, default=agora)


class CodigoRecuperacao(Base):
    __tablename__ = "codigos_recuperacao"
    id = Column(Integer, primary_key=True)
    email = Column(String(120), nullable=False, index=True)
    codigo_hash = Column(String(100), nullable=False)
    expira_em = Column(DateTime, nullable=False)
    tentativas = Column(Integer, default=0)
    utilizado = Column(Boolean, default=False)
    criado_em = Column(DateTime, default=agora)
