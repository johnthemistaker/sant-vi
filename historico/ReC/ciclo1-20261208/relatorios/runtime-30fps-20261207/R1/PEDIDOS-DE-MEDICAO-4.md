# Fase 4 — Pedidos de medição

## Cenários e controle

Usar o mesmo save 70%, 1920×1080, DLSS Qualidade, FG off, DXR ativo, texturas `full`, mesmo INI e cache aquecido. Fixar 8 workers de gravação no primeiro lote. Reusar a mesma identidade de build para cada A/B e salvar hash, máscaras e flags efetivas. Fazer nova rodada de aquecimento se o manifesto mudar. Separar coleta de desempenho release da coleta Tracy e ETW.

| Roteiro | Duração | Janela de desempenho | Janela Tracy de diagnóstico |
|---|---:|---|---|
| `r7-parado-pos-ligacao.txt` | 340 s | 230–335 s, após a ligação | `-Tracy '250,8'` para zonas coarse. `-Tracy '250,3'` para `LARP_BIND_DETAIL=1`. |
| `r6-andar-cidade.txt` | 240 s | 178–212 s, dentro dos 175–215 s de movimento | `-Tracy '190,8'`. `-Tracy '190,3'` com detalhe de bind. |

Se a cidade carregar fora da janela ou a ligação persistir, registrar o evento e repetir. Usar `-AndarSegundos 0` para os dois roteiros. Fazer A–B–A e alternar a ordem na repetição para separar ganho de variação dos controles. Guardar p50, p10 FPS, p95/p99 e máximo de frametime, total acima de 50 e 100 ms, misses/stalls de PSO, filas de storage, aparecimento tardio de texturas, áudio e capturas de iluminação, sombras, partículas, UI e geometria. [Roteiro r7](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r7-parado-pos-ligacao.txt) · [Roteiro r6](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r6-andar-cidade.txt) · [Harness](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/lote-andar.ps1:4)

## Braços exatos

Configuração comum `C = LARP_RESOLUTION=1920x1080;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1`. Fixar explicitamente os valores da tabela e limpar outras flags experimentais herdadas. O switch de perfil detalhado fica ausente nos braços release.

| Ordem | Braço | Somar a C | Pergunta |
|---|---|---|---|
| 1 | `ctl` | `LARP_FAST_TABLE_REBUILD=1` | Controle R1b com todos os knobs anteriores. |
| 2 | `table-off` | `LARP_FAST_TABLE_REBUILD=0` | Isolar as contagens/custo por chamada do rebuild com o mesmo executável e fora da ligação. |
| 3 | `standing` | `LARP_FAST_TABLE_REBUILD=1;LARP_FAST_TABLE_STANDING=1` | Limite prático de reutilização no slot. Medir `stage_lists` exclusivo e rebuild separado. |
| 4 | `userdata` | `LARP_FAST_TABLE_REBUILD=1;LARP_FAST_BIND_USER_DATA=1` | Testar o preenchimento em uma passagem e a zona `draw: bind user data`. |
| 5 | `preexist-bind` | `LARP_FAST_TABLE_REBUILD=1;LARP_FAST_BIND_CACHE=1` | Reavaliar o A/B do memo de buffers e da validade de vistas nulas com a R1b fixa. Controle repetido obrigatório. |
| 6 | `storage6` | `LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6` | Reduzir concorrência medida sem aplicar o patch de afinidade. Conferir streaming andando. |
| 7 | `priority` | `LARP_FAST_TABLE_REBUILD=1;LARP_RECORDING_SCHED=priority` | Isolar prioridade de gravação com afinidade natural. |
| 8 | `split` | `LARP_FAST_TABLE_REBUILD=1;LARP_RECORDING_SCHED=split` | Comparar contra `priority` com o mesmo número de workers. Uma máscara rejeitada ou fallback em log invalida o braço de isolamento. |
| 9, condicional | `split-storage6` | `LARP_FAST_TABLE_REBUILD=1;LARP_RECORDING_SCHED=split;LARP_DSTORAGE_WORKERS=6` | Medir se o split só progride com menor pool de storage. Comparar com `storage6`. |

Medir primeiro `ctl` × `table-off` no mesmo build Tracy de `local/runtime-r1c`, com zonas adicionais desligadas. Separar chamadas, µs/chamada, ms/quadro de rebuild na P1 e fração de quadros em que ela fecha. No lote release, priorizar o A/B de `ctl` × `storage6` quando houver janela para dois braços. Em seguida, perfilar `ctl` × `userdata` com `LARP_BIND_DETAIL=1` nos dois. Registrar resultados dos knobs individuais antes de combinar vencedores. Para uma inspeção curta de contadores de listas atuais, carregar um diagnóstico separado com `LARP_CARD_TIMES=1` ou build diagnostics. Nunca usar essa coleta para aprovar FPS.

### Knobs existentes e cuidados de interpretação

- `LARP_CORES=fast` é o padrão. Nesta topologia uniforme abrange os mesmos 12 lógicos do processo e registra que não há amarra. `free` isola o modo de placement se a topologia mudar. `title` não implementa a separação pedida no 8400F, pois seu mapeamento exige um núcleo físico para cada um dos 14 processadores lógicos do console. [Placement](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1c/crates/larp-hle/src/modules/placement.rs:232)
- `LARP_DSTORAGE_WORKERS` controla os workers abaixo de normal. No caso de queda do throughput em 6, medir 8 antes de tentar 4. Comparar áudio, leituras atrasadas, estabilidade do cenário andando e contagens de fila. `DARNER_DSTORAGE_WORKERS` é alias e só vale na ausência de `LARP_DSTORAGE_WORKERS`. [Storage](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1c/crates/larp-hle/src/modules/dstorage.rs:505)
- `LARP_PRELOAD_THREADS` e `LARP_PRELOAD_CPU` limitam o pool PSO. `LARP_PIPELINE_HOLD_PRIORITY=below` muda a prioridade durante a espera no menu. Medir somente se um novo perfil mostrar PSO ativo na janela ou se a pergunta for tempo de carga. `LARP_XMA_PRIORITY=0` permite testar o decodificador em prioridade normal no lugar do padrão 1 se ETW mostrar disputa com áudio. Usar braço isolado e conferir cortes no som. [PSO](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1c/crates/larp-gpu/src/pipeline/make.rs:1949) · [Áudio](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1c/crates/larp-hle/src/modules/audio.rs:1234)

### Confirmar núcleo físico e pilhas

No Windows, coletar uma janela WPR/ETW com perfil de **CPU** e verificar no ETL a presença de CSwitch/ReadyThread e amostragem com pilhas. Usar o mesmo intervalo pós-ligação em `ctl`, `priority` e `split`. Em CPU Usage (Precise), atribuir CPU lógico, prioridade efetiva, tempo em Ready, tempo executando e migrações por TID Windows. Usar a topologia do host para casar irmãos SMT. Identificar os workers de gravação pelo ponto de entrada nativo do worker/stack do callback e casar timestamps da captura. Identificar storage, PSO e relay pelos nomes das threads e pilhas. A exportação CSV Tracy usa IDs da captura. Se o mapeamento com o TID Windows não puder ser confirmado, registrar a lacuna antes de atribuir disputa física. A amostragem das pilhas permite estimar código nativo e camada dentro dos 6,96 ms sem zona na P1. A janela existente sozinha só estabelece sobreposição. [Limites do cliente Tracy](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1c/crates/larp-tracy/Cargo.toml:15)

Aprovar `split` somente com prioridade e máscaras confirmadas, sem queda de streaming, sem novo bloqueio por produção atrasada e com ganho de parede repetido. O split pode concentrar I/O/inflate em dois lógicos e deixa oito gravadores em cinco núcleos físicos. Monitorar também P30 e P78 para verificar migração do caminho crítico. A diferença de FPS precisa sobreviver às repetições sem detalhe Tracy. [Análise da fase](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/DESENHO.md)
