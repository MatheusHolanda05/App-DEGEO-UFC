# utils/atualizacoes_manager.py
"""Contagem de novidades por seção (notícias, calendário...). Busca tudo de uma vez no servidor."""
import logging
import threading
import time

from kivy.clock import Clock

from services.api_client import api
from utils.notificacoes_manager import NotificacoesManager, _parse

logger = logging.getLogger('degeo_app')


class AtualizacoesManager:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        self.notificacoes_manager = NotificacoesManager(data_dir=data_dir)
        self.intervalo_minimo = 120  # s entre consultas ao servidor
        self._contagens = {}
        self._ultima_busca = 0.0
        self._em_andamento = False
        self._pendentes = []  # [(chave, callback)]
        self._lock = threading.Lock()

    # ---------------------------------------------------------------- consulta
    def verificar_atualizacao(self, chave, url=None, callback=None):
        """Devolve já a contagem em cache e, quando houver dado novo, chama callback(quantidade)
        na thread principal. `url` é ignorado (mantido por compatibilidade)."""
        with self._lock:
            if callback:
                self._pendentes.append((chave, callback))
            fresco = (time.time() - self._ultima_busca) < self.intervalo_minimo
            if fresco and not self._em_andamento:
                self._despachar()
            elif not self._em_andamento:
                self._em_andamento = True
                threading.Thread(target=self._buscar, daemon=True).start()
        return self._contagens.get(chave, 0)

    def forcar_verificacao(self, chave, url=None, callback=None):
        self._ultima_busca = 0.0
        return self.verificar_atualizacao(chave, url, callback)

    def _buscar(self):
        nm = self.notificacoes_manager
        try:
            chaves = {c for c, _ in self._pendentes} or set(self._contagens)
            desde = min((nm.ultima_lida(c) for c in chaves), default=None)
            ok, itens = api.notificacoes(desde=desde.isoformat() if desde else None, limite=200)
            if ok:
                contagens = {c: 0 for c in chaves}
                for n in itens:
                    quando, rec = _parse(n.get("data")), n.get("recurso")
                    if rec in contagens and quando and quando > nm.ultima_lida(rec):
                        contagens[rec] += 1
                self._contagens.update(contagens)
                self._avisar_novas(itens)
                nm.atualizar_badge(sum(self._contagens.values()))
                self._ultima_busca = time.time()
            else:
                logger.warning(f"Falha ao consultar notificações: {itens}")
        except Exception as e:  # noqa: BLE001
            logger.error(f"Erro ao consultar atualizações: {e}", exc_info=True)
        finally:
            with self._lock:
                self._em_andamento = False
                self._despachar()

    def _avisar_novas(self, itens):
        """Mostra notificação do sistema para novidades surgidas desde a última consulta."""
        nm = self.notificacoes_manager
        if not itens:
            return
        maior = max(n["id"] for n in itens)
        visto = nm.ultimo_id_visto
        if visto is not None:
            for n in [i for i in itens if i["id"] > visto][:3]:
                nm.mostrar_notificacao_local(n.get("titulo", "DEGEO UFC"), n.get("mensagem") or "Toque para ver")
        if visto is None or maior > visto:
            nm.ultimo_id_visto = maior

    def _despachar(self):
        pendentes, self._pendentes = self._pendentes, []
        for chave, cb in pendentes:
            valor = self._contagens.get(chave, 0)
            Clock.schedule_once(lambda dt, c=cb, v=valor: c(v), 0)

    # ------------------------------------------------------------------ leitura
    def marcar_como_lido(self, chave):
        self._contagens[chave] = 0
        return self.notificacoes_manager.marcar_como_lida(chave)
