# -*- coding: utf-8 -*-
"""Memória do processo com UMA variante carregada, num processo novo.

O coleta.memoria_processo_mb() mede o processo inteiro; para comparar variantes,
cada uma roda num processo próprio (recomendação do próprio coleta.py). As
mesmas bibliotecas são importadas em todas, para que a diferença seja o modelo.

Uso: python medir_memoria.py torch|ort caminho_do_artefato
Imprime uma linha JSON: rss antes de carregar, rss depois de carregar e
inferir, e o pico do processo.
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import onnxruntime  # noqa: F401  (mesmas bibliotecas em todas as variantes)
import torch

import tartaruga  # noqa: F401  (classes do modelo para o torch.load)
import variantes_m2
from coleta import memoria_processo_mb

tipo, caminho = sys.argv[1], sys.argv[2]
torch.set_num_threads(2)
x = np.zeros((1, tartaruga.HASH_DIM), dtype=np.float32)
antes = memoria_processo_mb()
if tipo == "torch":
    torch.backends.quantized.engine = variantes_m2.MOTOR_QUANTIZACAO
    modelo = torch.load(caminho, weights_only=False).eval()
    with torch.no_grad():
        modelo(torch.from_numpy(x))
else:
    sessao = tartaruga.sessao_onnx(caminho, threads=2)
    sessao.run(None, {"entrada": x})
depois = memoria_processo_mb()
print(json.dumps({"rss_antes_mb": antes["rss_mb"], "rss_depois_mb": depois["rss_mb"],
                  "pico_mb": depois["pico_mb"]}))
