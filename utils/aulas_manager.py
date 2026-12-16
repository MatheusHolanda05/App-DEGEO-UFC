# utils/aulas_manager.py
"""Aulas: agora ficam no servidor (API). Mantém a mesma interface usada pelas telas.

Arquivos de uma aula:
  - já enviados ao servidor são representados na tela de edição como "srv:<id>:<nome>"
  - arquivos novos (escolhidos no aparelho) são caminhos locais normais
"""
import logging
import os

from services.api_client import api

logger = logging.getLogger('degeo_app')

PREFIXO_SERVIDOR = "srv:"


def arquivo_do_servidor(arquivo):
    """Texto que representa um arquivo já enviado, na lista da tela de edição."""
    return f"{PREFIXO_SERVIDOR}{arquivo['id']}:{arquivo['nome']}"


def nome_para_exibir(caminho):
    """Nome do arquivo para mostrar na tela, seja do servidor ou local."""
    if str(caminho).startswith(PREFIXO_SERVIDOR):
        return str(caminho).split(":", 2)[2]
    return os.path.basename(caminho)


def _ids_do_servidor(caminhos):
    ids = set()
    for c in caminhos or []:
        if str(c).startswith(PREFIXO_SERVIDOR):
            try:
                ids.add(int(str(c).split(":", 2)[1]))
            except (ValueError, IndexError):
                pass
    return ids


class AulasManager:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir  # mantido por compatibilidade com as telas
        self.ultimo_erro = None   # mensagem do último erro de rede (ou None)
        self._cache = []

    def obter_aulas(self):
        """Todas as aulas (cada uma com 'arquivos', 'links' e 'comentarios')."""
        ok, res = api.listar_aulas()
        if ok:
            self._cache = res
            self.ultimo_erro = None
        else:
            self.ultimo_erro = res
            logger.warning(f"Não foi possível carregar as aulas: {res}")
        return list(self._cache)

    def criar_aula(self, titulo, disciplina, observacoes="", arquivos=None, links=None, professor=""):
        if not titulo:
            return False, "Título é obrigatório"
        novos = [a for a in (arquivos or []) if not str(a).startswith(PREFIXO_SERVIDOR)]
        return api.salvar_aula(None, titulo, disciplina, observacoes, novos, links)

    def atualizar_aula(self, aula_id, titulo, disciplina, observacoes="", arquivos=None, links=None, professor=""):
        if not titulo:
            return False, "Título é obrigatório"
        ok, atual = api.obter_aula(aula_id)
        if not ok:
            return False, atual
        mantidos = _ids_do_servidor(arquivos)
        remover = [a["id"] for a in atual.get("arquivos", []) if a["id"] not in mantidos]
        novos = [a for a in (arquivos or []) if not str(a).startswith(PREFIXO_SERVIDOR)]
        if links is None:
            links = atual.get("links", [])
        return api.salvar_aula(aula_id, titulo, disciplina, observacoes, novos, links, remover)

    def excluir_aula(self, aula_id):
        return api.excluir_aula(aula_id)

    def adicionar_comentario(self, aula_id, nome_aluno, comentario):
        # O servidor registra o comentário em nome do usuário logado.
        ok, res = api._chamar("POST", f"/aulas/{aula_id}/comentarios", json={"comentario": comentario})
        return (True, "Comentário adicionado com sucesso") if ok else (False, res)
