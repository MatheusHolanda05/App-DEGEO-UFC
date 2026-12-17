# services/fcm_service.py
"""Push (Firebase Cloud Messaging) - lado do APLICATIVO.

O ENVIO das notificações é feito pelo servidor (backend/app/push.py), que manda mensagens com título e
texto. Com o app fechado/em segundo plano, o próprio Android exibe essa notificação (não precisa de
código Java). Aqui o app só precisa:
  1. pedir a permissão de notificações (Android 13+);
  2. iniciar o Firebase e obter o token do aparelho;
  3. registrar o token no servidor (POST /dispositivos).

Tudo isso só roda no Android. No computador as funções não fazem nada.

Configuração: o arquivo google-services.json (baixado no console do Firebase, NÃO vai para o GitHub)
deve ficar na pasta raiz do projeto ao gerar o APK. Dele saem os dados de conexão com o Firebase.
"""
import json
import logging
import os
import threading
import time

from kivy.utils import platform

from services.api_client import api

logger = logging.getLogger('degeo_app')

PACOTE_ANDROID = "br.com.matheusholanda.degeo"
PERMISSAO_NOTIFICACOES = "android.permission.POST_NOTIFICATIONS"
_ARQUIVO_CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "google-services.json")

_em_andamento = False
_trava = threading.Lock()


def _ler_config_firebase():
    """Lê do google-services.json os dados necessários para iniciar o Firebase."""
    with open(_ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
        dados = json.load(f)
    info = dados["project_info"]
    clientes = dados["client"]
    cliente = next((c for c in clientes
                    if c["client_info"]["android_client_info"]["package_name"] == PACOTE_ANDROID),
                   clientes[0])
    return {
        "app_id": cliente["client_info"]["mobilesdk_app_id"],
        "api_key": cliente["api_key"][0]["current_key"],
        "project_id": info["project_id"],
        "sender_id": info["project_number"],
    }


def _iniciar_firebase():
    """Inicia o Firebase no app (só uma vez). Retorna True se está pronto."""
    from jnius import autoclass
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    FirebaseApp = autoclass("com.google.firebase.FirebaseApp")
    if not FirebaseApp.getApps(activity).isEmpty():
        return True
    cfg = _ler_config_firebase()
    Builder = autoclass("com.google.firebase.FirebaseOptions$Builder")
    opcoes = (Builder()
              .setApplicationId(cfg["app_id"])
              .setApiKey(cfg["api_key"])
              .setProjectId(cfg["project_id"])
              .setGcmSenderId(cfg["sender_id"])
              .build())
    FirebaseApp.initializeApp(activity, opcoes)
    return True


def obter_token_fcm(timeout=30):
    """Token do aparelho no Firebase, ou None se não for possível (ex.: no computador)."""
    if platform != "android":
        return None
    try:
        from jnius import autoclass
        _iniciar_firebase()
        FirebaseMessaging = autoclass("com.google.firebase.messaging.FirebaseMessaging")
        tarefa = FirebaseMessaging.getInstance().getToken()
        limite = time.time() + timeout
        while not tarefa.isComplete():
            if time.time() > limite:
                logger.warning("Push: tempo esgotado ao obter o token do Firebase.")
                return None
            time.sleep(0.25)
        if not tarefa.isSuccessful():
            logger.warning("Push: o Firebase não devolveu o token.")
            return None
        return str(tarefa.getResult())
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Push: falha ao obter token do Firebase: {e}")
        return None


def _registrar_no_servidor():
    global _em_andamento
    try:
        token = obter_token_fcm()
        if not token:
            return
        ok, res = api.registrar_dispositivo(token)
        if ok:
            logger.info("Push: aparelho registrado no servidor.")
        else:
            logger.warning(f"Push: não foi possível registrar o aparelho: {res}")
    finally:
        with _trava:
            _em_andamento = False


def registrar_token_se_disponivel():
    """Pede a permissão de notificações e, em segundo plano, registra o aparelho no servidor.

    Não bloqueia o app e pode ser chamada várias vezes (só uma execução por vez). Ao abrir o app a
    cada vez, o token é registrado de novo, o que também cobre a troca de token feita pelo Firebase.
    """
    global _em_andamento
    if platform != "android":
        logger.info("Push: disponível apenas no Android.")
        return False
    with _trava:
        if _em_andamento:
            return False
        _em_andamento = True

    def _depois_da_permissao(permissoes=None, concedidas=None):
        # Mesmo sem a permissão o token é registrado; só não aparecerá notificação até o usuário permitir.
        if concedidas is not None and not all(concedidas):
            logger.info("Push: permissão de notificações negada pelo usuário.")
        threading.Thread(target=_registrar_no_servidor, daemon=True).start()

    try:
        from android.permissions import request_permissions, check_permission
        if check_permission(PERMISSAO_NOTIFICACOES):
            _depois_da_permissao()
        else:
            request_permissions([PERMISSAO_NOTIFICACOES], _depois_da_permissao)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Push: falha ao pedir permissão: {e}")
        _depois_da_permissao()
    return True
