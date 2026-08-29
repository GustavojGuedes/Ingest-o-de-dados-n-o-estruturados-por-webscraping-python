# -*- coding: utf-8 -*-
"""
text_processing.py
===================

ETAPA 4 do trabalho: processamento textual sobre a string unificada
gerada a partir das 5 páginas da Wikipédia.

Passos implementados:
1. tokenização (separar o texto em palavras);
2. normalização (minúsculas, remoção de pontuação/caracteres especiais);
3. remoção de stopwords em português;
4. contagem de ocorrências de uma palavra, comparando TOKENS INTEIROS
   (e não com "in"/substring), o que evita o erro clássico de contar
   "dado" dentro de "dados" ou "estado" incorretamente.
"""

from __future__ import annotations

import re
import unicodedata
from typing import List, Set

# --------------------------------------------------------------------
# Stopwords em português.
#
# Tentamos usar o NLTK (lista maior e revisada). Caso o pacote não
# esteja instalado ou o download dos dados não seja possível (ex.:
# ambiente sem internet no momento da execução), usamos uma lista de
# fallback com as stopwords mais comuns do português, para que a
# aplicação nunca quebre por causa disso.
# --------------------------------------------------------------------

_STOPWORDS_FALLBACK: Set[str] = {
    "a", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo",
    "as", "até", "com", "como", "da", "das", "de", "dela", "delas", "dele",
    "deles", "depois", "do", "dos", "e", "ela", "elas", "ele", "eles",
    "em", "entre", "era", "eram", "essa", "essas", "esse", "esses", "esta",
    "estas", "este", "estes", "eu", "foi", "foram", "há", "isso", "isto",
    "já", "lhe", "lhes", "mais", "mas", "me", "mesmo", "meu", "meus",
    "minha", "minhas", "muito", "na", "não", "nas", "nem", "no", "nos",
    "nossa", "nossas", "nosso", "nossos", "num", "numa", "o", "os", "ou",
    "para", "pela", "pelas", "pelo", "pelos", "por", "qual", "quando",
    "que", "quem", "se", "seu", "seus", "só", "sua", "suas", "também",
    "te", "tu", "tua", "tuas", "um", "uma", "você", "vocês", "à", "às",
    "é", "sobre", "sem", "ser", "está", "estão", "isso", "outro", "outros",
    "outra", "outras", "seja", "sendo", "tendo", "tem", "têm", "ter",
    "assim", "cada", "essa", "onde", "cujo", "cuja",
}


def carregar_stopwords_pt() -> Set[str]:
    """Retorna o conjunto de stopwords em português a ser usado."""
    try:
        import nltk
        from nltk.corpus import stopwords

        try:
            return set(stopwords.words("portuguese"))
        except LookupError:
            nltk.download("stopwords", quiet=True)
            return set(stopwords.words("portuguese"))
    except Exception:
        # nltk não instalado, sem internet para baixar o corpus, etc.
        return set(_STOPWORDS_FALLBACK)


def normalizar_texto(texto: str) -> str:
    """
    ETAPA 4 — normalização básica:
    - converte para minúsculas;
    - unifica a codificação Unicode (NFC), garantindo que acentos
      sejam sempre representados da mesma forma;
    - colapsa espaços/quebras de linha repetidos.
    """
    texto = unicodedata.normalize("NFC", texto)
    texto = texto.lower()
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def tokenizar(texto: str) -> List[str]:
    """
    Separa o texto normalizado em tokens (palavras), descartando
    pontuação, números isolados e demais caracteres não alfabéticos.

    `\\w` no Python 3 já reconhece letras acentuadas (á, ç, ã, ...) por
    padrão (re.UNICODE), então não é necessário nenhum tratamento extra
    para lidar com acentuação nas palavras.
    """
    return re.findall(r"[^\W\d_]+", texto, flags=re.UNICODE)


def remover_stopwords(tokens: List[str], stopwords: Set[str]) -> List[str]:
    """ETAPA 4 — remove as stopwords da lista de tokens."""
    return [t for t in tokens if t not in stopwords]


def processar_texto(texto_bruto: str, stopwords: Set[str] | None = None) -> List[str]:
    """
    Pipeline completo da ETAPA 4:
    texto bruto -> normalizado -> tokenizado -> sem stopwords.

    Retorna a lista final de tokens "limpos", que é o que será usado
    para a contagem de ocorrências e para a nuvem de palavras.
    """
    stopwords = stopwords if stopwords is not None else carregar_stopwords_pt()
    texto_normalizado = normalizar_texto(texto_bruto)
    tokens = tokenizar(texto_normalizado)
    return remover_stopwords(tokens, stopwords)


def contar_ocorrencias(tokens_processados: List[str], palavra: str) -> int:
    """
    Conta quantas vezes `palavra` aparece em `tokens_processados`.

    A comparação é feita por TOKEN INTEIRO (após a mesma normalização
    aplicada ao texto), e não por substring — isso garante que buscar
    "dado" não conte ocorrências de "dados", "cuidado" etc., atendendo
    ao requisito explícito da ETAPA 4.
    """
    palavra_normalizada = normalizar_texto(palavra)
    palavras_da_busca = tokenizar(palavra_normalizada)
    if len(palavras_da_busca) != 1:
        raise ValueError(
            "Informe uma única palavra (sem espaços ou pontuação) para a busca."
        )
    alvo = palavras_da_busca[0]
    return sum(1 for t in tokens_processados if t == alvo)
