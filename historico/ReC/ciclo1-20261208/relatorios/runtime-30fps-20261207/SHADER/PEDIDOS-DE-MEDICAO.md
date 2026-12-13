# Medição da tradução de shaders em 1440p

Use o mesmo `bin-v126sh\larp.exe` em todos os braços, com o mesmo driver, replacements DXR, budget de streaming e settings. Mantenha 2560×1440, DLSS Qualidade (~1707×960 antes de alinhamento), RT por hardware e FG desligado na coleta principal. Use o mesmo modelo 70%, rota e janela estável. Registre o hash do EXE, identidade do manifesto e as variáveis efetivas de cada rodada. [Harness v2](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/lote-andar2.ps1)

| Braço | `LARP_COMPACT_F16_ROUND` | `LARP_SKIP_REDUNDANT_FMINMAX_ZERO` | Cache exclusivo |
| --- | ---: | ---: | --- |
| Controle | 0 | 0 | `cache-sh-00` |
| Arredondamento f16 | 1 | 0 | `cache-sh-10` |
| FMin/FMax | 0 | 1 | `cache-sh-01` |
| Ambos | 1 | 1 | `cache-sh-11` |

Fixe `LARP_HOST_FLOAT=0` para medir os dois cortes, pois o bit 0 de HOST_FLOAT já elimina a correção de zeros em todos os FMin/FMax. Use o mesmo valor de `LARP_VEC_SMEM` nos quatro braços. Se a paridade do VEC_SMEM estiver validada, use `1` para reproduzir o recorte offline. Se estiver pendente, comece em `0`. Mantenha esses valores entre aquecimento, FPS, diagnóstico e prints.

Passe os braços ao `lote-andar2.ps1` no formato `rotulo|instancia|exe|budget|LARP_CACHE_DIR=<caminho absoluto>;LARP_HOST_FLOAT=0;LARP_VEC_SMEM=0;LARP_COMPACT_F16_ROUND=0;LARP_SKIP_REDUNDANT_FMINMAX_ZERO=0`. Em cada cache novo, replique o mesmo catálogo em `pipelines\` (`created-pipelines.bin`, `created-shaders.bin`, e as listas `drawn-pipelines.txt` e `quad-pipelines.txt` se presentes). Faça uma rodada de pré-carga completa adicionando `LARP_PRELOAD=1` por braço e confira no log `preload done, leaving` com `blobs_not_written=0`. Use tempo suficiente para a compilação fria e o flush. Depois retire `LARP_PRELOAD` do ambiente e faça uma rodada normal `-Aquecimento` com as flags de medição para registrar seu manifesto no harness. Confirme o manifesto salvo antes de executar `-ExigirManifestoQuente`. Repita rodadas com compilação de PSOs durante a janela medível.

1. Compare em ordem ABBA, com pelo menos duas passagens por estado. Use `-AndarSegundos 60 -Segundos 360` na rota andando e uma segunda dupla com `-AndarSegundos 0` para a cena parada. Compare FPS reais, p95/p99 de frame-time e ocupação/tempo da fila gráfica na mesma janela. Repita o vencedor no preset FG 3× para conferir pacing.
2. Faça repetições diagnósticas com `LARP_CARD_TIMES=1` em cada lado da dupla de interesse. Registre os ms por quadro e frequência de ocorrência de cada PSO que termina em `19acd330dacc8f32`, `2af15279e972b948`, `6539386abadf88c7`, `64ea0f3428db6a24`, `a6e15c9b7799fbf5` e `b3d05023ed08e15e`. Guarde também os dispatches `915ed81ea580a276`, `ab5455fc6abb804f` e o replacement de controle `6d7fe7745ab9c6d8`. Em particular preserve os pares mesh+PS `0a2ea81c…+19acd330…`, `29f7805f…+19acd330…`, `89a62261…+6539386a…`, `18bbb989…+2af15279…` e `fd08d25a…+2af15279…`. Compare diagnósticos entre si e tire a conclusão de FPS das rodadas sem a coleta de zonas.
3. Guarde pares de prints PNG via `-Capturas` nos mesmos tempos relativos ao carregamento e aos bipes, incluindo trechos parado e em movimento. Compare a cena/câmera, sombras, reflexos, realces, transparências, bordas, iluminação do céu e geometria. Em imagens com trajetória e estado temporal alinhados, salve diferença por pixel e recortes dos pontos divergentes. Se houver divergência temporal de DLSS ou do conteúdo animado, repita o mesmo trecho para distingui-la de uma diferença sistemática que acompanha a chave.
