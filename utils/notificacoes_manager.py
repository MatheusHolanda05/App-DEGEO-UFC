# utils/notificacoes_manager.py
"""Notificações: o servidor detecta as novidades dos sites da UFC (a cada 10 min, 24h por dia).
O app guarda só o que o usuário já leu (por recurso) e conta o que é mais novo."""
import json
import logging
import os
from datetime import datetime

logger = logging.getLogger('degeo_app')


def agora_utc():
    return datetime.utcnow()


def _parse(iso):
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "")).replace(tzinfo=None)
    except (ValueError, TypeError):
        return None


class NotificacoesManager:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        self.estado_file = os.path.join(data_dir, "notificacoes_estado.json")
        self.badge_manager = None
        self._estado = self._carregar()

    # ------------------------------------------------------------ estado local
    def _carregar(self):
        try:
            with open(self.estado_file, "r", encoding="utf-8") as f:
                dados = json.load(f)
                if isinstance(dados, dict):
                    dados.setdefault("lidas", {})
                    return dados
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return {"lidas": {}, "ultimo_id_visto": None}

    def _salvar(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.estado_file, "w", encoding="utf-8") as f:
                json.dump(self._estado, f, ensure_ascii=False, indent=2)
        except Exception as e:  # noqa: BLE001
            logger.error(f"Erro ao salvar estado das notificações: {e}")

    def ultima_lida(self, recurso):
        """Data (UTC) da última leitura. Na 1ª vez, começa 'agora' para não contar o histórico."""
        valor = self._estado["lidas"].get(recurso)
        if valor is None:
            valor = agora_utc().isoformat()
            self._estado["lidas"][recurso] = valor
            self._salvar()
        return _parse(valor)

    def marcar_como_lida(self, recurso, notificacao_id=None):
        self._estado["lidas"][recurso] = agora_utc().isoformat()
        self._salvar()
        return True

    @property
    def ultimo_id_visto(self):
        return self._estado.get("ultimo_id_visto")

    @ultimo_id_visto.setter
    def ultimo_id_visto(self, valor):
        self._estado["ultimo_id_visto"] = valor
        self._salvar()

    # --------------------------------------------------------------- serviços
    def inicializar_servicos(self):
        """Inicializa badge e registro do aparelho para push (Fase 2: token real do Firebase)."""
        try:
            from utils.badge_manager import BadgeManager
            self.badge_manager = BadgeManager()
            from services.fcm_service import registrar_token_se_disponivel
            registrar_token_se_disponivel()
        except Exception as e:  # noqa: BLE001
            logger.error(f"Erro ao inicializar serviços de notificação: {e}")

    def mostrar_notificacao_local(self, titulo, mensagem):
        try:
            from plyer import notification
            notification.notify(title=titulo, message=mensagem, timeout=10, app_name="DEGEO UFC")
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Notificação local indisponível: {e}")

    def atualizar_badge(self, total):
        if self.badge_manager:
            self.badge_manager.atualizar_badge(total)
