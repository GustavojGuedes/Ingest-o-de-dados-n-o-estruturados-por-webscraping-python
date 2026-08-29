# -*- coding: utf-8 -*-
"""
scraping_bs4.py
================

Solução 1: Requests + BeautifulSoup.

ETAPA 2 — testar com UMA página (função `buscar_uma_pagina`).
ETAPA 3 — estender para CINCO termos, com parsing/validação da entrada
           (função `separar_termos` + `buscar_varias_paginas`).
ETAPA 5 — medir o tempo de execução (dentro de `executar_bs4`).

O fluxo é: termo -> URL -> requisição HTTP -> HTML -> BeautifulSoup -> texto.
Toda a parte de URL/HTML/extração vem de `wiki_common.py` (ETAPA 1),
para que a lógica de extração seja idêntica à usada pelo Scrapy.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List

from wiki_common import (
    PaginaWikipedia,
    obter_pagina,
    criar_sessao_http,
    PaginaNaoEncontradaError,
    ErroDeConexaoError,
    RespostaInvalidaError,
    TermoVazioError,
)


@dataclass
class ResultadoBusca:
    termo: str
    ok: bool
    pagina: PaginaWikipedia | None = None
    erro: str | None = None


@dataclass
class ResultadoExecucaoBS4:
    resultados: List[ResultadoBusca] = field(default_factory=list)
    tempo_segundos: float = 0.0

    @property
    def paginas_ok(self) -> List[PaginaWikipedia]:
        return [r.pagina for r in self.resultados if r.ok and r.pagina]

    @property
    def texto_unificado(self) -> str:
        """ETAPA 3 — junta todos os textos extraídos em uma única string."""
        return "\n\n".join(p.texto for p in self.paginas_ok)


def separar_termos(texto_bruto: str) -> List[str]:
    """
    ETAPA 3 — separa a string "termo1, termo2, ..." em uma lista de
    5 termos, tratando espaços extras e validando a quantidade.

    Regras de validação (ETAPA 9):
    - a entrada não pode ser vazia;
    - deve haver exatamente 5 termos não vazios após o split por vírgula;
    - espaços no início/fim de cada termo são removidos;
    - termos repetidos são permitidos, mas o chamador pode avisar o usuário.
    """
    if not texto_bruto or not texto_bruto.strip():
        raise TermoVazioError("Nenhum termo foi informado.")

    brutos = texto_bruto.split(",")
    termos = [t.strip() for t in brutos]
    termos = [t for t in termos if t]  # remove vazios (ex.: vírgula dupla)

    if len(termos) != 5:
        raise ValueError(
            f"É necessário informar exatamente 5 termos separados por vírgula "
            f"(foram encontrados {len(termos)})."
        )
    return termos


def buscar_uma_pagina(termo: str) -> PaginaWikipedia:
    """ETAPA 2 — busca de uma única página, usada para validar o fluxo básico."""
    sessao = criar_sessao_http()
    return obter_pagina(termo, sessao)


def buscar_varias_paginas(termos: List[str]) -> List[ResultadoBusca]:
    """
    ETAPA 3 — repete a busca da ETAPA 2 para os 5 termos, capturando
    erros individualmente (um termo com problema não deve derrubar os
    outros 4).
    """
    sessao = criar_sessao_http()
    resultados: List[ResultadoBusca] = []
    for termo in termos:
        try:
            pagina = obter_pagina(termo, sessao)
            resultados.append(ResultadoBusca(termo=termo, ok=True, pagina=pagina))
        except (
            TermoVazioError,
            PaginaNaoEncontradaError,
            ErroDeConexaoError,
            RespostaInvalidaError,
        ) as exc:
            resultados.append(ResultadoBusca(termo=termo, ok=False, erro=str(exc)))
    return resultados


def executar_bs4(texto_termos: str) -> ResultadoExecucaoBS4:
    """
    Função de alto nível chamada pelo Data App.

    ETAPA 5 — o cronômetro é iniciado imediatamente antes do primeiro
    acesso de rede e parado imediatamente após a última página ser
    processada, para medir apenas o custo do scraping (sem contar o
    tempo de leitura da entrada do usuário, por exemplo).
    """
    termos = separar_termos(texto_termos)

    inicio = time.perf_counter()
    resultados = buscar_varias_paginas(termos)
    fim = time.perf_counter()

    return ResultadoExecucaoBS4(resultados=resultados, tempo_segundos=fim - inicio)


if __name__ == "__main__":
    # Pequeno teste manual de linha de comando (ETAPA 2 / ETAPA 3).
    exemplo = (
        "Universidade Federal do Rio Grande do Norte, Ciência de Dados, "
        "Aprendizado de Máquina, Engenharia de Software, Armazém de Dados"
    )
    resultado = executar_bs4(exemplo)
    print(f"Tempo total (Requests+BeautifulSoup): {resultado.tempo_segundos:.3f}s")
    for r in resultado.resultados:
        status = "OK" if r.ok else f"ERRO: {r.erro}"
        print(f" - {r.termo}: {status}")
