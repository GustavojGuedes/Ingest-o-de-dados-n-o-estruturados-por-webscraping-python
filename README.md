# Ingestão de dados não estruturados (texto) por webscraping — Wikipédia

Trabalho acadêmico de webscraping comparando **Requests + BeautifulSoup**
e **Scrapy** para coletar e processar conteúdo de 5 páginas da
Wikipédia em português, com um Data App em **Streamlit**.

## Estrutura de arquivos

```
wikiscraper/
├── requirements.txt
├── README.md
└── src/
    ├── wiki_common.py                    # ETAPA 1: termo -> URL, download, extração de texto
    ├── scraping_bs4.py                   # ETAPA 2, 3 e 5: Requests+BS4, 5 páginas, tempo
    ├── text_processing.py                # ETAPA 4: stopwords, normalização, contagem
    ├── wiki_spider.py                    # ETAPA 6: Spider do Scrapy
    ├── scraping_scrapy.py                # ETAPA 6/7: orquestra o spider e mede o tempo
    ├── scrapy_colab_crochet_exemplo.py   # Exemplo de uso do Crochet no Google Colab
    └── app.py                            # ETAPA 8/9: Data App em Streamlit
```

## Como cada parte funciona

### ETAPA 1 — `wiki_common.py`
- `resolver_titulo(termo)`: usa a API `opensearch` da própria
  Wikipédia para encontrar o título oficial do artigo mais parecido
  com o termo digitado (resolve acentuação, maiúsculas/minúsculas,
  pequenas variações de grafia).
- `montar_url(titulo)`: monta a URL `https://pt.wikipedia.org/wiki/<Titulo>`.
- `baixar_html(url)`: faz o `GET` com `requests`, tratando timeout,
  erro de conexão e status HTTP diferente de 200.
- `extrair_texto_do_html(html)`: usa `BeautifulSoup` para localizar
  `<div id="mw-content-text">` e extrair só os parágrafos `<p>` do
  corpo do artigo, removendo tabelas, infoboxes, notas de rodapé e
  links de edição.

Esse módulo é usado tanto pela solução com `requests` quanto pelo
spider do Scrapy, garantindo que as duas extraiam texto da mesma forma.

### ETAPA 2 e 3 — `scraping_bs4.py`
- `buscar_uma_pagina(termo)`: fluxo completo para 1 termo (usado para
  validar a lógica antes de escalar para 5).
- `separar_termos(texto)`: separa "termo1, termo2, ..." em uma lista,
  removendo espaços extras e validando que há exatamente 5 termos.
- `buscar_varias_paginas(termos)`: repete a busca para os 5 termos,
  isolando erros por termo (um termo com problema não interrompe os
  demais).

### ETAPA 4 — `text_processing.py`
- `normalizar_texto`: minúsculas + normalização Unicode (NFC).
- `tokenizar`: separa em palavras usando regex, já compatível com
  acentuação (`\w` no Python 3 é Unicode-aware).
- `carregar_stopwords_pt`: tenta usar o corpus do `nltk`; se não
  estiver disponível, usa uma lista de fallback embutida.
- `contar_ocorrencias`: compara **tokens inteiros**, não substrings —
  por isso buscar "dado" não conta ocorrências de "dados" ou "cuidado".

### ETAPA 5 — medição de tempo (Requests+BS4)
Feita dentro de `executar_bs4()`, em `scraping_bs4.py`, com
`time.perf_counter()` cercando exatamente a busca das 5 páginas.

### ETAPA 6 — `wiki_spider.py` + `scraping_scrapy.py`
- `wiki_spider.py` define a `WikiSpider` (Spider, Request implícito,
  `parse` como parsing da Response), reaproveitando
  `extrair_texto_do_html` da ETAPA 1.
- `scraping_scrapy.py` resolve os termos em títulos (mesma função da
  ETAPA 1), depois executa `scrapy runspider wiki_spider.py` **como
  subprocesso** e lê o resultado de um arquivo JSON temporário.

**Por que subprocesso, e não `CrawlerProcess` direto?** O reactor do
Twisted (usado pelo Scrapy) só pode iniciar uma vez por processo
Python. Como o Streamlit mantém o mesmo processo vivo entre cliques do
usuário, uma segunda chamada direta ao Scrapy no mesmo processo
falharia. Rodar via `scrapy runspider` em subprocesso evita esse
problema — cada execução tem seu próprio processo/reactor.

Se o trabalho for adaptado para rodar em **Google Colab** (um único
processo/kernel de longa duração, sem opção prática de subprocesso
interativo), a alternativa é usar **Crochet** para rodar o reactor do
Twisted em uma thread de background, permitindo chamar o spider várias
vezes de células diferentes sem reiniciar o processo. Um exemplo
comentado está em `scrapy_colab_crochet_exemplo.py`.

### ETAPA 7 — comparação
`executar_scrapy()` mede o tempo com a mesma metodologia da ETAPA 5.
O Data App (ETAPA 8) mostra os dois tempos lado a lado e verifica se
os dois métodos tiveram sucesso nos mesmos termos.

### ETAPA 8/9 — `app.py` (Data App)
Interface Streamlit dividida em 4 blocos visuais:
1. **Requests + BeautifulSoup** — input dos 5 termos, botão de
   execução, tempo e resultados por termo.
2. **Scrapy** — mesma estrutura, usando o spider.
3. **Processamento / contagem** — remove stopwords, permite buscar uma
   palavra e mostra quantas vezes ela aparece (separadamente para cada
   solução), além de uma **nuvem de palavras** opcional por método.
4. **Comparação de desempenho** — gráfico de barras com os dois
   tempos e verificação de que os dois métodos concordam nos termos
   processados com sucesso.

Tratamento de erros (ETAPA 9): entrada vazia, número de termos
diferente de 5, espaços extras, termo sem página correspondente, erro
de conexão/timeout, resposta HTTP inválida, palavra de busca vazia ou
com mais de uma palavra — todos exibidos como mensagens claras
(`st.error` / `st.warning`) na interface.

### Sobre a "nuvem de palavras"
O enunciado original menciona uma nuvem de palavras, mas o requisito
numerado da lista de 5 termos pede **contagem de ocorrências de uma
palavra específica**, que é uma funcionalidade diferente (responde
"quantas vezes aparece X?", não "quais são as palavras mais
frequentes?"). Por isso a contagem foi implementada como item
obrigatório do fluxo principal, e a nuvem de palavras foi incluída
como visualização **adicional** (dentro de um `expander` opcional em
cada coluna de processamento), usando a biblioteca `wordcloud` sobre o
mesmo texto já limpo da ETAPA 4.

## Como executar

```bash
cd wikiscraper
python -m venv .venv && source .venv/bin/activate   # opcional
pip install -r requirements.txt

# (opcional) baixar as stopwords do NLTK antecipadamente:
python -c "import nltk; nltk.download('stopwords')"

cd src
streamlit run app.py
```

Testes isolados de cada etapa, fora do Streamlit:

```bash
cd src
python scraping_bs4.py      # ETAPA 2/3/5 isoladas
python scraping_scrapy.py   # ETAPA 6/7 isoladas
```

## Limitações conhecidas
- Requer conexão com a internet (acesso à Wikipédia) para funcionar —
  sem rede, todas as chamadas retornam erros tratados (mensagens
  claras na interface), mas nenhum texto é coletado.
- `scrapy runspider` precisa do executável `scrapy` disponível no
  mesmo ambiente Python usado para rodar o Streamlit.
