import io
import os

os.environ.update(DATABASE_URL="sqlite:///./test.db", SECRET_KEY="x" * 32, PROFESSOR_INVITE_CODE="convite123",
                  ENABLE_SCRAPER="0", UPLOAD_DIR="./test_uploads")
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app import email_service  # noqa: E402

enviados = []
email_service.enviar_email = lambda d, a, t: enviados.append((d, t)) or True
import app.routers.auth as auth_mod  # noqa: E402
auth_mod.enviar_email = email_service.enviar_email


def H(t):
    return {"Authorization": f"Bearer {t}"}


def test_fluxo_completo():
    with TestClient(app) as c:
        # professor exige convite
        base = {"nome": "Prof Teste", "email": "prof@ufc.br", "senha": "senha123", "tipo": "professor"}
        assert c.post("/auth/cadastro", json=base).status_code == 403
        r = c.post("/auth/cadastro", json={**base, "codigo_convite": "convite123", "disciplina": "Mineralogia"})
        assert r.status_code == 201
        prof = r.json()["token"]
        assert c.post("/auth/cadastro", json={**base, "codigo_convite": "convite123"}).status_code == 409
        aluno = c.post("/auth/cadastro", json={"nome": "Aluno", "email": "a@alu.ufc.br", "senha": "abc123",
                                               "tipo": "aluno"}).json()["token"]
        assert c.post("/auth/login", json={"email": "prof@ufc.br", "senha": "errada"}).status_code == 401

        # aluno nao cria aula; professor cria com arquivo
        assert c.post("/aulas", data={"titulo": "X"}, headers=H(aluno)).status_code == 403
        r = c.post("/aulas", data={"titulo": "Aula 1", "disciplina": "Mineralogia",
                                   "links": '[{"titulo":"Video","url":"https://youtu.be/x"}]'},
                   files=[("arquivos", ("slides.pdf", io.BytesIO(b"%PDF-1.4 conteudo"), "application/pdf"))],
                   headers=H(prof))
        assert r.status_code == 201, r.text
        aula = r.json()
        assert aula["professor"] == "Prof Teste" and len(aula["arquivos"]) == 1 and len(aula["links"]) == 1
        # extensao proibida
        r = c.post("/aulas", data={"titulo": "Mal"}, files=[("arquivos", ("a.exe", io.BytesIO(b"x"), "x/y"))],
                   headers=H(prof))
        assert r.status_code == 415

        # aluno ve, baixa e comenta
        assert len(c.get("/aulas", headers=H(aluno)).json()) == 1
        assert c.get("/aulas").status_code == 401
        d = c.get(f"/arquivos/{aula['arquivos'][0]['id']}", headers=H(aluno))
        assert d.status_code == 200 and d.content.startswith(b"%PDF")
        assert c.post(f"/aulas/{aula['id']}/comentarios", json={"comentario": "Ótima!"},
                      headers=H(aluno)).status_code == 201
        assert c.get(f"/aulas/{aula['id']}", headers=H(aluno)).json()["comentarios"][0]["nome_aluno"] == "Aluno"

        # outro professor nao edita aula alheia
        outro = c.post("/auth/cadastro", json={"nome": "Outro", "email": "o@ufc.br", "senha": "senha123",
                       "tipo": "professor", "codigo_convite": "convite123"}).json()["token"]
        assert c.delete(f"/aulas/{aula['id']}", headers=H(outro)).status_code == 403
        assert len(c.get("/professores", headers=H(aluno)).json()) == 2

        # recuperacao de senha
        assert c.post("/auth/recuperar-senha", json={"email": "naoexiste@x.com"}).status_code == 200
        assert enviados == []
        c.post("/auth/recuperar-senha", json={"email": "prof@ufc.br"})
        codigo = enviados[-1][1].split("é: ")[1][:6]
        assert c.post("/auth/verificar-codigo", json={"email": "prof@ufc.br", "codigo": "000000"}).status_code == 400
        r = c.post("/auth/redefinir-senha", json={"email": "prof@ufc.br", "codigo": codigo, "nova_senha": "nova1234"})
        assert r.status_code == 200
        assert c.post("/auth/redefinir-senha", json={"email": "prof@ufc.br", "codigo": codigo,
                                                      "nova_senha": "outra123"}).status_code == 400  # uso unico
        assert c.post("/auth/login", json={"email": "prof@ufc.br", "senha": "nova1234"}).status_code == 200
        assert len(c.get("/aulas", headers=H(aluno)).json()) == 1  # aulas preservadas

        # excluir aula e conta
        assert c.delete(f"/aulas/{aula['id']}", headers=H(prof)).status_code == 204
        assert c.delete("/auth/me", headers=H(aluno)).status_code == 204
        assert c.get("/auth/me", headers=H(aluno)).status_code == 401

        # dispositivos / notificacoes
        assert c.post("/dispositivos", json={"token": "t" * 30}).status_code == 204
        assert c.get("/notificacoes").status_code == 200
        assert c.get("/saude").json() == {"status": "ok"}


def test_scraper_extrai_posts():
    from app.scraper import extrair_posts, hash_pagina
    html = '<article><h2><a href="/pt/edital-bolsa">Edital de bolsas 2026 aberto</a></h2></article>'
    assert extrair_posts(html, "https://geologia.ufc.br/pt/")[0]["id"] == "https://geologia.ufc.br/pt/edital-bolsa"
    assert hash_pagina("<p>a</p>") != hash_pagina("<p>b</p>")
