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
        # so professor tem conta, e exige convite
        base = {"nome": "Prof Teste", "email": "prof@ufc.br", "senha": "senha123", "tipo": "professor"}
        assert c.post("/auth/cadastro", json=base).status_code == 403
        assert c.post("/auth/cadastro", json={**base, "tipo": "aluno", "codigo_convite": "convite123"}).status_code == 422
        r = c.post("/auth/cadastro", json={**base, "codigo_convite": "convite123", "disciplina": "Mineralogia"})
        assert r.status_code == 201
        prof = r.json()["token"]
        assert c.post("/auth/cadastro", json={**base, "codigo_convite": "convite123"}).status_code == 409
        assert c.post("/auth/login", json={"email": "prof@ufc.br", "senha": "errada"}).status_code == 401

        # sem login: nao cria aula; com professor: cria com arquivo
        assert c.post("/aulas", data={"titulo": "X"}).status_code == 401
        r = c.post("/aulas", data={"titulo": "Aula 1", "disciplina": "Mineralogia",
                                   "links": '[{"titulo":"Video","url":"https://youtu.be/x"}]'},
                   files=[("arquivos", ("slides.pdf", io.BytesIO(b"%PDF-1.4 conteudo"), "application/pdf"))],
                   headers=H(prof))
        assert r.status_code == 201, r.text
        aula = r.json()
        assert aula["professor"] == "Prof Teste" and len(aula["arquivos"]) == 1 and len(aula["links"]) == 1
        r = c.post("/aulas", data={"titulo": "Mal"}, files=[("arquivos", ("a.exe", io.BytesIO(b"x"), "x/y"))],
                   headers=H(prof))
        assert r.status_code == 415

        # qualquer pessoa (sem login) visualiza e baixa
        assert len(c.get("/aulas").json()) == 1
        assert c.get(f"/aulas/{aula['id']}").json()["titulo"] == "Aula 1"
        d = c.get(f"/arquivos/{aula['arquivos'][0]['id']}")
        assert d.status_code == 200 and d.content.startswith(b"%PDF")
        assert [p["nome"] for p in c.get("/professores").json()] == ["Prof Teste"]
        assert "email" not in c.get("/professores").json()[0]  # nao expoe e-mail

        # outro professor nao edita nem apaga aula alheia
        outro = c.post("/auth/cadastro", json={"nome": "Outro", "email": "o@ufc.br", "senha": "senha123",
                       "tipo": "professor", "codigo_convite": "convite123"}).json()["token"]
        assert c.delete(f"/aulas/{aula['id']}", headers=H(outro)).status_code == 403
        assert c.delete(f"/aulas/{aula['id']}").status_code == 401

        # edicao pelo dono: acrescenta arquivo novo e a resposta ja o lista
        r = c.put(f"/aulas/{aula['id']}", data={"titulo": "Aula 1a", "links": "[]", "remover_arquivos": "[]"},
                  files=[("arquivos", ("extra.txt", io.BytesIO(b"x"), "text/plain"))], headers=H(prof))
        assert r.status_code == 200 and sorted(a["nome"] for a in r.json()["arquivos"]) == ["extra.txt", "slides.pdf"]
        aula = c.get(f"/aulas/{aula['id']}").json()

        # edicao pelo dono: troca titulo e remove o arquivo
        r = c.put(f"/aulas/{aula['id']}", data={"titulo": "Aula 1b", "links": "[]",
                  "remover_arquivos": "[" + ",".join(str(a["id"]) for a in aula["arquivos"]) + "]"}, headers=H(prof))
        assert r.status_code == 200 and r.json()["titulo"] == "Aula 1b" and r.json()["arquivos"] == []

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
        assert len(c.get("/aulas").json()) == 1  # aulas preservadas

        # excluir aula e conta
        assert c.delete(f"/aulas/{aula['id']}", headers=H(prof)).status_code == 204
        assert c.delete("/auth/me", headers=H(outro)).status_code == 204
        assert c.get("/auth/me", headers=H(outro)).status_code == 401

        # dispositivos / notificacoes
        assert c.post("/dispositivos", json={"token": "t" * 30}).status_code == 204
        assert c.get("/notificacoes").status_code == 200
        assert c.get("/saude").json() == {"status": "ok"}


def test_scraper_extrai_posts():
    from app.scraper import extrair_posts, hash_pagina
    html = '<article><h2><a href="/pt/edital-bolsa">Edital de bolsas 2026 aberto</a></h2></article>'
    assert extrair_posts(html, "https://geologia.ufc.br/pt/")[0]["id"] == "https://geologia.ufc.br/pt/edital-bolsa"
    assert hash_pagina("<p>a</p>") != hash_pagina("<p>b</p>")
