"""Verifica os sites da UFC/Geologia e cria notificacoes (substitui o AtualizacoesManager do app).

- 'noticias': detecta cada post novo (por link) e notifica.
- demais paginas: detecta mudanca no conteudo (hash do texto) e gera 1 aviso.
A primeira varredura apenas 'aprende' o estado atual, sem notificar (evita enxurrada).
"""
import hashlib
import logging
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from sqlalchemy.exc import IntegrityError

from .database import SessionLocal
from .models import EstadoSite, Notificacao, agora
from . import push

log = logging.getLogger("degeo")

SITES = {
    "noticias": ("Notícias", "https://geologia.ufc.br/pt/category/noticias/", "posts"),
    "calendario": ("Calendário Acadêmico", "https://www.ufc.br/calendario-universitario/2025", "pagina"),
    "revista": ("Revista", "https://www.periodicos.ufc.br/index.php/geologia", "pagina"),
    "graduacao": ("Graduação", "https://geologia.ufc.br/pt/graduacao/", "pagina"),
    "sobre_geologia": ("Sobre a Geologia", "https://geologia.ufc.br/pt/sobre-a-geologia/", "pagina"),
    "sobre_departamento": ("Sobre o Departamento", "https://geologia.ufc.br/pt/sobre/", "pagina"),
    "coordenacao": ("Coordenação",
                    "https://geologia.ufc.br/pt/estrutura-organizacional-da-coordenacao-de-graduacao/", "pagina"),
    "acessibilidade": ("Acessibilidade", "https://geologia.ufc.br/pt/acessibilidade/", "pagina"),
    "normas_ufc": ("Normas UFC", "https://geologia.ufc.br/pt/estatuto-regimento-e-normas-da-ufc/", "pagina"),
}
HEADERS = {"User-Agent": "DEGEO-App-Bot/1.0 (monitor de noticias do departamento)"}


def _baixar(url: str) -> str | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return r.text
    except Exception as e:
        log.warning("Falha ao baixar %s: %s", url, e)
        return None


def extrair_posts(html: str, base: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    itens, vistos = [], set()
    for art in soup.select("article, .post, .entry, .news-item"):
        titulo_el = art.find(["h1", "h2", "h3", "h4"])
        a = (titulo_el.find("a") if titulo_el else None) or art.find("a", href=True)
        if not titulo_el or not a or not a.get("href"):
            continue
        link = urljoin(base, a["href"])
        titulo = titulo_el.get_text(" ", strip=True)
        if link in vistos or len(titulo) < 10:
            continue
        vistos.add(link)
        itens.append({"id": link, "titulo": titulo, "url": link})
    return itens


def hash_pagina(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        t.decompose()
    texto = " ".join(soup.get_text(" ", strip=True).split())
    return hashlib.sha256(texto.encode()).hexdigest()


def _novas(db, chave: str, nome: str, url: str, modo: str, estado: EstadoSite) -> list[Notificacao]:
    html = _baixar(url)
    if html is None:
        return []
    criadas = []
    if modo == "posts":
        itens = extrair_posts(html, url)
        if not estado.iniciado:
            for it in itens:  # aprende o que ja existe, sem notificar
                db.add(Notificacao(recurso=chave, item_id=it["id"], titulo=it["titulo"][:255],
                                   mensagem="", url=it["url"], data=agora()))
            return []
        existentes = {i for (i,) in db.query(Notificacao.item_id).filter(Notificacao.recurso == chave)}
        for it in itens:
            if it["id"] not in existentes:
                criadas.append(Notificacao(recurso=chave, item_id=it["id"], titulo=f"{nome}: {it['titulo']}"[:255],
                                           mensagem="Nova publicação disponível", url=it["url"], data=agora()))
    else:
        h = hash_pagina(html)
        if estado.iniciado and estado.hash_conteudo and estado.hash_conteudo != h:
            criadas.append(Notificacao(recurso=chave, item_id=f"{url}#{h[:12]}", titulo=f"{nome}: página atualizada",
                                       mensagem="O conteúdo foi alterado", url=url, data=agora()))
        estado.hash_conteudo = h
    return criadas


def verificar_todos() -> int:
    total = 0
    db = SessionLocal()
    try:
        for chave, (nome, url, modo) in SITES.items():
            estado = db.get(EstadoSite, chave) or EstadoSite(chave=chave, iniciado=False)
            db.add(estado)
            try:
                novas = _novas(db, chave, nome, url, modo, estado)
                estado.ultima_verificacao = agora()
                estado.iniciado = True
                db.add_all(novas)
                db.commit()
            except IntegrityError:
                db.rollback()
                continue
            except Exception:
                db.rollback()
                log.exception("Erro verificando %s", chave)
                continue
            for n in novas[:3]:  # no maximo 3 push por site por rodada
                push.enviar_para_todos(db, n.titulo, n.mensagem or "Toque para ver", {"recurso": chave, "url": n.url})
            total += len(novas)
    finally:
        db.close()
    return total
