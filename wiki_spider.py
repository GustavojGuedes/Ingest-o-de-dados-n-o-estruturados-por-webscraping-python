# -*- coding: utf-8 -*-
"""
wiki_spider.py
==============

ETAPA 6 — Spider do Scrapy.

Este arquivo é executado como um script independente via
`scrapy runspider wiki_spider.py -a titulos="A,B,C" -o saida.json`.

Por que um processo separado, e não `CrawlerProcess` dentro do próprio
Streamlit?
--------------------------------------------------------------------
O Scrapy roda sobre o reactor do Twisted, que só pode ser iniciado UMA
vez por processo Python. O Streamlit mantém o mesmo processo vivo
entre as interações do usuário, então, se o usuário clicar em
"Executar Scrapy" mais de uma vez, a segunda chamada a
`CrawlerProcess().start()` falharia (o reactor já estaria rodando/
finalizado). Rodar o spider como um subprocesso via
`scrapy runspider` evita esse problema por completo: cada execução
tem seu próprio processo e seu próprio reactor, e o resultado é lido
de um arquivo JSON depois que o subprocesso termina.

Em um notebook do Google Colab a situação é parecida (o kernel também
é um processo de longa duração), mas lá normalmente não se quer abrir
um subprocesso `scrapy runspider`. Nesse caso a alternativa indicada
no enunciado é usar a biblioteca `crochet`, que permite rodar o
reactor do Twisted "em segundo plano" dentro do próprio processo do
notebook, de forma síncrona para quem chama. Um exemplo mínimo de uso
do crochet fica em `scrapy_colab_crochet_exemplo.py`.

Conceitos do Scrapy usados aqui (pedidos pelo enunciado):
- Spider: a classe `WikiSpider`, que define de onde começar e como
  processar cada página.
- Request: implicitamente criado pelo Scrapy para cada URL em
  `start_urls`.
- Response: o parâmetro `response` recebido em `parse`, já com o
  HTML baixado.
- parsing: o método `parse`, que usa a MESMA função de extração de
  `wiki_common.extrair_texto_do_html` usada pela solução com Requests
  + BeautifulSoup, garantindo resultados equivalentes entre as duas
  soluções (requisito da ETAPA 7).
- execução do spider: feita externamente via `scrapy runspider`.
"""

from __future__ import annotations

import os
import sys

import scrapy

# Garante que conseguimos importar wiki_common.py mesmo quando este
# arquivo é executado diretamente pelo comando `scrapy runspider`.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wiki_common import extrair_texto_do_html, montar_url, resolver_titulo, USER_AGENT  # noqa: E402


class WikiSpider(scrapy.Spider):
    name = "wiki_spider"

    custom_settings = {
        "USER_AGENT": USER_AGENT,
        "ROBOTSTXT_OBEY": True,
        "LOG_LEVEL": "ERROR",
        "CONCURRENT_REQUESTS": 5,
    }

    def __init__(self, titulos: str = "", *args, **kwargs):
        """
        `titulos` chega como uma string única (parâmetro `-a` do
        `scrapy runspider` só aceita strings), com os TÍTULOS DE
        ARTIGO já resolvidos (não os termos originais do usuário)
        separados por "||". A resolução termo -> título é feita
        ANTES de chamar o spider (em `scraping_scrapy.py`), usando a
        mesma função `resolver_titulo` da ETAPA 1 — assim garantimos
        que Requests+BeautifulSoup e Scrapy resolvam os termos da
        mesma forma.
        """
        super().__init__(*args, **kwargs)
        titulos_lista = [t for t in titulos.split("||") if t]
        self.titulo_por_url = {montar_url(t): t for t in titulos_lista}
        self.start_urls = list(self.titulo_por_url.keys())

    def parse(self, response: scrapy.http.Response):
        """
        ETAPA 6 — parsing da Response.

        Reaproveita `extrair_texto_do_html` (ETAPA 1) para que o
        critério de "o que é texto relevante do artigo" seja idêntico
        ao usado pela solução com BeautifulSoup.
        """
        titulo = self.titulo_por_url.get(response.url, response.url)
        try:
            texto = extrair_texto_do_html(response.text)
            yield {
                "url": response.url,
                "titulo": titulo,
                "ok": True,
                "texto": texto,
                "erro": None,
            }
        except Exception as exc:  # página sem conteúdo reconhecível, etc.
            yield {
                "url": response.url,
                "titulo": titulo,
                "ok": False,
                "texto": "",
                "erro": str(exc),
            }

    def errback(self, failure):
        """Trata falhas de rede/HTTP (404, timeout, DNS, etc.) por URL."""
        request = failure.request
        titulo = self.titulo_por_url.get(request.url, request.url)
        yield {
            "url": request.url,
            "titulo": titulo,
            "ok": False,
            "texto": "",
            "erro": str(failure.value),
        }

    def start_requests(self):
        for url in self.start_urls:
            yield scrapy.Request(url, callback=self.parse, errback=self.errback)
