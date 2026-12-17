# Relatório 01 - Diagnóstico do Tartaruga

Otimização de Performance, PUC Minas. O relatório está em `relatorio_01.docx`.

## Como reproduzir

Medido com Python 3.12.6, no Windows 10.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements_freeze.txt
jupyter execute --inplace diagnostico_m1.ipynb
```

No Linux ou macOS, ative o ambiente com `source .venv/bin/activate`.

O último comando refaz todas as medições e sobrescreve o `amostras.csv` e as
saídas do notebook. Os tempos variam conforme a máquina. Na primeira execução, o
modelo é treinado e salvo em `modelo.pt` (~94 MB).

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `relatorio_01.docx` | Relatório ao cliente |
| `diagnostico_m1.ipynb` | Código das medições, com as saídas |
| `tartaruga.py`, `coleta.py` | Sistema e apoio fornecidos pela disciplina |
| `amostras.csv` | Dados brutos: todas as latências medidas |
| `artefatos/amostras_rodada_anterior.csv` | Latências da rodada anterior, citada no relatório |
| `artefatos/py_spy_raw.txt` | Dados brutos do py-spy |
| `requirements_freeze.txt` | Versões usadas |
