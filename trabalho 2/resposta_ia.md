# Resposta do assistente de IA (íntegra, colada pelo autor em 17/12/2026)

Ferramenta/modelo: Claude Opus 5.5. Prompt: o de prompt_ia.md, com `tartaruga.py` anexado.

---

A conta que governa tudo é simples. Com lote 1, cada chamado lê os 94 MB de pesos. Na DDR4 do Ryzen, com 2 threads, isso fica em torno de 28–30 GB/s, e 94 MB ÷ ~28 GB/s ≈ 3,2 ms, o que bate com os seus 3,4 ms. O int8 reduz os pesos para 23,6 MB. Isso corta a leitura por 4 e, além disso, cabe nos 32 MB de L3 do 5600. Por isso espero que o int8 ganhe um pouco mais que 4x na sua máquina. Já o ONNX Runtime em fp32 lê os mesmos 94 MB e não tem como ganhar muito.

Tomei como referência o pré-processamento do preprocess_rapido com cerca de 1,1 ms de p50 e 1,6 ms de p95. Esses valores saem da diferença entre os seus 5 ms fim a fim e os 3,4 ms do modelo.

Previsões (Ryzen 5 5600, 2 threads)
	Modelo p50	Fim a fim p50 / p95	Ganho no modelo	Artefato	Predições que mudam (de 4.000)	Veredito de F1
Referência PyTorch fp32	~3,1 ms	~4,3 / ~5,0 ms	1x	94,4 MB	—	—
1. PyTorch int8 dinâmico	0,7–1,0 ms	~2,0 / ~2,7 ms	~3–4x	~23,7 MB	~10 (3–30)	DENTRO, limite superior do IC ≈ 0,2 p.p.
2. PyTorch int8 estático (oneDNN)	0,7–1,2 ms	~2,0 / ~2,8 ms	~3–4x (± dinâmico)	~23,7 MB	~40 (15–120)	DENTRO, limite superior ≈ 0,3–0,5 p.p.
3. ORT fp32	2,8–3,1 ms	~4,0 / ~4,8 ms	~1,05–1,1x	~94,4 MB (viola)	0 (no máximo 2)	DENTRO, sem conta
4. ORT int8 dinâmico	ver abaixo					

Sobre o item 4, minha previsão mais arriscada: o quantize_dynamic do ORT deve devolver um modelo praticamente inalterado. O resultado seria ~94 MB, 0 predições mudadas e a mesma latência do item 3. O motivo é que o torch.onnx.export transforma nn.Linear com entrada 2D em nós Gemm. Até onde eu sei, o modo dinâmico só quantiza MatMul (vira MatMulInteger) e deixa o Gemm em fp32. Para conferir, basta ver o tamanho do arquivo. Se ele sair com ~94 MB, exporte de novo como MatMul + Add, por exemplo trocando o forward por x @ W.T + b. Corrigido isso, espero:

modelo com p50 de 0,5–0,8 ms e fim a fim de ~1,7 / ~2,4 ms, o mais rápido dos quatro;
artefato de ~23,7 MB;
~15–30 predições mudadas, com um risco específico. O Zen 3 tem AVX2 mas não tem VNNI. Nessa combinação, o kernel U8S8 do ORT usa vpmaddubsw, que pode saturar em 16 bits. Se as mudanças passarem de ~100, rode de novo com reduce_range=True e per_channel=True.
Por que a qualidade quase certamente cabe no orçamento

A docstring de verificacao() fala em IC de ~1 p.p. de largura com 4.000 chamados. Essa largura vale para variantes que discordam muito, como o turbo e o numba retreinados. No bootstrap pareado, a largura depende do número de discordâncias. Cada predição trocada move o macro-F1 em ~0,02–0,03 p.p. Com k discordâncias, a meia-largura do IC fica em torno de 2·√k·0,025 p.p.:

k = 10 dá ±0,15 p.p.;
k = 40 dá ±0,3 p.p.;
k = 100 dá ±0,5 p.p.

Para sair INCONCLUSIVO ou FORA, seriam precisas ~300 discordâncias ou trocas muito puxadas para um lado. Há ainda um fator a favor: com 23,6 M parâmetros para 2.400 exemplos, o modelo deve estar superconfiante, com margens grandes entre as classes, e o erro do int8 dificilmente inverte alguma. Mesmo assim, confira o f1_por_classe. Dez trocas concentradas em P1 seriam um problema que a média esconde.

O que observar em cada um
Item 1: sem fbgemm, confira torch.backends.quantized.supported_engines e defina torch.backends.quantized.engine = "onednn" antes de quantizar. Se o motor cair para qnnpack, que é lento em x86, conte com 2–3 ms no modelo e as minhas previsões deixam de valer. Também é possível que o torch.ao.quantization mostre aviso de descontinuação nessa versão do PyTorch.
Item 2: com lote 1, quantizar um vetor de 2.560 posições custa microssegundos. Então o estático não tem o que economizar em relação ao dinâmico. Em compensação, traz QuantStub/DeQuantStub, calibração e mais erro, porque a ativação usa uma escala fixa por tensor. Espero o mesmo tempo, com o estático até mais lento no oneDNN sem VNNI, e de 3 a 4 vezes mais trocas.
Item 3: confirma o diagnóstico. Trocar o runtime não altera a quantidade de bytes lida por chamado.
Qual eu levaria para produção

Eu levaria o ORT int8 dinâmico, exportado com MatMul, depois de conferir as predições mudadas. É o mais rápido e tem o menor overhead por chamada. Também dispensa o PyTorch no servidor, o que pesa numa máquina de 4 GB, já que o torch sozinho ocupa algumas centenas de MB de RAM. Além disso, a sessao_onnx já fixa as threads e desliga o spin-wait. Se a exportação com MatMul der trabalho, ou se a saturação aparecer, o PyTorch int8 dinâmico é o substituto natural: muda uma linha e tem quase o mesmo resultado. O estático não compensa, e o ORT fp32 viola o limite de 30 MB.

A ressalva que mais pode mudar a conclusão

Uma máquina de nuvem com 2 vCPU costuma ser 1 núcleo físico com SMT, e a L3 é dividida com os vizinhos. Lá o fp32 ficaria em torno de 8–10 ms. O int8 provavelmente deixa de caber na L3 e fica preso à DRAM, com 1,5–2,5 ms no modelo. O pré-processamento, com clock menor, vai a ~1,5–2 ms. Somando, o p95 fim a fim fica entre ~3 e 4,5 ms, perto do limite. Antes de prometer qualquer coisa, meça no Ryzen preso a um único núcleo físico com os dois threads irmãos, por exemplo com start /affinity 3 python ... no Windows. Nesse cenário, teste também 1 thread contra 2. Meça ainda com medir(..., entradas=b.textos_teste), porque a cauda do p95 vem dos chamados longos com log, e não do b.exemplo.

Uma observação fora do que você pediu: com ~2,5 ms por pedido num único núcleo, 400 req/s significa 100% de ocupação. O throughput do contrato vai depender do lote (curva_lote), e não só desse ganho.