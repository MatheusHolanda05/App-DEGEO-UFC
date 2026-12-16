import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine
from . import models  # noqa: F401  (registra as tabelas)
from .routers import aulas, auth, notificacoes, professores

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("degeo")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if len(settings.secret_key) < 16:
        raise RuntimeError("Defina SECRET_KEY (>= 16 caracteres) nas variáveis de ambiente.")
    try:
        Base.metadata.create_all(engine)
        app.state.db_ok = True
    except Exception:
        app.state.db_ok = False
        log.exception("FALHA ao conectar/criar tabelas no banco (a API sobe mesmo assim; veja /saude/db)")
    os.makedirs(settings.upload_dir, exist_ok=True)
    scheduler = None
    if settings.enable_scraper:
        from apscheduler.schedulers.background import BackgroundScheduler
        from .scraper import verificar_todos
        scheduler = BackgroundScheduler()
        scheduler.add_job(verificar_todos, "interval", minutes=settings.scraper_interval_minutes,
                          max_instances=1, coalesce=True)
        scheduler.start()
        log.info("Verificador de sites iniciado (a cada %s min)", settings.scraper_interval_minutes)
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="DEGEO UFC API", version="1.0.0", lifespan=lifespan)
# O app movel nao usa CORS; liberado apenas para facilitar testes no navegador.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, professores.router, aulas.router, notificacoes.router):
    app.include_router(r)


@app.get("/saude", tags=["infra"])
def saude():
    return {"status": "ok"}


@app.get("/saude/db", tags=["infra"])
def saude_db():
    from sqlalchemy import text
    from .database import engine as eng
    try:
        with eng.connect() as c:
            c.execute(text("SELECT 1"))
        if not getattr(app.state, "db_ok", True):
            Base.metadata.create_all(eng)
            app.state.db_ok = True
        return {"banco": "ok"}
    except Exception as e:
        return {"banco": "erro", "detalhe": type(e).__name__}
