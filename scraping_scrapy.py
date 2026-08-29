# -*- coding: utf-8 -*-
"""
scraping_scrapy.py
===================

Solução 2: Scrapy.

ETAPA 6 — orquestra a execução do spider `wiki_spider.py` (resolve os
5 termos em títulos reais da Wikipédia, chama `scrapy runspider` como
subprocesso e lê o resultado).
ETAPA 7 — mede o tempo de execução com a MESMA metodologia usada na
solução Requests+BeautifulSoup (início antes do primeiro acesso à
rede, fim após o último resultado ser lido), permitindo comparação
direta entre as duas soluções.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from wiki_common import (
    criar_sessao_http,
    resolver_titulo,
    PaginaNaoEncontradaError,
    ErroDeConexaoError,
    RespostaInvalidaError,
    TermoVazioError,
)

SRC_DIR = Path(__file__).resolve().parent
SPIDER_PATH = SRC_DIR / "wiki_spider.py"


@dataclass
class ResultadoBuscaScrapy:
    termo: str
    ok: bool
    titulo: str | None = None
    url: str | None = None
    texto: str | None = None
    erro: str | None = None


@dataclass
class ResultadoExecucaoScrapy:
    resultados: List[ResultadoBuscaScrapy] = field(default_factory=list)
    tempo_segundos: float = 0.0

    @property
    def texto_unificado(self) -> str:
        return "\n\n".join(r.texto for r in self.resultados if r.ok and r.texto)


def _resolver_titulos(termos: List[str]) -> List[ResultadoBuscaScrapy]:
    """
    Resolve cada termo em um título real de artigo ANTES de acionar o
    spider (reaproveita a ETAPA 1, para que Requests+BS4 e Scrapy
    concordem sobre qual artigo corresponde a cada termo).
    """
    sessao = criar_sessao_http()
    resultados = []
    for termo in termos:
        try:
            titulo = resolver_titulo(termo, sessao)
            resultados.append(ResultadoBuscaScrapy(termo=termo, ok=True, titulo=titulo))
        except (
            TermoVazioError,
            PaginaNaoEncontradaError,
            ErroDeConexaoError,
            RespostaInvalidaError,
        ) as exc:
            resultados.append(ResultadoBuscaScrapy(termo=termo, ok=False, erro=str(exc)))
    return resultados


def _rodar_spider(titulos: List[str], arquivo_saida: Path, timeout_s: int = 60) -> None:
    """
    Executa `scrapy runspider` como subprocesso.

    Ver a docstring de `wiki_spider.py` para a justificativa de rodar
    como subprocesso (limitação do reactor do Twisted ao reusar o
    mesmo processo Python entre várias execuções no Streamlit).
    """
    if arquivo_saida.exists():
        arquivo_saida.unlink()

    argumento_titulos = "||".join(titulos)
    comando = [
        sys.executable,
        "-m",
        "scrapy",
        "runspider",
        str(SPIDER_PATH),
        "-a",
        f"titulos={argumento_titulos}",
        "-o",
        str(arquivo_saida),
        "--nolog",
    ]
    try:
        subprocess.run(
            comando,
            cwd=str(SRC_DIR),
            timeout=timeout_s,
            capture_output=True,
            text=True,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(
            f"O spider do Scrapy não terminou em {timeout_s}s: {exc}"
        ) from exc


def executar_scrapy(termos: List[str], timeout_s: int = 60) -> ResultadoExecucaoScrapy:
    """
    Função de alto nível chamada pelo Data App.

    ETAPA 7 — cronômetro cobrindo: resolução dos títulos + execução do
    spider + leitura do arquivo de resultado, ou seja, o mesmo "custo
    de scraping ponta a ponta" medido na solução com BeautifulSoup.
    """
    inicio = time.perf_counter()

    resolvidos = _resolver_titulos(termos)
    titulos_ok = [r.titulo for r in resolvidos if r.ok]

    itens_por_titulo = {}
    if titulos_ok:
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp) / "saida.json"
            _rodar_spider(titulos_ok, saida)
            if saida.exists():
                with open(saida, "r", encoding="utf-8") as f:
                    conteudo = f.read().strip()
                itens = json.loads(conteudo) if conteudo else []
                for item in itens:
                    itens_por_titulo[item["titulo"]] = item

    resultados_finais: List[ResultadoBuscaScrapy] = []
    for r in resolvidos:
        if not r.ok:
            resultados_finais.append(r)
            continue
        item = itens_por_titulo.get(r.titulo)
        if item is None:
            resultados_finais.append(
                ResultadoBuscaScrapy(
                    termo=r.termo,
                    ok=False,
                    titulo=r.titulo,
                    erro="O spider não retornou resultado para este título "
                    "(possível falha de rede durante o crawl).",
                )
            )
        elif not item.get("ok"):
            resultados_finais.append(
                ResultadoBuscaScrapy(
                    termo=r.termo, ok=False, titulo=r.titulo, erro=item.get("erro")
                )
            )
        else:
            resultados_finais.append(
                ResultadoBuscaScrapy(
                    termo=r.termo,
                    ok=True,
                    titulo=r.titulo,
                    url=item.get("url"),
                    texto=item.get("texto"),
                )
            )

    fim = time.perf_counter()
    return ResultadoExecucaoScrapy(resultados=resultados_finais, tempo_segundos=fim - inicio)


if __name__ == "__main__":
    exemplo = [
        "Universidade Federal do Rio Grande do Norte",
        "Ciência de Dados",
        "Aprendizado de Máquina",
        "Engenharia de Software",
        "Armazém de Dados",
    ]
    resultado = executar_scrapy(exemplo)
    print(f"Tempo total (Scrapy): {resultado.tempo_segundos:.3f}s")
    for r in resultado.resultados:
        status = "OK" if r.ok else f"ERRO: {r.erro}"
        print(f" - {r.termo} -> {r.titulo}: {status}")
