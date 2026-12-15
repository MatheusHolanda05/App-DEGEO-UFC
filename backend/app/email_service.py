import logging
import smtplib
from email.mime.text import MIMEText

import requests

from .config import settings

log = logging.getLogger("degeo")


def enviar_email(destino: str, assunto: str, texto: str) -> bool:
    try:
        if settings.brevo_api_key:
            r = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
                json={"sender": {"name": settings.email_from_name, "email": settings.email_from},
                      "to": [{"email": destino}], "subject": assunto, "textContent": texto},
                timeout=15)
            r.raise_for_status()
            return True
        if settings.smtp_host:
            msg = MIMEText(texto, "plain", "utf-8")
            msg["From"] = settings.email_from or settings.smtp_user
            msg["To"] = destino
            msg["Subject"] = assunto
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
                s.starttls()
                s.login(settings.smtp_user, settings.smtp_password)
                s.send_message(msg)
            return True
        log.warning("Nenhum provedor de e-mail configurado; e-mail para %s NAO enviado", destino)
    except Exception:
        log.exception("Falha ao enviar e-mail")
    return False
