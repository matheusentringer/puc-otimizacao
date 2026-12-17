# Relatório 02 - Intervenções no modelo do Tartaruga

Otimização de Performance, PUC Minas. O relatório está em `relatorio_02.docx`.

## Como reproduzir

Medido com Python 3.12.6, no Windows 10, com 2 threads (a máquina alvo tem 2 vCPU).

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements_freeze.txt
set PYTHONUTF8=1
jupyter execute --inplace intervencoes_m2.ipynb
```

No Linux ou macOS, ative o ambiente com `source .venv/bin/activate` e pule o `set`. No
PowerShell, use `$env:PYTHONUTF8=1`. Sem o modo UTF-8, o `jupyter execute` lê o notebook
na codificação do Windows e corrompe os acentos do código.

O último comando refaz todas as medições e sobrescreve `amostras.csv`, `memoria.csv`,
`predicoes/` e as saídas do notebook. Os tempos variam conforme a máquina. Na primeira
execução, o modelo é treinado com a mesma semente do Trabalho 01 e salvo em `modelo.pt`
(~94 MB); o notebook confere que o macro-F1 da referência é o do Relatório 01. Os
modelos comprimidos e os grafos ONNX são gravados em `artefatos/`.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `relatorio_02.docx` | Relatório ao cliente |
| `resposta_ia.md` | Resposta completa da IA (seção 6), como foi recebida |
| `intervencoes_m2.ipynb` | Código das medições, com as saídas |
| `variantes_m2.py` | Quantização int8 dinâmica e estática e predições do ONNX Runtime (Aulas 3 e 4) |
| `medir_memoria.py` | Memória do processo de cada variante, em processo novo |
| `tartaruga.py`, `coleta.py` | Sistema e apoio fornecidos pela disciplina |
| `amostras.csv` | Dados brutos: todas as latências medidas |
| `memoria.csv` | Memória do processo e disco de cada variante |
| `predicoes/*.csv` | Predição de cada chamado de verificação: referência e variante |
| `artefatos/resultados_trabalho1.json` | Resultados do Trabalho 01 (baseline, orçamento e F1 da referência) |
| `requirements_freeze.txt` | Versões usadas |
