# -*- coding: utf-8 -*-
"""Preenche o template do Relatório Final com os números de resultados.json.

As medições saem do resultados.json gravado pelo notebook final.ipynb; os
trabalhos anteriores, de artefatos/. Uso:

    python gerar_relatorio.py [caminho/do/template.docx]
"""
import copy
import csv
import datetime
import gzip
import json
import os
import re
import sys

import docx
import numpy as np
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

SAIDA = "relatorio_final.docx"
CANDIDATOS = ["../material de apoio/Relatório Final - Template.docx"]


def carregar(c):
    return json.load(open(c, encoding="utf-8"))


R = carregar("resultados.json")
M1, M2, M3 = (carregar(f"artefatos/resultados_trabalho{k}.json") for k in (1, 2, 3))
IA2, IA3 = carregar("artefatos/ia_trabalho2.json"), carregar("artefatos/ia_trabalho3.json")
DESC3 = carregar("artefatos/rodada_descartada_trabalho3.json")


# ------------------------------------------------------------ formatação
def num(x, d=2):
    """Número no padrão brasileiro (vírgula decimal, ponto de milhar)."""
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def sinal(x, d=2):
    return ("+" if x >= 0 else "−") + num(abs(x), d)


def pct(x, d=0):
    return num(x * 100, d) + "%"


# ------------------------------------------------------------ docx
def escrever(paragrafo, texto, negrito=None, tamanho=None, mono=False):
    run = paragrafo.add_run(texto)
    if negrito is not None:
        run.bold = negrito
    if tamanho:
        run.font.size = Pt(tamanho)
    if mono:
        run.font.name = "Consolas"
        run.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    return run


def celula(c, texto, negrito=None):
    escrever(c.paragraphs[0], texto, negrito=negrito, tamanho=10)


def inserir_depois(elemento, modelo, texto="", negrito_prefixo=None, mono=False, tamanho=None):
    """Novo parágrafo depois de `elemento` (parágrafo ou tabela), no estilo de `modelo`."""
    novo = copy.deepcopy(modelo._p)
    for filho in list(novo):
        if filho.tag != qn("w:pPr"):
            novo.remove(filho)
    elemento.addnext(novo)
    p = docx.text.paragraph.Paragraph(novo, modelo._parent)
    if negrito_prefixo:
        escrever(p, negrito_prefixo, negrito=True, tamanho=tamanho)
    if texto:
        escrever(p, texto, negrito=False, tamanho=tamanho, mono=mono)
    return p


def inserir_varios(ancora, modelo, linhas, **kw):
    """Insere uma sequência de parágrafos depois de `ancora`, na ordem."""
    elem = ancora
    for item in linhas:
        if isinstance(item, tuple):
            p = inserir_depois(elem, modelo, item[1], negrito_prefixo=item[0], **kw)
        else:
            p = inserir_depois(elem, modelo, item, **kw)
        elem = p._p
    return elem


def garantir_linhas(tabela, n_dados):
    """Garante n_dados linhas abaixo do cabeçalho, copiando a última linha."""
    while len(tabela.rows) - 1 < n_dados:
        tabela._tbl.append(copy.deepcopy(tabela.rows[-1]._tr))


def preencher(tabela, linhas, negrito_linha=None):
    garantir_linhas(tabela, len(linhas))
    for i, valores in enumerate(linhas, start=1):
        for j, v in enumerate(valores):
            c = tabela.rows[i].cells[j]
            if c.text == v:          # rótulo que o template já traz: mantém a formatação
                continue
            for p in c.paragraphs:
                for r in list(p.runs):
                    r._r.getparent().remove(r._r)
            celula(c, v, negrito=(negrito_linha == i) or None)


# ------------------------------------------------------------ dados
F, C, Q, T = R["ficha"], R["contrato"], R["qualidade"], R["trajetoria"]
FI = R["final"]
PICO, CT, G, VR, FA = FI["pico"], FI["contrato"], FI["ganho"], FI["varredura"], FI["falha_replica"]
P, MO, VL = R["portao"], R["monitoramento"], R["validade"]
SLO, DEM, NREP = C["p95_ms"], C["demanda"], C["max_replicas"]
L = str(int(C["por_replica"]))
data = datetime.datetime.fromisoformat(R["gerado_em"])
nv = num(4000, 0)


def mbn(x):
    return num(x, 1)


def ic(q):
    return f"{sinal(q['queda_pp'])} [{sinal(q['ic_inf'])}; {sinal(q['ic_sup'])}]"


DIMS = [("p95", CT["p95"] <= SLO), ("vazão", CT["vazao_slo"] >= C["throughput_req_s"]),
        ("custo", CT["custo"] is not None and CT["custo"] <= C["custo_mensal_usd"]),
        ("qualidade", CT["queda_pior"] <= C["queda_max_f1_pp"]), ("artefato", CT["artefato_mb"] <= C["artefato_mb"])]
viola = [n for n, ok in DIMS if not ok]
topo = max(int(t) for t in VR) / NREP
mais = "pelo menos " if CT["vazao_slo"] == topo else ""
falha_ok = [int(t) for t, c in FA.items() if c["p95_max"] <= SLO]
falha_max = max(falha_ok) if falha_ok else 0
falha_pico = FA[str(int(DEM))]
# rodadas do pico, dos dados brutos: de onde vem o CV
RP = {}
with gzip.open("amostras_carga.csv.gz", "rt", encoding="utf-8") as f:
    for l in csv.DictReader(f):
        if l["config"] == "final (2 réplicas, 1.600 req/s)" and l["valida"] == "1":
            RP.setdefault(int(l["rodada"]), []).append(float(l["latencia_ms"]))
RPS = {r: {"cv": np.std(v) / np.mean(v) * 100, "max": max(v), "acima10": sum(x > 10 for x in v), "p99": np.percentile(v, 99)}
       for r, v in RP.items()}
pior = max(RPS, key=lambda r: RPS[r]["max"])
outras = [x for r, x in RPS.items() if r != pior]
sn = lambda ok: "Sim" if ok else "Não"

# previsões das IAs nos três trabalhos
ia1 = M1["ia"]["afirmacoes"]
ia1_ok = sum(a["confirma"] for a in ia1)
ns2 = {"D": M2["disco"], "Q": M2["qualidade"], "G": M2["ganho"]["variantes"]}
ia2 = [(a, float(eval(a["medido"], ns2))) for a in IA2["afirmacoes"]]
ia2_ok = sum(a["lo"] - 1e-9 <= v <= a["hi"] + 1e-9 for a, v in ia2)
ns3 = {"R": M3, "CG": M3["carga"]["configs"], "PICO": M3["pico"], "CT": M3["contrato"], "QL": M3["qualidade"],
       "L8": "800", "HIP": M3["hipotese"]}
ia3 = [(a, float(eval(a["medido"], ns3))) for a in IA3["afirmacoes"]]
ia3_ok = sum(a["lo"] - 1e-9 <= v <= a["hi"] + 1e-9 for a, v in ia3)
ort_ia = next((a, v) for a, v in ia2 if "quantize_dynamic" in a["afirmacao"])

# ------------------------------------------------------------ documento
template = sys.argv[1] if len(sys.argv) > 1 else next(c for c in CANDIDATOS if os.path.exists(c))
d = docx.Document(template)
par, TB = d.paragraphs, d.tables
NORMAL = par[1]
for i, v in enumerate(["Matheus Entringer Rosa", "https://github.com/matheusentringer/puc-otimizacao",
                       data.strftime("%d/%m/%Y")], start=1):
    celula(TB[0].rows[i].cells[1], v)

# 1. Resumo executivo
par[3]._p.getparent().remove(par[3]._p)          # instrução do template
escrever(par[4], f" contratar {CT['replicas']} réplicas de 2 vCPU com o modelo retreinado (preprocess_numba, ONNX Runtime int8) e "
         f"lote dinâmico de 2: " + ("cumprem todas as dimensões do contrato no pico de " if not viola else "ainda violam " + ", ".join(viola) + " no pico de ")
         + f"{num(DEM, 0)} req/s, por US$ {num(CT['custo'])}/mês.", negrito=False)
preencher(TB[1], [
    ["Latência p95 (ms)", f"≤ {num(SLO, 1)}", f"{num(CT['p95'])} (2 réplicas, {num(DEM, 0)} req/s)", sn(DIMS[0][1])],
    ["Throughput (req/s)", f"≥ {C['throughput_req_s']} por réplica; {num(DEM, 0)} no pico",
     f"{mais}{num(CT['vazao_slo'], 0)} por réplica com p95 ≤ {num(SLO, 0)} ms; {num(CT['vazao_pico'], 0)} atendidos no pico", sn(DIMS[1][1])],
    ["Custo mensal no pico (US$)", f"≤ {num(C['custo_mensal_usd'], 0)}", f"{num(CT['custo'])} ({CT['replicas']} réplicas)", sn(DIMS[2][1])],
    ["Qualidade (queda de F1, pior caso do IC)", f"≤ {num(C['queda_max_f1_pp'], 1)} p.p.", f"{num(CT['queda_pior'])} p.p.", sn(DIMS[3][1])],
    ["Artefato (MB)", f"≤ {num(C['artefato_mb'], 0)}", mbn(CT["artefato_mb"]), sn(DIMS[4][1])],
])
escrever(par[6], f" o p95 caiu {num(G['p95']['ponto'])} vezes (IC de 95%: {num(G['p95']['ic_inf'])} a {num(G['p95']['ic_sup'])}) e o p50, "
         f"{num(G['p50']['ponto'])} vezes ({num(G['p50']['ic_inf'])} a {num(G['p50']['ic_sup'])}), do baseline atendendo um chamado por vez "
         f"({num(T['baseline']['p95'])} ms) para o sistema final no pico, com fila ({num(PICO['p95'])} ms). Cada réplica atende "
         f"{num(G['vazao'], 1)} vezes mais chamados dentro do SLO, e o pico custa US$ {num(CT['custo'])} em vez de "
         f"US$ {num(G['custo_baseline'])} ({T['baseline']['replicas']} réplicas do baseline).", negrito=False)
if falha_pico["p95_max"] > SLO:
    ress = (f" se uma das réplicas cair, a outra não segura o pico: sozinha, ela cumpre o SLO até {num(falha_max, 0)} req/s, e "
            f"a {num(DEM, 0)} req/s o p95 vai a {num(falha_pico['p95'])} ms. Medimos num computador de mesa, não em duas máquinas de nuvem.")
else:
    ress = (f" tudo foi medido num computador de mesa, com cada réplica presa a 2 núcleos físicos, e não em máquinas de nuvem de 2 vCPU, "
            f"que costumam ser 1 núcleo com 2 threads (nesse arranjo, o Trabalho 03 mediu p95 de {num(M3['smt']['p95'])} ms a {L} req/s). "
            f"Repetir a seção 3 na nuvem antes de produção. Aqui, uma réplica sozinha também segurou o pico ({num(falha_pico['p95'])} ms a "
            f"{num(DEM, 0)} req/s).")
escrever(par[7], ress, negrito=False)

# 2. Do baseline ao resultado final
def lin(rot, s, q, custo, req):
    qual = "referência" if q["veredito"] == "referência" else f"≤ {num(max(0.0, q['ic_sup']))} p.p. ({q['veredito']})"
    return [rot, num(s["p50"]), num(s["p95"]), req, mbn(s["mb"]), qual, custo]


preencher(TB[2], [
    lin("Baseline (M1)", T["baseline"], {"ic_sup": 0.0, "veredito": "referência"}, f"{num(T['baseline']['custo'])} ({T['baseline']['replicas']} réplicas)", num(T["baseline"]["req_s"], 0)),
    lin("Intervenção M2: pré rápido + ONNX Runtime int8", T["M2"], Q["M2"], f"{num(T['M2']['custo'])} ({T['M2']['replicas']})", num(T["M2"]["req_s"], 0)),
    lin("Intervenção M3: numba, retreino", T["M3"], Q["M3"], f"{num(T['M3']['custo'])} ({T['M3']['replicas']})", num(T["M3"]["req_s"], 0)),
    ["Final: M3 + lote 2, 2 réplicas, no pico", num(PICO["p50"]), num(PICO["p95"]), f"{mais}{num(CT['vazao_slo'], 0)}",
     mbn(CT["artefato_mb"]), f"≤ {num(CT['queda_pior'])} p.p. ({Q['final']['veredito']})", f"{num(CT['custo'])} ({CT['replicas']})"],
], negrito_linha=4)
fim = inserir_varios(TB[2]._tbl, NORMAL, [
    f"Tudo medido nesta mesma execução, depois de treinar os modelos do zero. As três primeiras linhas: um chamado por vez, fim a fim, "
    f"num processo preso às 2 CPUs de uma réplica, com 2 threads, nos 800 chamados de teste em rodízio (n = {T['baseline']['n']} cada; "
    f"20 de aquecimento; 5 rodadas intercaladas). req/s = 1.000/p50; custo = réplicas para {num(DEM, 0)} req/s × US$ {num(C['custo_replica'])}. "
    f"Na linha final, o lote só existe sob carga: p50 e p95 vêm do pico com as 2 réplicas, e req/s é a vazão por réplica com p95 ≤ "
    f"{num(SLO, 0)} ms. Qualidade: pior caso do IC de 95% da queda de F1 contra o fp32 do baseline, em {nv} chamados. MB: o arquivo do modelo.",
    "Gráfico de cascata do p95 (cada barra é a mudança de uma etapa para a seguinte):",
])
img = inserir_depois(fim, NORMAL)
img.add_run().add_picture("cascata.png", width=Cm(15))

# 3. Resultado final contra o contrato
escrever(par[11], f" Pasta limpa: os dois modelos foram treinados de novo, exportados e quantizados nesta execução, de "
         f"{num(R['duracao_min'], 0)} minutos, em {data.strftime('%d/%m/%Y')}.", negrito=False)
preencher(TB[3], [
    ["Onde foi medido (máquina própria ou Colab)", F["onde"]],
    ["CPU (modelo, núcleos lógicos)", f"{F['cpu']}, {F['nucleos_logicos']} núcleos lógicos ({F['nucleos_fisicos']} físicos), {F['freq_mhz']} MHz"],
    ["Memória RAM", F["ram"].replace(".", ",")],
    ["Sistema operacional", F["sistema"]],
    ["Python", F["python"]],
    ["PyTorch / NumPy / Numba / ONNX Runtime", f"{F['torch']} / {F['numpy']} / {F['numba']} / {F['onnxruntime']}"],
    ["Threads configurados", f"{F['threads_torch_configurados']}; ONNX Runtime {F['threads_onnxruntime']}. {F['cpus'][0].upper()}{F['cpus'][1:]}"],
    ["Energia e processos concorrentes", f"{F['energia'][0].upper()}{F['energia'][1:]}. {re.sub(r'(\d)\.(\d)', r'\1,\2', F['concorrentes'])}. Ao fim: CPU total "
     f"{num(R['concorrentes_fim']['cpu_total'], 1)}%" + (", com " + ", ".join(f"{n} {num(v, 1)}%" for n, v in R["concorrentes_fim"]["processos"])
                                                        if R["concorrentes_fim"]["processos"] else "") + "."],
])
preencher(TB[4], [[num(PICO["n"], 0), f"1 s por rodada ({FI['rodadas_pico']} rodadas de {num(FI['duracao_s'], 0)} s)", num(PICO["p50"]),
                   num(PICO["p95"]), num(PICO["p99"]), num(PICO["cv"], 0) + "%", num(PICO["vazao"], 0)]])
inserir_varios(TB[4]._tbl, NORMAL, [
    f"Configuração final, 2 réplicas a {num(DEM, 0)} req/s. Latências em ms. Carga concorrente aberta (carga_aberta): chegadas de Poisson, "
    f"latência contada do horário agendado (trata a omissão coordenada), gerador em outro processo e em outros núcleos. p95 por rodada: "
    f"{num(PICO['p95_min'])} a {num(PICO['p95_max'])} ms; atraso do próprio gerador com p99 de {num(PICO['atraso_gerador_p99'])} ms. "
    f"Validade: rodada com atraso do gerador acima de {num(VL['atraso_max_ms'], 0)} ms é repetida; "
    + (f"nenhuma das {VL['execucoes']} foi rejeitada." if not VL["rejeitadas"] else f"{VL['rejeitadas']} de {VL['execucoes']} foram rejeitadas, e {VL['sem_valida']} rodadas ficaram sem nenhuma válida."),
    f"CV de {num(PICO['cv'], 0)}%: numa das {len(RPS)} rodadas, {RPS[pior]['acima10']} chamados seguidos esperaram mais de 10 ms, até "
    f"{num(RPS[pior]['max'], 0)} ms (p99 da rodada {num(RPS[pior]['p99'])} ms). O gerador não atrasou, então a pausa foi do serviço ou da "
    f"máquina, sem causa identificada; a amostra fica. Nas outras rodadas, CV de {num(min(o['cv'] for o in outras), 0)} a "
    f"{num(max(o['cv'] for o in outras), 0)}% e no máximo {num(max(o['max'] for o in outras), 1)} ms. Por isso o checklist da Aula 6 "
    f"marca {sum(R['checklist'].values())} de {len(R['checklist'])} itens: falta o de CV abaixo de 30% na configuração final.",
    f"Folga: com as 2 réplicas, o p95 ficou dentro do SLO em todas as rodadas até {num(CT['vazao_slo'] * NREP, 0)} req/s no total "
    f"({mais}{num(CT['vazao_slo'], 0)} por réplica). O pico usa {pct(C['por_replica'] / CT['vazao_slo'])} disso. "
    + "Uma réplica sozinha: " + "; ".join(f"{num(int(t), 0)} req/s, p95 {num(c['p95'])} ms" for t, c in FA.items()) + ".",
])
qf = Q["final"]
escrever(par[15], f" {ic(qf)} p.p. (queda positiva = piora), IC de 95% por bootstrap pareado nos {nv} chamados de verificação, contra o "
         f"fp32 do baseline. Pior caso {num(CT['queda_pior'])} p.p., orçamento {num(C['queda_max_f1_pp'], 1)} p.p.: {qf['veredito']}. "
         f"McNemar p = {num(qf['p_mcnemar'], 3)}; {qf['alteradas']} de {nv} decisões mudam, efeito do retreino. Macro-F1: "
         f"{num(R['modelos']['f1_ref'], 4)} → {num(qf['f1'], 4)}. O orçamento foi registrado em "
         f"{datetime.datetime.fromisoformat(R['orcamento']['declarado_em']).strftime('%d/%m/%Y')}, antes de otimizar.", negrito=False)

# 4. Recomendação executiva
escrever(par[17], f" subir as {CT['replicas']} réplicas com a configuração final atrás de um balanceador que entrega cada chamado a um "
         f"lugar livre; ligar o portão (seção 5) em todo PR e os alertas em produção. Riscos: "
         + (f"a queda de uma réplica (a outra só segura {num(falha_max, 0)} req/s); " if falha_pico["p95_max"] > SLO else "")
         + "a máquina de nuvem ser mais lenta que esta (o primeiro teste a fazer é repetir a seção 3 nela); chamados diferentes dos de teste. "
         f"No dia simulado, o log inteiro colado no chamado levou o p95 a {num(max(w['p95'] for w in MO['janelas'] if w['evento'] == 'log inteiro'))} ms.",
         negrito=False)
escrever(par[18], f" manter o pré-processamento do Trabalho 02, sem retreino. Ele atende {num(T['M2']['req_s'], 0)} req/s por réplica e "
         f"precisaria de {T['M2']['replicas']} réplicas (US$ {num(T['M2']['custo'])}/mês); com as 2 que o teto paga, o p95 no pico foi a "
         f"{num(M3['pico']['rapido 1p×2t']['p95'], 0)} ms (Trabalho 03). Também descartadas: 2 processos por réplica e o serviço sem lote "
         "(seção 6).", negrito=False)
escrever(par[19], (" nenhuma." if not viola else " " + ", ".join(viola) + ".")
         + f" A única exigência que o contrato não faz e que ficou descoberta é a tolerância à queda de uma réplica: cobri-la pede uma "
         f"terceira réplica (US$ {num(3 * C['custo_replica'])}/mês, US$ {num(3 * C['custo_replica'] - C['custo_mensal_usd'])} acima do teto)."
         if falha_pico["p95_max"] > SLO else (" nenhuma." if not viola else " " + ", ".join(viola) + ".")
         + f" O contrato não pede tolerância à queda de uma réplica, mas ela também está coberta nesta máquina: uma réplica sozinha "
         f"segurou {num(DEM, 0)} req/s com p95 de {num(falha_pico['p95'])} ms.", negrito=False)

# 5. Monitoramento e portão
AL = MO["alertas"]
ACOES = {"SLO": "Incidente: acionar o plantão; se for carga, subir réplica temporária; se for código, reverter o último deploy.",
         "latência": "Investigar: comparar com o último deploy e com o tamanho da entrada.",
         "capacidade": "Planejar capacidade: a folga acabou; avisar o cliente antes do próximo pico.",
         "entrada": "Falar com quem mudou a entrada (portal, integração); medir de novo com os chamados novos.",
         "qualidade": "Rotular uma amostra, refazer o F1 e decidir retreino."}
preencher(TB[5], [[f"{n}: " + {"SLO": "p95 da janela", "latência": "p95 da janela", "capacidade": "carga por réplica",
                                "entrada": "tamanho médio do chamado", "qualidade": "confiança média e fração de P1"}[n],
                   a["regra"].replace(f"{MO['util_max']:.0f}", num(MO["util_max"], 0)), ACOES[n]] for n, a in AL.items()])
inserir_varios(TB[5]._tbl, NORMAL, [
    f"Limiares tirados da medição: SLO do contrato; 80% da vazão por réplica dentro do SLO; linha de base = as 6 primeiras janelas de "
    f"um dia simulado (40 janelas de 3 s, as 2 réplicas no pico). Eventos: log inteiro colado no chamado (janelas 16 a 27) e demanda "
    f"35% maior (30 a 39). Disparos por regra (falsos nas {AL['SLO']['janelas_sem_evento']} janelas sem evento / log inteiro em 12 / demanda em 10): "
    + "; ".join(f"{n} {a['falsos']} / {a['log']} / {a['demanda']}" for n, a in AL.items()) + ". "
    + (f"A demanda 35% maior ({num(DEM * 1.35 / NREP, 0)} req/s por réplica) ficou abaixo do limiar de capacidade "
       f"({num(MO['util_max'], 0)}) e não mudou o p95: nenhum alerta, coerente com a folga medida. "
       if not AL["capacidade"]["demanda"] else "")
    + "Dados em monitoramento.csv.",
])
pr = P["pytest"]
caso_ok, casos_ruins = "código recomendado", [k for k in pr if k != "código recomendado"]
escrever(par[22], f" pytest (python -m pytest portao -q), a cada PR, num runner dedicado igual à máquina da referência (portao/portao.yml; "
         f"não foi executado no GitHub Actions). Mede o serviço recomendado com n = {P['n']} e {P['aquecimento']} de aquecimento, preso às 2 "
         f"CPUs de uma réplica: p95 e vazão de um chamado, tamanho do artefato e pior caso do IC de qualidade contra predicoes.csv. Levou "
         f"{num(pr[caso_ok]['segundos'], 0)} s. A carga completa (seção 3 do notebook) fica para uma execução noturna.", negrito=False)
escrever(par[23], f" o contrato, sempre; e no máximo {num(P['tolerancia'], 0)}% de piora no p95 e na vazão frente à mediana das 10 últimas "
         f"execuções aprovadas. O código recomendado " + ("passou" if pr[caso_ok]["aprovado"] else "NÃO passou")
         + f" (p95 {num(pr[caso_ok]['medido']['p95_ms'])} ms). Os dois PRs ruins injetados: "
         + "; ".join(f"{k[4:]}, {'aprovado' if pr[k]['aprovado'] else 'reprovado'} (p95 {num(pr[k]['medido']['p95_ms'])} ms, queda ≤ "
                     f"{num(pr[k]['medido']['queda_f1_pp'])} p.p.)" for k in casos_ruins) + ".", negrito=False)
al = P["alarmes"]
escrever(par[24], f" 20 execuções sem mudança de código deram p95 de {num(min(P['p95_execucoes']))} a {num(max(P['p95_execucoes']))} ms "
         f"(CV {num(P['cv'], 1)}%); tolerância = máx(10%, 2,5 × CV) = {num(P['tolerancia'], 0)}%. Em 60 execuções, alarmes falsos com essa "
         f"tolerância: " + ", ".join(f"{n} {a['tol']}" for n, a in al.items()) + " (com 10%: "
         + ", ".join(f"{a['10%']}" for a in al.values()) + "). Por isso a referência é a mediana das 10 últimas. O processo fica preso às CPUs "
         "da réplica; na carga, rodada com o gerador atrasado é repetida.", negrito=False)
inserir_depois(par[24]._p, NORMAL, "o PR não entra. Quem fez o PR mede de novo; se o portão reprovar duas vezes, a regressão é real e o PR "
               "muda ou sai. Se for falso alarme recorrente, o ruído da máquina de CI mudou: refazer as 20 execuções e a tolerância. Alerta: "
               "seguir a ação da tabela e registrar a causa.", negrito_prefixo="Quando o portão reprova: ")

# 6. Análise crítica
pc = M3["pico"]
preencher(TB[6], [
    ["ONNX Runtime fp32 (Trabalho 02)", f"p95 {num(M2['ganho']['variantes']['pré rápido + ORT fp32']['p95'])} ms, {mbn(M2['disco']['ort_fp32'])} MB",
     "Os pesos continuam em fp32: o modelo lê 94 MB por chamado e o arquivo passa do teto."],
    ["Variante do Trabalho 02 no pico novo (2 réplicas)", f"p95 {num(pc['rapido 1p×2t']['p95'], 0)} ms a {num(DEM, 0)} req/s",
     f"Pré-processamento em Python, serial: ρ = {pct(M3['little']['rapido 1p×2t | 1 réplica']['rho'])} por réplica, a fila não para de crescer."],
    ["2 processos com 1 thread por réplica (Trabalho 03)", f"p95 {num(pc['numba 2p×1t']['p95'])} ms no pico",
     f"Duas cópias dos pesos não cabem na L3: {num(list(M3['cache'].values())[1])} contra {num(list(M3['cache'].values())[2])} ms por chamado."],
    ["Sem lote, 2 réplicas (Trabalho 03)", f"p95 {num(pc['numba 1p×2t']['p95'])} ms no pico; {num(M3['carga']['configs']['numba 1p×2t']['800']['p95'])} com 1 réplica",
     "As réplicas dividem a L3; medir uma sozinha escondeu isso."],
    ["Rodada completa do Trabalho 03 com a máquina em uso", f"atraso do gerador até {num(max(c['atraso_gerador_p99'] for cfg in DESC3['carga']['configs'].values() for c in cfg.values()))} ms",
     "Outros programas e o relógio de 1 ms do Windows; descartada, com critério de validade novo."],
    ["Previsões de IA", f"confirmadas: {ia1_ok}/{len(ia1)} (T1), {ia2_ok}/{len(ia2)} (T2), {ia3_ok}/{len(ia3)} (T3)",
     f"A mais errada: “{ort_ia[0]['afirmacao']}”; o arquivo saiu com {mbn(ort_ia[1])} MB."],
])
escrever(par[28], " medir as 2 réplicas juntas desde o início do Trabalho 03 (a escolha feita com uma réplica sozinha teve de ser "
         "trocada); fixar antes de medir o critério de validade da rodada e o relógio do gerador; ter o portão desde o Trabalho 01; "
         "medir numa máquina de 2 vCPU de verdade.", negrito=False)
smt = M3["smt"]
preencher(TB[7], [
    ["2 vCPU da nuvem = 1 núcleo físico com SMT", f"p95 {num(smt['p95'])} ms a {L} req/s com 1 réplica, contra "
     f"{num(M3['carga']['configs']['numba 1p×2t, lote 2']['800']['p95'])} em 2 núcleos (Trabalho 03)"],
    ["Cliente e serviço na mesma máquina, sem rede", f"não medido; sobram {num(SLO - CT['p95'])} ms do SLO para a rede"],
    ["Chamados sintéticos, parecidos com os de teste", f"com log inteiro colado, p95 até "
     f"{num(max(w['p95'] for w in MO['janelas'] if w['evento'] == 'log inteiro'))} ms no dia simulado"],
    ["Uma semente de treino", "o IC de qualidade cobre a amostra de chamados, não a variação entre treinos (não medida)"],
])
inserir_depois(TB[7]._tbl, NORMAL, "Não medido: rede, máquina de nuvem, falha de réplica em produção, consumo de energia e chamados reais.")

# 7. Reprodutibilidade
escrever(par[32], f" {F['sistema']}, Python {F['python']}, versões exatas em requirements_freeze.txt (PyTorch {F['torch']}, ONNX Runtime "
         f"{F['onnxruntime']}, Numba {F['numba']}). Sementes: {R['sementes']['SEED']} (dados e treino), {R['sementes']['verificacao']} "
         f"(verificação), {R['sementes']['carga']} (chegadas), {R['sementes']['monitoramento']} (dia simulado).", negrito=False)
escrever(par[33], f" gerados pela bancada (tartaruga.py), sem download. Brutos: medicoes.csv (latências da trajetória e do pico), "
         f"amostras_carga.csv.gz ({num(R['n_amostras_carga'], 0)} latências sob carga), predicoes.csv, monitoramento.csv, ambiente.json, "
         "resultados.json e os resultados dos trabalhos anteriores em artefatos/.", negrito=False)
escrever(par[34], " ", negrito=False)
escrever(par[34], "jupyter execute --inplace final.ipynb", mono=True)
escrever(par[34], " (com PYTHONUTF8=1, no ambiente do README); depois python gerar_relatorio.py refaz este relatório.", negrito=False)
escrever(par[35], f" {num(R['duracao_min'], 0)} minutos nesta máquina, com a máquina livre; as CPUs das réplicas supõem 6 núcleos físicos "
         "(ajustar no Setup em outra máquina).", negrito=False)

d.save(SAIDA)
print("gravado", SAIDA)
