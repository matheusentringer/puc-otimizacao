# -*- coding: utf-8 -*-
"""Variantes do modelo do Trabalho 02 (Aulas 3 e 4), num módulo à parte para
que o notebook e o medir_memoria.py (processo novo) usem o mesmo código."""
import copy

import numpy as np
import torch
import torch.nn as nn
from torch.ao import quantization as tq

# Esta instalação do PyTorch (Windows, CPU) só traz o motor de quantização
# oneDNN; o x86/fbgemm da Aula 3 não está disponível.
MOTOR_QUANTIZACAO = "onednn"
CALIBRACAO_N = 512        # chamados de TREINO usados na calibração (Aula 3, seção 4)


def quantizar_dinamico(modelo):
    """Aula 3, seção 3: pesos int8, escala da ativação calculada a cada chamada."""
    return tq.quantize_dynamic(copy.deepcopy(modelo), {nn.Linear}, dtype=torch.qint8).eval()


class TartarugaEstatica(nn.Module):
    """Aula 3, seção 4.2: o mesmo modelo, com os marcadores de entrada/saída da quantização."""

    def __init__(self, base):
        super().__init__()
        self.quant = tq.QuantStub()
        self.rede = copy.deepcopy(base.rede)
        self.dequant = tq.DeQuantStub()

    def forward(self, x):
        return self.dequant(self.rede(self.quant(x)))


def quantizar_estatico(modelo, X_calibracao):
    """Aula 3, seção 4.2: prepare -> calibrar (dados de treino) -> convert."""
    torch.backends.quantized.engine = MOTOR_QUANTIZACAO
    m = TartarugaEstatica(modelo).eval()
    tq.fuse_modules(m, [["rede.0", "rede.1"], ["rede.2", "rede.3"], ["rede.4", "rede.5"]],
                    inplace=True)
    m.qconfig = tq.QConfig(
        activation=tq.MinMaxObserver.with_args(dtype=torch.quint8, qscheme=torch.per_tensor_affine,
                                               reduce_range=True),
        weight=tq.PerChannelMinMaxObserver.with_args(dtype=torch.qint8,
                                                     qscheme=torch.per_channel_symmetric))
    tq.prepare(m, inplace=True)
    with torch.no_grad():
        for i in range(0, len(X_calibracao), 64):
            m(X_calibracao[i:i + 64])
    tq.convert(m, inplace=True)
    return m.eval()


def prever_ort(sessao, X, lote=256):
    """Aula 4, seção 5.1: predições de uma sessão ORT, em lotes."""
    return np.concatenate([sessao.run(None, {"entrada": X[i:i + lote]})[0].argmax(1)
                           for i in range(0, len(X), lote)])


def logits_ort(sessao, X, lote=256):
    return np.concatenate([sessao.run(None, {"entrada": X[i:i + lote]})[0]
                           for i in range(0, len(X), lote)])


def logits_torch(modelo, X, lote=256):
    modelo.eval()
    with torch.no_grad():
        return torch.cat([modelo(X[i:i + lote]) for i in range(0, len(X), lote)]).numpy()
