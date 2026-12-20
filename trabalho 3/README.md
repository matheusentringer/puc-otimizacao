# Relatório 03 - Intervenções de sistema no Tartaruga

Otimização de Performance, PUC Minas. O relatório está em `relatorio_03.docx`.

## Como reproduzir

Medido com Python 3.12.6, no Windows 10, num Ryzen 5 5600.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements_freeze.txt
set PYTHONUTF8=1
jupyter execute --inplace sistema_m3.ipynb
```

No PowerShell, use `$env:PYTHONUTF8=1`. No Linux ou macOS, ative o ambiente com
`source .venv/bin/activate` e pule o `set`.

O último comando refaz todas as medições (cerca de 40 minutos) e sobrescreve os dados
brutos e as saídas do notebook. Na primeira execução, os dois modelos são treinados e
salvos em `modelo.pt` e `modelo_numba.pt` (~94 MB cada).

O notebook prende cada réplica a 2 CPUs lógicas e o gerador de carga a outras 4. Os
números das CPUs estão na célula de Setup e supõem 6 núcleos físicos com 2 threads cada;
em outra máquina, ajuste-os. O macOS não permite prender processos a CPUs. Feche outros
programas durante a medição.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `relatorio_03.docx` | Relatório ao cliente |
| `sistema_m3.ipynb` | Código das medições, com as saídas |
| `servidor_m3.py` | A réplica do serviço: processos trabalhadores, lote dinâmico e balanceador |
| `resposta_ia.md` | Resposta completa da IA (seção 6), como foi recebida |
| `tartaruga.py`, `coleta.py` | Sistema e apoio fornecidos pela disciplina |
| `amostras_carga.csv.gz` | Dados brutos: todas as latências sob carga (CSV compactado; o pandas lê direto) |
| `curva_lote.csv` | Curva latência × lote das duas variantes |
| `predicoes/*.csv` | Predição de cada chamado de verificação: referência e variante, por lote |
| `artefatos/resultados_trabalho2.json` | Resultados do Trabalho 02 (ponto de partida) |
| `artefatos/rodada_descartada.json` | Resumo da execução descartada por atraso do gerador (seção 4) |
| `requirements_freeze.txt` | Versões usadas |
