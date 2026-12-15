import json
import logging

from sqlalchemy.orm import Session

from .config import settings
from .models import DispositivoPush

log = logging.getLogger("degeo")
_app = None


def _init():
    global _app
    if _app is None and settings.firebase_credentials_json:
        import firebase_admin
        from firebase_admin import credentials
        cred = credentials.Certificate(json.loads(settings.firebase_credentials_json))
        _app = firebase_admin.initialize_app(cred)
    return _app


def enviar_para_todos(db: Session, titulo: str, mensagem: str, dados: dict | None = None) -> int:
    """Envia push a todos os dispositivos ativos. Retorna quantos foram enviados."""
    try:
        if not _init():
            return 0
        from firebase_admin import messaging
        dispositivos = db.query(DispositivoPush).filter(DispositivoPush.ativo == True).all()  # noqa: E712
        enviados = 0
        for i in range(0, len(dispositivos), 500):
            lote = dispositivos[i:i + 500]
            msg = messaging.MulticastMessage(
                notification=messaging.Notification(title=titulo, body=mensagem),
                data={k: str(v) for k, v in (dados or {}).items()},
                tokens=[d.token for d in lote])
            resp = messaging.send_each_for_multicast(msg)
            for d, r in zip(lote, resp.responses):
                if r.success:
                    enviados += 1
                elif r.exception and "registration-token-not-registered" in str(r.exception).lower():
                    d.ativo = False
        db.commit()
        return enviados
    except Exception:
        log.exception("Falha ao enviar push")
        return 0
