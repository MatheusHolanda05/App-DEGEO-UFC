# services/api_client.py
"""Cliente da API do DEGEO (servidor online).

Todas as chamadas devolvem (sucesso, resultado):
  - sucesso=True  -> resultado com os dados
  - sucesso=False -> resultado é uma mensagem pronta para mostrar ao usuário
"""
import logging
import mimetypes
import os
import threading

import requests

logger = logging.getLogger('degeo_app')

# Endereço do servidor. Pode ser trocado sem mexer no código: DEGEO_API_URL=http://localhost:8000
API_URL = os.getenv("DEGEO_API_URL", "https://degeo-api.onrender.com").rstrip("/")

# (conexão, leitura). O plano gratuito "dorme" e a primeira resposta pode levar ~50 s.
TIMEOUT = (15, 90)
TIMEOUT_UPLOAD = (15, 600)

_MENSAGENS = {
    "value_error": "Valor inválido",
    "string_too_short": "Texto curto demais",
    "string_too_long": "Texto longo demais",
    "missing": "Campo obrigatório",
}
_CAMPOS = {"email": "E-mail", "senha": "Senha", "nova_senha": "Nova senha", "nome": "Nome",
           "titulo": "Título", "codigo": "Código"}


def _msg_validacao(detalhes):
    """Converte o erro 422 do servidor em texto amigável."""
    partes = []
    for d in detalhes if isinstance(detalhes, list) else []:
        campo = _CAMPOS.get((d.get("loc") or [""])[-1], str((d.get("loc") or [""])[-1]))
        tipo = d.get("type", "")
        if "email" in tipo or "email" in str(d.get("msg", "")).lower():
            partes.append("E-mail inválido")
        elif tipo == "string_too_short" and campo in ("Senha", "Nova senha"):
            partes.append("A senha deve ter pelo menos 6 caracteres")
        elif tipo == "string_too_long" and campo in ("Senha", "Nova senha"):
            partes.append("A senha deve ter no máximo 64 caracteres")
        else:
            partes.append(f"{campo}: {_MENSAGENS.get(tipo, d.get('msg', 'inválido'))}")
    return "; ".join(dict.fromkeys(partes)) or "Dados inválidos"


class ApiClient:
    def __init__(self, base_url=API_URL):
        self.base_url = base_url
        self.token = None
        self.usuario = None

    # ------------------------------------------------------------------ infra
    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _chamar(self, metodo, caminho, timeout=TIMEOUT, **kw):
        """Faz a requisição. Devolve (True, json|None) ou (False, mensagem)."""
        try:
            r = requests.request(metodo, self.base_url + caminho, headers=self._headers(),
                                 timeout=timeout, **kw)
        except requests.exceptions.ConnectTimeout:
            return False, "Não foi possível conectar ao servidor. Verifique sua internet."
        except requests.exceptions.ReadTimeout:
            return False, "O servidor demorou para responder. Tente novamente em instantes."
        except requests.exceptions.ConnectionError:
            return False, "Sem conexão com a internet."
        except Exception as e:  # noqa: BLE001
            logger.error(f"Erro inesperado na API: {e}", exc_info=True)
            return False, "Erro inesperado ao falar com o servidor."

        if r.status_code < 400:
            if r.status_code == 204 or not r.content:
                return True, None
            try:
                return True, r.json()
            except ValueError:
                return True, None

        if r.status_code == 401 and self.token:
            self.token = None  # sessão expirou
            self.usuario = None
            return False, "Sua sessão expirou. Faça login novamente."
        try:
            detalhe = r.json().get("detail")
        except ValueError:
            detalhe = None
        if r.status_code == 422:
            return False, _msg_validacao(detalhe)
        if isinstance(detalhe, str):
            return False, detalhe
        if r.status_code >= 500:
            return False, "O servidor está com problemas. Tente novamente mais tarde."
        return False, "Não foi possível concluir a operação."

    def aquecer(self):
        """Acorda o servidor (plano gratuito dorme) sem travar a tela."""
        def _ping():
            try:
                requests.get(self.base_url + "/saude", timeout=90)
            except Exception:  # noqa: BLE001
                pass
        threading.Thread(target=_ping, daemon=True).start()

    # ------------------------------------------------------------------- conta
    @property
    def logado(self):
        return bool(self.token)

    def login(self, email, senha):
        ok, res = self._chamar("POST", "/auth/login", json={"email": email.strip(), "senha": senha})
        if ok:
            self.token, self.usuario = res["token"], res["usuario"]
            return True, self.usuario
        return False, res

    def logout(self):
        self.token = None
        self.usuario = None

    def cadastrar_professor(self, nome, email, senha, codigo_convite, disciplina=None, genero=None):
        corpo = {"nome": nome.strip(), "email": email.strip(), "senha": senha, "tipo": "professor",
                 "codigo_convite": codigo_convite.strip(), "disciplina": disciplina, "genero": genero}
        ok, res = self._chamar("POST", "/auth/cadastro", json=corpo)
        if ok:
            self.token, self.usuario = res["token"], res["usuario"]
            return True, self.usuario
        return False, res

    def excluir_conta(self):
        ok, res = self._chamar("DELETE", "/auth/me")
        if ok:
            self.logout()
            return True, "Conta excluída com sucesso"
        return False, res

    def recuperar_senha(self, email):
        ok, res = self._chamar("POST", "/auth/recuperar-senha", json={"email": email.strip()})
        return (True, res["mensagem"]) if ok else (False, res)

    def verificar_codigo(self, email, codigo):
        ok, res = self._chamar("POST", "/auth/verificar-codigo",
                               json={"email": email.strip(), "codigo": codigo.strip()})
        return (True, res["mensagem"]) if ok else (False, res)

    def redefinir_senha(self, email, codigo, nova_senha):
        ok, res = self._chamar("POST", "/auth/redefinir-senha",
                               json={"email": email.strip(), "codigo": codigo.strip(), "nova_senha": nova_senha})
        return (True, res["mensagem"]) if ok else (False, res)

    # --------------------------------------------------------------- conteúdo
    def listar_professores(self):
        return self._chamar("GET", "/professores")

    def listar_aulas(self, professor_id=None):
        params = {"professor_id": professor_id} if professor_id else None
        return self._chamar("GET", "/aulas", params=params)

    def obter_aula(self, aula_id):
        return self._chamar("GET", f"/aulas/{aula_id}")

    @staticmethod
    def _anexos(caminhos):
        """Abre os arquivos locais para upload. Devolve (lista_para_requests, abertos)."""
        abertos, partes = [], []
        for c in caminhos or []:
            if os.path.isfile(c):
                f = open(c, "rb")
                abertos.append(f)
                tipo = mimetypes.guess_type(c)[0] or "application/octet-stream"
                partes.append(("arquivos", (os.path.basename(c), f, tipo)))
        return partes, abertos

    def salvar_aula(self, aula_id, titulo, disciplina, observacoes, caminhos_novos, links, remover_ids=None):
        """Cria (aula_id=None) ou atualiza uma aula. `links` é lista de {"titulo","url"}."""
        import json
        dados = {"titulo": titulo, "disciplina": disciplina or "", "observacoes": observacoes or "",
                 "links": json.dumps(links or [])}
        partes, abertos = self._anexos(caminhos_novos)
        try:
            if aula_id is None:
                return self._chamar("POST", "/aulas", timeout=TIMEOUT_UPLOAD, data=dados, files=partes or None)
            dados["remover_arquivos"] = json.dumps(list(remover_ids or []))
            return self._chamar("PUT", f"/aulas/{aula_id}", timeout=TIMEOUT_UPLOAD, data=dados,
                                files=partes or None)
        finally:
            for f in abertos:
                f.close()

    def excluir_aula(self, aula_id):
        ok, res = self._chamar("DELETE", f"/aulas/{aula_id}")
        return (True, "Aula excluída com sucesso") if ok else (False, res)

    def url_arquivo(self, arquivo_id):
        """Endereço público do arquivo (abre no navegador/leitor do aparelho)."""
        return f"{self.base_url}/arquivos/{arquivo_id}"

    # ----------------------------------------------------------- notificações
    def notificacoes(self, desde=None, recurso=None, limite=50):
        params = {"limite": limite}
        if desde:
            params["desde"] = desde
        if recurso:
            params["recurso"] = recurso
        return self._chamar("GET", "/notificacoes", params=params, timeout=(10, 60))

    def registrar_dispositivo(self, token_push, plataforma="android"):
        ok, res = self._chamar("POST", "/dispositivos", json={"token": token_push, "plataforma": plataforma})
        return (True, None) if ok else (False, res)


# Instância única usada por todo o app
api = ApiClient()
