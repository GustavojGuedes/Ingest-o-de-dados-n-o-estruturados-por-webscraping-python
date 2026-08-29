# -*- coding: utf-8 -*-
"""
scrapy_colab_crochet_exemplo.py
================================

Este arquivo NÃO é usado pelo Data App (que roda localmente/via
`streamlit run` e usa `scraping_scrapy.py`, baseado em subprocesso).

Ele existe apenas para atender ao requisito do enunciado:
"Se for utilizada execução no Google Colab, utilizar Crochet para
desacoplar o runner do Scrapy do runner do Colab."

Contexto do problema
---------------------
O Scrapy depende do reactor do Twisted, que só pode ser iniciado uma
vez por processo. O Google Colab roda cada notebook em um único
processo/kernel de longa duração, então uma chamada direta a
`CrawlerProcess().start()` em uma célula:
- funciona na primeira vez;
- trava ou lança erro ("ReactorNotRestartable") se o usuário tentar
  rodar a célula de novo.

A biblioteca `crochet` resolve isso rodando o reactor do Twisted em
uma thread de background, controlada pelo próprio crochet, e expõe um
decorador `@crochet.wait_for(timeout=...)` que transforma uma função
baseada em Deferred (assíncrona) em uma chamada síncrona comum — ou
seja, dá pra chamar a função várias vezes, em células diferentes, sem
reiniciar o reactor.

Exemplo mínimo (rodar em uma célula do Colab, após `!pip install
scrapy crochet`):

    import crochet
    crochet.setup()  # inicia o reactor em background, uma única vez

    from scrapy.crawler import CrawlerRunner
    from scrapy.utils.log import configure_logging
    import sys, os

    sys.path.insert(0, "/content/wikiscraper/src")  # ajuste o caminho
    from wiki_spider import WikiSpider

    configure_logging({"LOG_LEVEL": "ERROR"})
    runner = CrawlerRunner()

    resultados = []

    def coletar_item(item, response, spider):
        resultados.append(item)

    @crochet.wait_for(timeout=60)
    def rodar_spider_no_colab(titulos_str):
        from scrapy import signals
        resultados.clear()
        d = runner.crawl(WikiSpider, titulos=titulos_str)

        def conectar_sinal(crawler):
            crawler.signals.connect(coletar_item, signal=signals.item_scraped)

        # runner.crawl já criou o crawler; conectamos o sinal nele:
        for crawler in runner.crawlers:
            crawler.signals.connect(coletar_item, signal=signals.item_scraped)
        return d

    # Uso (pode ser chamado em células/execuções diferentes):
    import time
    inicio = time.perf_counter()
    rodar_spider_no_colab("Ciência de dados||Big data||Python (linguagem de programação)")
    tempo = time.perf_counter() - inicio
    print(f"{len(resultados)} páginas coletadas em {tempo:.2f}s")
    for item in resultados:
        print(item["titulo"], "->", len(item["texto"]), "caracteres")

Por que o Data App não usa essa abordagem
------------------------------------------
O Data App deste trabalho roda como aplicação Streamlit standalone
(não em notebook), então o problema do "reactor que só inicia uma
vez" é resolvido de forma mais simples e isolada rodando
`scrapy runspider` em um subprocesso a cada execução (ver
`scraping_scrapy.py`). O Crochet só é necessário quando o Scrapy
precisa rodar DENTRO do mesmo processo/kernel que já existe e que não
pode ser reiniciado — o caso clássico do Google Colab/Jupyter.
"""
