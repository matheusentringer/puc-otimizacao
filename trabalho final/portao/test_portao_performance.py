# -*- coding: utf-8 -*-
"""Portão de performance (Aula 6, seção 2.4). Rode na raiz da entrega:

    python -m pytest portao -q

Reprova se a medição viola o contrato ou piora além da tolerância frente à
mediana das últimas aprovadas (portao/historico.json). A tolerância e o n
saem do estudo de ruído do notebook (portao/config.json).

PORTAO_REGRESSAO=lista|rapido injeta um PR ruim, para ver o portão reprovar.
PORTAO_ATUALIZAR=0 não grava a medição aprovada no histórico.
"""
import json
import os
import statistics
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import numpy as np  # noqa: E402

import tartaruga  # noqa: E402
from portao import medicao, servico  # noqa: E402

HISTORICO = os.path.join(medicao.PASTA, "historico.json")
ULTIMA = os.path.join(medicao.PASTA, "ultima_execucao.json")


def _limpar_com_lista(texto):
    t = tartaruga._RE_ESPACO.sub(" ", tartaruga._RE_SIMBOLO.sub(" ", texto.lower())).strip()
    return " ".join([p for p in t.split(" ") if p not in tartaruga.STOPWORDS])   # lista, não set


def preprocess_numba_regredido(texto):
    """O PR da Aula 6: troca o frozenset de stopwords pela lista. Mesma saída."""
    bts = np.frombuffer(_limpar_com_lista(texto).encode(), dtype=np.uint8)
    vet = tartaruga._kernel_numba()(bts, tartaruga.HASH_DIM)
    nrm = np.linalg.norm(vet)
    if nrm > 0:
        vet /= nrm
    return vet.astype(np.float32)


REGRESSOES = {"lista": preprocess_numba_regredido,           # mais lento, mesma saída
              "rapido": tartaruga.preprocess_rapido}           # rápido, mas não é o do treino


def test_portao_de_performance():
    cfg = medicao.config()
    regressao = os.environ.get("PORTAO_REGRESSAO")
    if regressao:
        servico.preprocess = REGRESSOES[regressao]
    lat = medicao.medir_latencia(cfg["n"], cfg["aquecimento"], cfg["cpus"])
    medido = {"p95_ms": lat["p95_ms"], "throughput_req_s": lat["throughput_req_s"],
              "artefato_mb": servico.artefato_mb(),
              "queda_f1_pp": medicao.medir_qualidade(os.path.join(RAIZ, "predicoes.csv"))}
    historico = json.load(open(HISTORICO, encoding="utf-8")) if os.path.exists(HISTORICO) else []
    janela = historico[-cfg["janela"]:]
    referencia = ({k: statistics.median(h[k] for h in janela) for k in ("p95_ms", "throughput_req_s")}
                  if janela else None)
    aprovado, falhas = tartaruga.portao_performance(medido, referencia, cfg["tolerancia_pct"])
    with open(ULTIMA, "w", encoding="utf-8") as f:
        json.dump({"regressao": regressao, "medido": medido, "referencia": referencia,
                   "tolerancia_pct": cfg["tolerancia_pct"], "aprovado": aprovado, "falhas": falhas},
                  f, ensure_ascii=False, indent=1)
    assert aprovado, "\n".join(falhas)
    if os.environ.get("PORTAO_ATUALIZAR", "1") == "1":
        with open(HISTORICO, "w", encoding="utf-8") as f:
            json.dump((historico + [{k: medido[k] for k in ("p95_ms", "throughput_req_s")}])[-cfg["janela"]:], f)
