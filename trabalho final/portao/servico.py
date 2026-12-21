# -*- coding: utf-8 -*-
"""O serviço recomendado, como o portão de performance o mede.

Um chamado: preprocess_numba + MLP retreinada em ONNX Runtime int8, 2 threads.
Em produção o lote dinâmico de 2 junta dois chamados (servidor_m3.py); aqui o
portão mede o custo de um chamado, que é o que o código de um PR muda.
"""
import os

import numpy as np

import tartaruga

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELO = os.path.join(RAIZ, "artefatos", "numba_int8.onnx")
THREADS = 2

preprocess = tartaruga.preprocess_numba      # o teste troca isto para simular um PR ruim
_sessao = None


def sessao():
    global _sessao
    if _sessao is None:
        _sessao = tartaruga.sessao_onnx(MODELO, threads=THREADS)
    return _sessao


def responder(texto):
    x = preprocess(texto)[None, :]
    return int(sessao().run(None, {"entrada": x})[0].argmax(1)[0])


def prever(textos, lote=2):
    X = np.stack([preprocess(t) for t in textos])
    return np.concatenate([sessao().run(None, {"entrada": X[i:i + lote]})[0].argmax(1)
                           for i in range(0, len(X), lote)])


def artefato_mb():
    return os.path.getsize(MODELO) / 1e6
