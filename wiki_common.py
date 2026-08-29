# -*- coding: utf-8 -*-
"""
wiki_common.py
==============

ETAPA 1 do trabalho: lógica comum de acesso à Wikipédia, compartilhada
pelas duas soluções de scraping (Requests+BeautifulSoup e Scrapy).

Aqui resolvemos três problemas centrais:

1. Como transformar um termo digitado pelo usuário em uma URL válida
   da Wikipédia em português, mesmo quando o termo não é exatamente
   igual ao título do artigo (ex.: "ciencia de dados" sem acento).
2. Como acessar a página e tratar erros de rede/HTTP.
3. Como extrair, a partir do HTML, apenas o texto relevante do artigo
   (parágrafos do corpo), descartando menu lateral, cabeçalho, rodapé,
   caixas de referência, tabelas de navegação etc.

Este módulo é importado tanto por `scraping_bs4.py` quanto pelo
spider do Scrapy, para garantir que as duas soluções produzam
resultados equivalentes (mesmo critério de extração de texto).
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Optional

import requests
from bs4 import BeautifulSoup

WIKI_LANG = "pt"
WIKI_BASE = f"https://{WIKI_LANG}.wikipedia.org"
WIKI_API = f"{WIKI_BASE}/w/api.php"
USER_AGENT = (
    "TrabalhoAcademicoWebScraping/1.0 "
    "(uso educacional - disciplina de ingestao de dados)"
)
TIMEOUT = 10  # segundos


class TermoVazioError(Exception):
    """Levantado quando o termo informado é vazio ou só espaços."""


class PaginaNaoEncontradaError(Exception):
    """Levantado quando não existe artigo correspondente ao termo."""


class ErroDeConexaoError(Exception):
    """Levantado para problemas de rede/timeout ao falar com a Wikipédia."""


class RespostaInvalidaError(Exception):
    """Levantado quando a Wikipédia responde, mas com HTTP != 200."""


@dataclass
class PaginaWikipedia:
    termo_original: str
    titulo_resolvido: str
    url: str
    texto: str


def criar_sessao_http() -> requests.Session:
    """Cria uma sessão requests reutilizável (mesma conexão TCP entre os
    5 acessos), com um User-Agent identificável, conforme boas práticas
    de uso da API/site da Wikipédia."""
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


# Mantido por compatibilidade interna (alias).
_sessao_http = criar_sessao_http


def resolver_titulo(termo: str, sessao: Optional[requests.Session] = None) -> str:
    """
    ETAPA 1.a — termo -> título real do artigo.

    Em vez de simplesmente trocar espaços por "_" e torcer para que o
    termo bata exatamente com o título do artigo (o que falha para
    termos sem acentuação, no plural, com grafia levemente diferente
    etc.), usamos a API de busca "opensearch" da própria Wikipédia
    para encontrar o título oficial mais provável.

    Isso resolve, de forma robusta, o requisito da ETAPA 9 de tratar
    "termo sem correspondência exata na Wikipédia".
    """
    termo = (termo or "").strip()
    if not termo:
        raise TermoVazioError("O termo informado está vazio.")

    sessao = sessao or _sessao_http()
    params = {
        "action": "opensearch",
        "search": termo,
        "limit": 1,
        "namespace": 0,
        "format": "json",
    }
    try:
        resp = sessao.get(WIKI_API, params=params, timeout=TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise ErroDeConexaoError(
            f"Falha de conexão ao consultar a API da Wikipédia para '{termo}': {exc}"
        ) from exc

    if resp.status_code != 200:
        raise RespostaInvalidaError(
            f"A API da Wikipédia respondeu com status {resp.status_code} para '{termo}'."
        )

    dados = resp.json()
    # Formato do opensearch: [termo_buscado, [titulos], [descricoes], [urls]]
    titulos = dados[1] if len(dados) > 1 else []
    if not titulos:
        raise PaginaNaoEncontradaError(
            f"Nenhum artigo da Wikipédia foi encontrado para o termo '{termo}'."
        )
    return titulos[0]


def montar_url(titulo: str) -> str:
    """ETAPA 1.b — título do artigo -> URL válida."""
    titulo_url = titulo.strip().replace(" ", "_")
    titulo_url = urllib.parse.quote(titulo_url, safe="_():,")
    return f"{WIKI_BASE}/wiki/{titulo_url}"


def baixar_html(url: str, sessao: Optional[requests.Session] = None) -> str:
    """ETAPA 1.c — acessa a página e retorna o HTML bruto."""
    sessao = sessao or _sessao_http()
    try:
        resp = sessao.get(url, timeout=TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise ErroDeConexaoError(f"Falha de conexão ao acessar '{url}': {exc}") from exc

    if resp.status_code == 404:
        raise PaginaNaoEncontradaError(f"Página não encontrada (404): {url}")
    if resp.status_code != 200:
        raise RespostaInvalidaError(
            f"A Wikipédia respondeu com status {resp.status_code} para '{url}'."
        )
    return resp.text


def extrair_texto_do_html(html: str) -> str:
    """
    ETAPA 1.d/1.e — identifica o conteúdo principal do artigo e extrai
    apenas o texto relevante.

    Estratégia:
    - O corpo do artigo da Wikipédia fica dentro de
      <div id="mw-content-text">.
    - Dentro dele, pegamos apenas os parágrafos <p> "de primeiro nível"
      (o conteúdo textual em prosa), ignorando:
        * barra lateral / infobox (class="infobox")
        * tabelas de navegação, notas de rodapé, referências
        * menus, categorias, links de edição
    - Marcadores de citação como "[1]", "[2]" são removidos do texto.
    """
    soup = BeautifulSoup(html, "html.parser")

    conteudo = soup.find("div", id="mw-content-text")
    if conteudo is None:
        raise PaginaNaoEncontradaError(
            "Não foi possível localizar o conteúdo principal do artigo (mw-content-text)."
        )

    # Remove elementos que não são texto de prosa do artigo.
    for seletor in [
        "table",          # infoboxes, tabelas de navegação
        "sup.reference",  # marcadores de nota [1], [2]...
        ".mw-editsection",  # links "[editar]"
        ".navbox",
        ".metadata",
        "style",
        "script",
    ]:
        for tag in conteudo.select(seletor):
            tag.decompose()

    paragrafos = conteudo.find_all("p", recursive=True)
    partes = []
    for p in paragrafos:
        texto_p = p.get_text(separator=" ", strip=True)
        if texto_p:
            partes.append(texto_p)

    texto_final = "\n".join(partes)
    # Remove eventuais marcadores de referência residuais tipo [1], [nota 1]
    texto_final = re.sub(r"\[\s*\d+\s*\]|\[[^\]]{0,15}\]", "", texto_final)
    return texto_final.strip()


def obter_pagina(termo: str, sessao: Optional[requests.Session] = None) -> PaginaWikipedia:
    """Função de conveniência que encadeia as etapas 1.a a 1.e."""
    sessao = sessao or _sessao_http()
    titulo = resolver_titulo(termo, sessao)
    url = montar_url(titulo)
    html = baixar_html(url, sessao)
    texto = extrair_texto_do_html(html)
    if not texto:
        raise PaginaNaoEncontradaError(
            f"A página '{url}' foi acessada, mas nenhum texto de artigo foi extraído "
            "(pode ser uma página de desambiguação ou redirecionamento)."
        )
    return PaginaWikipedia(
        termo_original=termo, titulo_resolvido=titulo, url=url, texto=texto
    )
