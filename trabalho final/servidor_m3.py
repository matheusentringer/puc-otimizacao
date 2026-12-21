# -*- coding: utf-8 -*-
"""Réplica do serviço para o Trabalho 03: processos trabalhadores + cliente.

A carga_aberta roda no processo do notebook e chama `Replica.atender`, que só
envia o texto por um pipe e espera a resposta. O trabalho (pré-processamento e
modelo) acontece nos processos trabalhadores, presos às CPUs lógicas da
réplica: o gerador não disputa GIL nem núcleo com o serviço.

Lote dinâmico (Aula 5, seção 3): o trabalhador fecha o lote com N chamados ou
T ms depois do primeiro. O pré-processamento de cada chamado acontece quando
ele chega ao trabalhador, sobreposto à espera do lote.
"""
import multiprocessing as mp
import queue
import time


def _trabalhador(conexoes, caminho, preprocess, threads, cpus, n_max, t_max_ms, pronto):
    from multiprocessing.connection import wait

    import numpy as np
    import psutil

    if cpus:
        psutil.Process().cpu_affinity(list(cpus))
    import tartaruga
    sessao = tartaruga.sessao_onnx(caminho, threads=threads)
    pre = getattr(tartaruga, preprocess)
    # aquece o JIT, a sessão e o cache de hash com os chamados de TREINO (como no Trabalho 02)
    for texto in tartaruga.gerar_tickets()[0][:tartaruga.N_TREINO]:
        sessao.run(None, {"entrada": pre(texto)[None, :]})
    pronto.send(psutil.Process().memory_info().rss / 1e6)

    while True:
        lote, donos, fecha = [], [], None
        while len(lote) < n_max:
            prontas = wait(conexoes, timeout=None if fecha is None else 0)
            for c in prontas:
                if len(lote) == n_max:
                    break
                texto = c.recv()
                if texto is None:
                    return
                if fecha is None:
                    fecha = time.perf_counter() + t_max_ms / 1000
                lote.append(pre(texto))
                donos.append(c)
            if time.perf_counter() >= fecha:
                break
        classes = sessao.run(None, {"entrada": np.stack(lote)})[0].argmax(1)
        for c, classe in zip(donos, classes):
            c.send((int(classe), len(lote)))


class Replica:
    """`processos` trabalhadores, cada um com `threads` threads do ONNX Runtime.

    O cliente entrega o chamado ao primeiro lugar livre; os demais esperam na
    fila única da carga_aberta. Use `trabalhadores=replica.lugares`.
    """

    def __init__(self, caminho, preprocess="preprocess_rapido", processos=1, threads=2,
                 cpus=None, n_max=1, t_max_ms=0.0):
        ctx = mp.get_context("spawn")
        self.lugares = processos * n_max
        self.livres = queue.LifoQueue() if n_max > 1 else queue.Queue()
        self.lotes = []
        self.procs, avisos = [], []
        for _ in range(processos):
            pares = [ctx.Pipe() for _ in range(n_max)]
            meu, dele = ctx.Pipe()
            p = ctx.Process(target=_trabalhador, daemon=True,
                            args=([b for _, b in pares], caminho, preprocess, threads, cpus,
                                  n_max, t_max_ms, dele))
            p.start()
            self.procs.append(p)
            avisos.append(meu)
            for a, _ in pares:
                self.livres.put(a)
        self.rss_mb = [a.recv() for a in avisos]

    def atender(self, texto):
        c = self.livres.get()
        c.send(texto)
        classe, tamanho = c.recv()
        self.livres.put(c)
        self.lotes.append(tamanho)
        return classe

    def fechar(self):
        for p in self.procs:
            p.terminate()
            p.join()


class Frota:
    """Várias réplicas atrás de um balanceador: cada chamado vai a um lugar livre."""

    def __init__(self, replicas):
        self.replicas = replicas
        self.lugares = sum(r.lugares for r in replicas)
        self.livres = queue.Queue()
        for _ in range(max(r.lugares for r in replicas)):
            for r in replicas:
                self.livres.put(r)

    def atender(self, texto):
        r = self.livres.get()
        try:
            return r.atender(texto)
        finally:
            self.livres.put(r)

    def fechar(self):
        for r in self.replicas:
            r.fechar()
