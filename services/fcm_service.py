# services/fcm_service.py
"""Push (Firebase Cloud Messaging) - lado do APLICATIVO.

O ENVIO das notificações é feito pelo servidor (backend/app/push.py). Aqui o app só precisa obter o
token do aparelho e registrá-lo no servidor. A obtenção do token real é implementada na Fase 2.
"""
import logging

from services.api_client import api

logger = logging.getLogger('degeo_app')


def obter_token_fcm():
    """Token do aparelho no Firebase. Fase 2: lê o token do serviço nativo do Android."""
    return None


def registrar_token_se_disponivel():
    token = obter_token_fcm()
    if not token:
        logger.info("Push: token do aparelho ainda não disponível (Fase 2).")
        return False
    ok, res = api.registrar_dispositivo(token)
    if not ok:
        logger.warning(f"Push: não foi possível registrar o aparelho: {res}")
    return ok
