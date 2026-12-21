# Relatório Final - otimização end-to-end do Tartaruga

Otimização de Performance, PUC Minas. O relatório está em `relatorio_final.docx`. Ele
consolida os [Trabalhos 1 a 3](../README.md) e refaz a medição do zero.

## Como reproduzir

Medido com Python 3.12.6, no Windows 10, num Ryzen 5 5600.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements_freeze.txt
set PYTHONUTF8=1
jupyter execute --inplace final.ipynb
python gerar_relatorio.py "caminho\do\Relatório Final - Template.docx"
```

No PowerShell, use `$env:PYTHONUTF8=1`. No Linux ou macOS, ative o ambiente com
`source .venv/bin/activate` e pule o `set`.

O notebook treina os dois modelos do zero, refaz todas as medições (cerca de 12 minutos)
e sobrescreve os dados brutos. Ele prende cada réplica a 2 CPUs lógicas e o gerador de
carga a outras 4; os números das CPUs, na célula de Setup, supõem 6 núcleos físicos com
2 threads cada. Feche outros programas durante a medição: rodada com o gerador atrasado
é repetida, mas a máquina ocupada também atrasa o serviço.

## Portão de performance

Depois do notebook (que grava `portao/config.json`, `portao/historico.json`,
`predicoes.csv` e os modelos em `artefatos/`):

```
python -m pytest portao -q
```

`PORTAO_REGRESSAO=lista` ou `PORTAO_REGRESSAO=rapido` injeta um PR ruim, para ver o
portão reprovar. `portao/portao.yml` é o exemplo de workflow do GitHub Actions.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `relatorio_final.docx` | Relatório ao cliente |
| `final.ipynb` | Código das medições, com as saídas |
| `gerar_relatorio.py` | Preenche o template com os números de `resultados.json` |
| `servidor_m3.py` | A réplica do serviço: processo trabalhador, lote dinâmico e balanceador |
| `portao/` | Portão de performance no pytest, com a configuração e o histórico de referência |
| `tartaruga.py`, `coleta.py` | Sistema e apoio fornecidos pela disciplina |
| `medicoes.csv`, `predicoes.csv`, `ambiente.json` | Arquivos do grupo no formato da Aula 6 |
| `amostras_carga.csv.gz` | Todas as latências sob carga (CSV compactado; o pandas lê direto) |
| `monitoramento.csv` | As 40 janelas do dia simulado, com os alertas |
| `cascata.png` | Gráfico de cascata do p95 |
| `resultados.json` | Todos os números do relatório |
| `artefatos/` | Resultados dos Trabalhos 1 a 3 e as previsões das IAs |
| `requirements_freeze.txt` | Versões usadas |
