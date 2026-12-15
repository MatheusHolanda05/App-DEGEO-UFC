# DEGEO UFC - API (backend)

FastAPI + PostgreSQL. Substitui o armazenamento local (JSON/SQLite) do app: usuarios, aulas, arquivos,
notificacoes, recuperacao de senha por e-mail e verificacao dos sites da UFC (24h, no servidor).

## Rodar local
    cd backend
    cp .env.example .env        # edite SECRET_KEY e PROFESSOR_INVITE_CODE
    pip install -r requirements.txt
    uvicorn app.main:app --reload        # docs interativas em http://localhost:8000/docs
    pytest -q tests

## Principais rotas
| Rota | Quem |
|---|---|
| POST /auth/cadastro, /auth/login, GET/DELETE /auth/me | todos (professor exige `codigo_convite`) |
| POST /auth/recuperar-senha, /auth/verificar-codigo, /auth/redefinir-senha | todos |
| GET /professores, GET /aulas[?professor_id=], GET /aulas/{id}, GET /arquivos/{id} | logado |
| POST /aulas, PUT/DELETE /aulas/{id} (multipart) | professor dono |
| POST /aulas/{id}/comentarios | logado |
| GET /notificacoes?desde=ISO8601, POST/DELETE /dispositivos | publico |
