# Resposta do assistente de IA (íntegra, colada pelo autor em 19/12/2026)

Ferramenta/modelo: Claude Opus 5.5, em uma conversa separada. Prompt: o de prompt_ia.md, com `tartaruga.py` e `servidor_m3.py` anexados.

---

Minha principal sugestão: troque para o preprocess_numba (retreinar e quantizar de novo em int8). Mantenha 1 processo com 2 threads e use lote dinâmico oportunista: N = 8, T = 0. Com o preprocess_rapido, nenhuma combinação de processos, threads e lote leva uma réplica de 2 vCPU a 800 req/s com p95 ≤ 4 ms.

Por quê

O custo de cada chamado se divide, pela minha estimativa, mais ou menos assim:

Etapa	rapido	numba
Pré-processamento (Python, preso ao GIL)	~1,0 ms	~0,12 ms (o _limpar vira a maior parte)
Modelo int8, 2 threads	~0,5 ms	~0,5 ms
Modelo int8, 1 thread	~0,8 ms	~0,8 ms
Ida e volta pelo pipe (Windows)	~0,1 ms	~0,1 ms

Com o rapido, dois terços do tempo vão para um laço Python serial. No arranjo de 1 processo, o segundo núcleo fica parado enquanto esse laço roda. Com 2 processos, o laço passa a rodar em paralelo, mas cada processo ainda fica perto de 0,8 de utilização a 800 req/s. Sob chegadas de Poisson, a fila resultante estoura os 4 ms.

Também não dá para resolver com mais réplicas: 3 × US$ 70,08 = US$ 210 passa do teto de US$ 150. A única alavanca é o custo por chamado, e esse custo está no pré-processamento. Com o numba, o serviço cai para ~0,65 ms e a utilização a 800 req/s fica perto de 0,5.

Entre 1 processo com 2 threads e 2 processos com 1 thread, prefiro o primeiro por dois motivos:

Uma cópia dos pesos só. Uma cópia de 23,6 MB cabe nos 32 MB de L3 do 5600. Duas cópias (47 MB) não cabem, e cada inferência passa a buscar parte dos pesos na RAM.
Menos latência por chamado. Cada chamado usa 2 threads no modelo em vez de 1.

Um alerta antes de medir: 2 vCPU na nuvem (c6i.large, por exemplo) costumam ser 1 núcleo físico com SMT. No Windows, as CPUs lógicas 0 e 1 são irmãs no mesmo núcleo, e 0 e 2 estão em núcleos diferentes. Se você prender a réplica em {0, 2}, está simulando uma máquina mais forte que a contratada. As previsões abaixo supõem núcleos físicos distintos, e no fim digo o que muda com SMT. A recomendação vale nos dois casos, e com mais força ainda no caso SMT.

Previsões

Itens 1 e 2: p95 a 800 req/s, 1 réplica, sem lote (N = 1):

	rapido	numba
1 proc × 2 threads	instável: aguenta ~620 req/s, a fila cresce sem parar, p95 de ~1 a 3 s num teste de 10 s (cresce com a duração)	~1,8 ms (1,4 a 2,5)
2 proc × 1 thread	~8 ms (5 a 15), viola o contrato	~2,0 ms (1,5 a 2,8)

O que eu espero ver: com o rapido, processos ganham de threads com folga. Com o numba, a diferença quase some e pende levemente para 1 processo com 2 threads.

Item 3: lote dinâmico a 800 req/s (numba, 1 processo com 2 threads):

N = 8, T = 0: p95 de ~1,7 ms, neutro ou levemente melhor. Com T = 0 o trabalhador só junta o que já está esperando, sem espera extra. O lote médio fica perto de 1,3 e aparece nas rajadas do Poisson.
N = 4, T = 1 ms: p95 de ~2,6 ms, pior. A 800 req/s chega em média um chamado a cada 1,25 ms. O primeiro de cada lote espera quase o T inteiro e quase nunca chega um segundo para dividir o custo.
N = 8, T = 2 ms: p95 de ~3,5 a 4 ms, pior.
Detalhe do código: com T > 0, o laço chama wait(..., timeout=0) sem parar. O trabalhador fica girando a CPU durante a janela.

Em resumo: o lote não ajuda o p95 a 800 req/s, onde ainda sobra folga. Ele ajuda a vazão máxima.

Vazão máxima de 1 réplica com p95 ≤ 4 ms:

Na configuração que eu prefiro (numba, 1 processo com 2 threads, N = 8, T = 0): ~2.200 req/s (1.700 a 2.800).
Sem lote: ~1.250 req/s.
Acima de ~2.000 req/s, confira o "atraso do gerador p99". Como a latência conta do horário agendado, o atraso do time.sleep no Windows e o GIL do processo do gerador entram direto no p95.

Item 4: 2 réplicas a 1.600 req/s: p95 de ~2,4 ms (1,9 a 3,3), vazão atendida de 1.600 req/s. Fica pior que 1 réplica a 800 por três motivos:

as duas réplicas disputam o mesmo L3 (2 × 23,6 MB);
disputam também a banda de memória;
o gerador sozinho a 1.600 req/s pesa mais.

Deixe os outros 2 núcleos físicos só para o gerador.

Queda de F1 do retreino (numba em int8 contra a referência fp32 com rapido, no conjunto verificacao() de 4.000 chamados):

Queda pontual de ~+0,3 p.p. (de -0,4 a +0,8).
IC de 95% em torno de [-0,3; +0,8].
Veredito: DENTRO com ~70% de chance, INCONCLUSIVO com ~25%, FORA com menos de 5%.
Trocar o hash muda pouco a taxa de colisões, mesmo o FNV-1a com % 4096 usando só os 12 bits baixos, que se misturam menos. A maior parte da queda vem da variação entre um treino e outro, mais a quantização.
No McNemar, espero ~150 a 250 discordâncias, divididas quase meio a meio, com p > 0,3. Dois modelos treinados separadamente erram em chamados diferentes mesmo com F1 igual.

Se a réplica estiver presa a CPUs irmãs de SMT:

rapido: as duas configurações ficam instáveis a 800 req/s.
numba: p95 de ~2,5 a 3 ms. Duas threads de SMT no modelo rendem só ~1,2×.

Custo da solução: 2 × US$ 70,08 = US$ 140,16 por mês, dentro do teto. O artefato não muda: 23,6 MB.

Antes da bateria completa, vale uma calibração de dois minutos: meça sozinhos o preprocess_rapido e o preprocess_numba sobre textos_teste, e o sessao.run com 1 e com 2 threads, já preso aos núcleos. Todas as previsões partem da divisão de ~1,0 ms de pré-processamento para ~0,5 ms de modelo. Se a sua divisão sair diferente, escale os números na mesma proporção.
