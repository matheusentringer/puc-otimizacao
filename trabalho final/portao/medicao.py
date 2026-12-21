# -*- coding: utf-8 -*-
"""A medição do portão: a mesma no notebook (estudo do ruído) e no pytest."""
import csv
import json
import os
import statistics

import numpy as np
import psutil

import tartaruga
from portao import servico

PASTA = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(PASTA, "config.json")


def config():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def _prender(cpus):
    """Prende o processo às CPUs da réplica, se esta máquina as tiver."""
    proc = psutil.Process()
    antes = proc.cpu_affinity()
    if cpus and max(cpus) < psutil.cpu_count():
        proc.cpu_affinity(cpus)
    return proc, antes


def medir_latencia(n, aquecimento, cpus=None, textos=None):
    """p95 e vazão serial de um chamado, nos chamados de teste em rodízio."""
    textos = textos or tartaruga.gerar_tickets()[0][tartaruga.N_TREINO:]
    proc, antes = _prender(cpus)
    try:
        amostras = tartaruga.medir(servico.responder, n=n, aquecimento=aquecimento, entradas=textos)
    finally:
        proc.cpu_affinity(antes)
    return {"p95_ms": float(np.percentile(amostras, 95)),
            "throughput_req_s": 1000 / statistics.median(amostras), "amostras": amostras}


def medir_qualidade(caminho_predicoes):
    """Pior caso do IC da queda de F1 contra a referência fp32 gravada em predicoes.csv."""
    with open(caminho_predicoes, newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    y = np.array([int(l["y"]) for l in linhas])
    ref = np.array([int(l["pred_ref"]) for l in linhas])
    textos, rotulos = tartaruga.gerar_tickets(tartaruga.N_VERIFICACAO, tartaruga.SEED + 1)
    assert np.array_equal(np.array(rotulos), y), "conjunto de verificação diferente do gravado"
    v = tartaruga.veredito_qualidade(y, ref, servico.prever(textos), imprimir=False)
    return max(0.0, v["ic_sup_pp"])
