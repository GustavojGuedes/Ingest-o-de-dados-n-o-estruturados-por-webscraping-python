# -*- coding: utf-8 -*-
"""
app.py
======

ETAPA 8 — Data App em Streamlit que reúne as duas soluções
(Requests+BeautifulSoup e Scrapy) em uma única interface.
ETAPA 9 — tratamento de erros de entrada e de scraping, com mensagens
claras para o usuário.

Sobre a "nuvem de palavras" mencionada no enunciado original:
--------------------------------------------------------------
O enunciado pede explicitamente, no fluxo dos 5 termos, a CONTAGEM de
ocorrências de uma palavra (item 3) — isso não é a mesma coisa que uma
nuvem de palavras (que é uma visualização das palavras mais frequentes
do texto todo). Uma coisa não substitui a outra: a contagem responde
"quantas vezes a palavra X aparece?", enquanto a nuvem mostra "quais
são as palavras mais frequentes, de forma visual?". Por isso a nuvem
de palavras foi incluída aqui como uma visualização ADICIONAL (seção
"Nuvem de palavras"), gerada a partir do mesmo texto já limpo da
ETAPA 4, e não como parte obrigatória do fluxo principal.

Execução:
    streamlit run app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wiki_common import TermoVazioError  # noqa: E402
from scraping_bs4 import executar_bs4, separar_termos  # noqa: E402
from scraping_scrapy import executar_scrapy  # noqa: E402
from text_processing import (  # noqa: E402
    carregar_stopwords_pt,
    processar_texto,
    contar_ocorrencias,
)

st.set_page_config(page_title="Wikipédia Scraper — BS4 vs Scrapy", layout="wide")

EXEMPLO_TERMOS = (
    "Universidade Federal do Rio Grande do Norte, Ciência de Dados, "
    "Aprendizado de Máquina, Engenharia de Software, Armazém de Dados"
)


# ----------------------------------------------------------------------
# Utilidades de interface
# ----------------------------------------------------------------------

def _validar_e_avisar_termos(texto_termos: str) -> list[str] | None:
    """ETAPA 9 — validação de entrada com mensagens claras."""
    try:
        termos = separar_termos(texto_termos)
    except TermoVazioError:
        st.error("Informe os 5 termos antes de executar (campo vazio).")
        return None
    except ValueError as exc:
        st.error(str(exc))
        return None

    if len(set(t.lower() for t in termos)) < len(termos):
        st.warning(
            "Há termos repetidos na lista — a busca será feita normalmente, "
            "mas os textos duplicados vão contar duas vezes na contagem final."
        )
    return termos


def _mostrar_resultados_bs4(resultado) -> None:
    for r in resultado.resultados:
        if r.ok:
            st.success(f"**{r.termo}** → *{r.pagina.titulo_resolvido}* "
                       f"({len(r.pagina.texto)} caracteres extraídos)")
            with st.expander(f"Ver trecho do texto — {r.pagina.titulo_resolvido}"):
                st.write(r.pagina.texto[:1000] + ("..." if len(r.pagina.texto) > 1000 else ""))
        else:
            st.error(f"**{r.termo}** → falhou: {r.erro}")


def _mostrar_resultados_scrapy(resultado) -> None:
    for r in resultado.resultados:
        if r.ok:
            st.success(f"**{r.termo}** → *{r.titulo}* "
                       f"({len(r.texto)} caracteres extraídos)")
            with st.expander(f"Ver trecho do texto — {r.titulo}"):
                st.write(r.texto[:1000] + ("..." if len(r.texto) > 1000 else ""))
        else:
            st.error(f"**{r.termo}** → falhou: {r.erro or 'sem título resolvido'}")


def _secao_nuvem_de_palavras(tokens: list[str], titulo: str) -> None:
    if not tokens:
        st.info("Sem texto processado suficiente para gerar a nuvem de palavras.")
        return
    try:
        from wordcloud import WordCloud
        import matplotlib.pyplot as plt

        nuvem = WordCloud(width=900, height=400, background_color="white").generate(
            " ".join(tokens)
        )
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.imshow(nuvem, interpolation="bilinear")
        ax.axis("off")
        ax.set_title(titulo)
        st.pyplot(fig)
    except ImportError:
        st.info(
            "Para ver a nuvem de palavras, instale a dependência opcional: "
            "`pip install wordcloud matplotlib`."
        )


# ----------------------------------------------------------------------
# Interface
# ----------------------------------------------------------------------

st.title("📚 Ingestão de dados não estruturados — Wikipédia")
st.caption(
    "Comparação entre Requests+BeautifulSoup e Scrapy para coletar e "
    "processar texto de 5 páginas da Wikipédia."
)

if "res_bs4" not in st.session_state:
    st.session_state.res_bs4 = None
if "res_scrapy" not in st.session_state:
    st.session_state.res_scrapy = None

col_bs4, col_scrapy = st.columns(2)

# ---------------------------- Requests + BeautifulSoup -----------------
with col_bs4:
    st.header("🔵 Requests + BeautifulSoup")
    termos_bs4 = st.text_input(
        "5 termos separados por vírgula", value=EXEMPLO_TERMOS, key="termos_bs4"
    )
    if st.button("Executar Requests + BeautifulSoup", type="primary"):
        termos = _validar_e_avisar_termos(termos_bs4)
        if termos:
            with st.spinner("Buscando as 5 páginas na Wikipédia..."):
                try:
                    st.session_state.res_bs4 = executar_bs4(termos_bs4)
                except Exception as exc:  # rede indisponível, etc. (ETAPA 9)
                    st.error(f"Erro inesperado durante o scraping: {exc}")
                    st.session_state.res_bs4 = None

    if st.session_state.res_bs4:
        resultado = st.session_state.res_bs4
        st.metric("Tempo de execução (BS4)", f"{resultado.tempo_segundos:.3f} s")
        _mostrar_resultados_bs4(resultado)

# --------------------------------- Scrapy -------------------------------
with col_scrapy:
    st.header("🟠 Scrapy")
    termos_scrapy = st.text_input(
        "5 termos separados por vírgula", value=EXEMPLO_TERMOS, key="termos_scrapy"
    )
    if st.button("Executar Scrapy", type="primary"):
        termos = _validar_e_avisar_termos(termos_scrapy)
        if termos:
            with st.spinner("Executando o spider do Scrapy (subprocesso)..."):
                try:
                    st.session_state.res_scrapy = executar_scrapy(termos)
                except TimeoutError as exc:
                    st.error(str(exc))
                    st.session_state.res_scrapy = None
                except Exception as exc:
                    st.error(
                        "Erro inesperado ao executar o Scrapy. Verifique se o pacote "
                        f"'scrapy' está instalado no ambiente. Detalhe: {exc}"
                    )
                    st.session_state.res_scrapy = None

    if st.session_state.res_scrapy:
        resultado = st.session_state.res_scrapy
        st.metric("Tempo de execução (Scrapy)", f"{resultado.tempo_segundos:.3f} s")
        _mostrar_resultados_scrapy(resultado)

st.divider()

# --------------------------- Processamento / contagem --------------------
st.header("🧹 Processamento de texto e contagem de ocorrências")

stopwords_pt = carregar_stopwords_pt()

col_proc_bs4, col_proc_scrapy = st.columns(2)

with col_proc_bs4:
    st.subheader("BeautifulSoup")
    if st.session_state.res_bs4 and st.session_state.res_bs4.texto_unificado:
        texto_unico_bs4 = st.session_state.res_bs4.texto_unificado
        tokens_bs4 = processar_texto(texto_unico_bs4, stopwords_pt)
        st.caption(f"{len(tokens_bs4)} tokens após remoção de stopwords.")
        palavra_bs4 = st.text_input("Palavra a pesquisar (BS4)", key="palavra_bs4")
        if palavra_bs4:
            try:
                qtd = contar_ocorrencias(tokens_bs4, palavra_bs4)
                st.success(f"A palavra **'{palavra_bs4}'** aparece **{qtd}** vez(es).")
            except ValueError as exc:
                st.error(str(exc))
        with st.expander("Nuvem de palavras (BeautifulSoup)"):
            _secao_nuvem_de_palavras(tokens_bs4, "BeautifulSoup")
    else:
        st.info("Execute a solução Requests + BeautifulSoup primeiro.")
        tokens_bs4 = []

with col_proc_scrapy:
    st.subheader("Scrapy")
    if st.session_state.res_scrapy and st.session_state.res_scrapy.texto_unificado:
        texto_unico_scrapy = st.session_state.res_scrapy.texto_unificado
        tokens_scrapy = processar_texto(texto_unico_scrapy, stopwords_pt)
        st.caption(f"{len(tokens_scrapy)} tokens após remoção de stopwords.")
        palavra_scrapy = st.text_input("Palavra a pesquisar (Scrapy)", key="palavra_scrapy")
        if palavra_scrapy:
            try:
                qtd = contar_ocorrencias(tokens_scrapy, palavra_scrapy)
                st.success(f"A palavra **'{palavra_scrapy}'** aparece **{qtd}** vez(es).")
            except ValueError as exc:
                st.error(str(exc))
        with st.expander("Nuvem de palavras (Scrapy)"):
            _secao_nuvem_de_palavras(tokens_scrapy, "Scrapy")
    else:
        st.info("Execute a solução Scrapy primeiro.")
        tokens_scrapy = []

st.divider()

# ------------------------------ Comparação -------------------------------
st.header("⏱️ Comparação de desempenho")

if st.session_state.res_bs4 and st.session_state.res_scrapy:
    t_bs4 = st.session_state.res_bs4.tempo_segundos
    t_scrapy = st.session_state.res_scrapy.tempo_segundos

    c1, c2, c3 = st.columns(3)
    c1.metric("Requests + BeautifulSoup", f"{t_bs4:.3f} s")
    c2.metric("Scrapy", f"{t_scrapy:.3f} s")
    mais_rapido = "Requests + BeautifulSoup" if t_bs4 < t_scrapy else "Scrapy"
    diferenca = abs(t_bs4 - t_scrapy)
    c3.metric("Mais rápida", mais_rapido, delta=f"{diferenca:.3f} s")

    st.bar_chart(
        {"Tempo (s)": {"Requests+BS4": t_bs4, "Scrapy": t_scrapy}}
    )

    ok_bs4 = {r.termo for r in st.session_state.res_bs4.resultados if r.ok}
    ok_scrapy = {r.termo for r in st.session_state.res_scrapy.resultados if r.ok}
    if ok_bs4 == ok_scrapy:
        st.success(
            "As duas soluções encontraram e processaram com sucesso os "
            "mesmos termos — resultados equivalentes."
        )
    else:
        st.warning(
            "As soluções tiveram sucesso em conjuntos diferentes de termos "
            f"(BS4: {sorted(ok_bs4)} | Scrapy: {sorted(ok_scrapy)}). "
            "Isso costuma indicar instabilidade de rede pontual em uma das execuções."
        )
else:
    st.info("Execute as duas soluções acima para ver a comparação de tempos.")
