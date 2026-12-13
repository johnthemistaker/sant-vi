# Porte da pilha runtime 30 FPS para v1.2.6-rc.1

A branch `local/runtime-v126` parte de `6e1c82a` e contém os 25 commits de `v1.2.4..local/runtime-r2c`, o amostrador, o trace de fases e os três commits de `local/runtime-r2c..625960a`. A branch `local/runtime-v126-tr` parte do mesmo HEAD final e adiciona os três patches de tradução.

## Commits

| Original | Local | Conflito Git | Decisão |
| --- | --- | --- | --- |
| `d59a31e` | `8e2f9fe` | Não | Cobertura já presente na RC. O cherry-pick adicionou cópia dos testes, removida em `a2d647c`. |
| `dc4517e` | `07ce4a1` | Não | `LARP_STREAM_CATEGORIES=keep` preserva limites por categoria. O padrão proporcional continua. |
| `6dd2630` | `6135b0e` | Não | `LARP_TEXHEAP_MB=32` reduz o bloco. O padrão é 64 MiB. |
| `3171927` | `565218d` | Não | `LARP_TILE_HEAPS=1` separa backing de tiles e recorre ao pool geral se necessário. |
| `d436f9e` | `f271a66` | Não | `LARP_P5_DIAG` para marcos de VRAM e scratch BAR1. |
| `ccff640` | `b032d76` | Não | `LARP_FAST_SUBRENDER_TRACK` para rastreamento TLS e com divisão de locks. |
| `57f5235` | `8b4a5ff` | Sim | Conflito no fim de host.rs. Preservados os testes DRED da RC e o parser/teste da chave. O caminho de desmapeamento da RC continua esperando os uploads de cópia. |
| `d9da68b` | `325cf4a` | Não | `LARP_SPLIT_TABLE_COUNTS` para invalidar buffers e texturas separadamente. |
| `d0f53c3` | `f06c17e` | Não | `LARP_SCRATCH_SPARE_MB` limita scratch ocioso. |
| `48b17ce` | `b3f9149` | Sim | Adaptada a zona Tracy ao execute_own especializado do #1448, com assinatura, proteção de aposentadoria e envio da RC. |
| `86d3b3a` | `edb5e82` | Não | `LARP_FEDHEAP_DIRECT` habilita escrita direta em GPU_UPLOAD. |
| `47dc9bc` | `a3b4f73` | Sim | Adaptado ao #3033. A fila assíncrona retém FenceRef desde o enfileiramento até o encaminhamento do sinal e usa a assinatura da RC. |
| `a82f062` | `b3766dd` | Não | `LARP_FAST_BIND_CACHE` usa época de buffers e memoriza views nulas por lista. |
| `f006ad3` | `88c212b` | Não | Zonas Tracy amplas para bind, stage_lists e input buffers. |
| `26c182d` | `5bd2ed6` | Não | `LARP_FEDHEAP_FAST_DIRECT` agrupa flushes WC e usa TLS quando o caminho direto está ativo. |
| `af6c7c0` | `0ca3d3c` | Não | `LARP_FAST_TABLE_REBUILD` para cache de layout e scratch local. |
| `48ecee0` | `e5deb8c` | Não | `LARP_FAST_DRAW_STATE` ainda reduz retenções de PSO/root e agrega contadores TLS. Complementa #1557. |
| `cd42455` | `719c8d0` | Não | `LARP_RECORDING_SCHED=priority` ou `split` conserva a escolha experimental de escalonamento. |
| `cb333ce` | `17b55a1` | Não | `LARP_FAST_TABLE_STANDING` reaproveita slots de tabelas transitórias completos. |
| `fbd4b0c` | `37c2c11` | Não | `LARP_FAST_BIND_USER_DATA` grava os dwords na ordem quando formam um prefixo. |
| `60b8926` | `bb7341e` | Não | `LARP_BIND_DETAIL` amplia as zonas de bind em build Tracy. |
| `341969f` | `ef6b7b5` | Não | `LARP_RT_SKIP_POSTBUILD_UAV` controla a omissão da barreira DXR repetida. |
| `a2e8478` | `766a44d` | Sim | Mantido noted_barrier do #1230 junto aos timestamps opt-in de clone/compactação DXR. |
| `794b894` | `bb701a9` | Não | `LARP_SHADER_SAVE` e `LARP_SHADER_SAVE_ONLY` habilitam dumps e seleção por hashes exatos. |
| `aae4e6e` | `f274f6e` | Sim | União das exclusões de ambiente da RC (#2667) com as quatro da pilha, preservando telemetria e relatório DXR. |
| `96713f5` | `54f3c84` | Sim | Preservadas a vida útil da imagem e a parada do watchdog do #2248. Mescladas as três variáveis do amostrador nas exclusões do manifesto. |
| `62bafb3` | `6f72a93` | Não | `LARP_PHASE_TRACE=1` instrumenta filas e entrega ordenada em build Tracy, com exclusão do manifesto. |
| `0321491` | `b9f9189` | Sim | Integrados o dreno COPY antecipado e as listas auxiliares agrupadas. Preservados o descarte de listas vazias e sua instrumentação do #1230, os testes DRED e as exclusões do manifesto. |
| `70e367d` | `b56f82b` | Não | Preservados a tipagem do contador e o ponto de antecipação após o envio de objetos de textura. |
| `625960a` | `6d9e4be` | Sim | Movidos os leitores de chave para perf_flags, preservando os testes DRED e a independência do caminho de submissão da RC. |

`a2d647c` encerra o worker do amostrador antes de liberar a imagem do título, remove a cópia redundante das regressões de headline e exclui as chaves locais que só mudam o runtime da identidade do manifesto. `9b44f55` atualiza a fixture que chama o amostrador e corrige a descrição do ponto de envio COPY. Os commits locais usam `john <local@localhost>` como committer. Os dois cherry-picks upstream do tradutor preservam seus autores originais.

## Sobreposições com a upstream

- **#1557 e `LARP_FAST_DRAW_STATE`.** A RC deduplica topologia, stencil, viewport, scissor, blend e depth bounds, e reaplica estado nos pontos exigidos. A chave local continua útil para a retenção de PSO e root signature por lista nas trocas A→B→A e para os contadores TLS. As duas atuam em custos diferentes.
- **#1230 e `LARP_BATCH_SETUP_LISTS`.** A RC pula listas vazias do título, com proteção para barreiras, queries e PIX. O lote experimental reúne barreiras reais de setup em listas auxiliares e libera o lote antes de prelúdios, listas reais e posições de fence. Preservados `skippable_after_steps`, o descarte das marcas em `cardzones` e o tratamento de HUDless. A marcação DXR `noted_barrier()` também foi preservada.
- **#1448 e present.** O `execute_own` especializado da RC manteve a nova assinatura, o protocolo de submissão e a aposentadoria de referências. A zona Tracy mede esse caminho. O COPY antecipado é exclusivo da submissão tardia do título, após `active.advance_started()` e `object_send`, e conserva `retire_release`. `LARP_OVERLAP_COPY_SEND` muda a ordem do dreno normal em relação a `texture_send`, mais adiante no mesmo `submit`.
- **#3033 e `LARP_ASYNC_SUBMIT`.** `Held::Wait`, `Held::Signal` e `Late::Signal` mantêm as referências da RC. A fila local guarda `FenceRef` até encaminhar o sinal para a fila tardia ou sinalizar diretamente.
- **#2389, #2378 e #1774.** Preservadas a normalização de scopes de barreira e a espera COPY antes dos desmapeamentos sparse. Antecipam-se apenas snapshots COPY elegíveis de objetos e buffers tomados. Readbacks ficam no dreno usual da gráfica com a correção da RC.
- **#3196 e #2493.** Mantidos os caminhos da RC para a view nula em slots com sampler e para views de buffer com zero elementos. Os novos caminhos de bind e memoização pedem verificação com essas entradas.
- **#2667 e manifesto.** A lista de exclusão mantém as chaves Tracy da RC, as chaves locais de runtime, diagnósticos e o prefixo `LARP_PHASE_`. As duas chaves da Fase 2 também foram excluídas. A identidade ainda inclui o hash do EXE e os insumos da tradução. Comparações das chaves de runtime podem reaproveitar o manifesto dentro do mesmo binário.
- **#2248 e amostrador.** O watchdog mantém a guarda da RC. A guarda nova cancela e junta o amostrador se a sessão termina antes da janela ou a execução falha ao iniciar. A captura de pilhas passou a compartilhar a leitura protegida pelo kernel e o unwinder com o amostrador.

## Riscos e validação pendente

- `LARP_EARLY_OWNED_COPY=1` exige pelo menos 1 MiB de snapshots elegíveis e o batching COPY da RC. Pode aumentar o número de listas e sinais, sobretudo se o segundo dreno ainda enviar muito trabalho. Testar sozinho antes de combinar com `LARP_OVERLAP_COPY_SEND`, `LARP_ASYNC_SUBMIT` ou FedHeap direto. O ordenamento de uploads, produtores, waits e desmapeamentos precisa de validação no dispositivo.
- `LARP_BATCH_SETUP_LISTS=1` só atua na submissão tardia. Verificar listas com barreira/query/prelúdio, real ou já liberada, e fence de fim de pipe. Comparar contagem de grupos e de fronteiras removidas com `LARP_CARD_TIMES`.
- Com `LARP_ASYNC_SUBMIT`, validar também o interleaving em que o flight já pousou quando o worker sinaliza. O fallback herdado chama `fence::set` diretamente. Conferir o despertar de uma fila que ainda tem comandos retidos neste caso.
- `LARP_FAST_DRAW_STATE` agrega contadores em lotes de 256 por thread. O log pode carregar resíduos de um intervalo para o seguinte. Validar retenção de PSO A→B→A e limpar o cache da mesma forma que a lista.
- A omissão opcional da barreira UAV em DXR, os atalhos de bind e a vetorização SMEM ainda pedem comparação visual. O release padrão permite `LARP_SAMPLER`. `LARP_PHASE_TRACE` e as zonas Tracy exigem build com a feature `tracy`.
- Compilações release provam que os binários ligam, com testes unitários e desempenho ainda pendentes. Os testes sugeridos devem passar pela trava. A sessão atual usou apenas a compilação autorizada.

| Módulo | Testes a priorizar na fila |
| --- | --- |
| `larp_gpu::host` | `overlap_copy_send_tests`, `async_submit_tests`, `late_signal_tests`, `execute_own_retirement_tests`, `sparse_tile_mappings_wait_only_before_unmaps`, `skippable_after_steps_guards_barriers_queries_and_preserves_untouched`. |
| `larp_gpu::queue` | `queued_wait_and_signal_retain_fence_until_drained_or_queue_released`, `held_pix_drains_in_strict_order_behind_fence_waits_and_signals`. Incluir liberação da última referência ao sinal enfileirado pelo worker async. |
| `larp_gpu::rt`, `larp_gpu::barriers` | `indexed_table_tests`, `live_parts_tests`, `sync_none_is_kept_only_with_no_access` e `sync_all_is_never_combined_with_other_scopes`. Comparar compactação com as chaves DXR isoladas. |
| `larp_gpu::pipeline::manifest` | `changing_runtime_settings_reuses_the_warm_manifest`, `runtime_knobs_never_name_a_description_input`, `the_environment_leaves_out_runtime_knobs`. |
| `larp::run` e `larp_loader::sampler` | `dropping_the_guard_stops_and_joins_its_worker`, `samples_a_phase_in_this_process_without_starting_a_title`, `folds_equal_stacks_and_keeps_phase_leaf_counts`. Conferir cancelamento antes do início da janela. |
| Integração R2d | Exercitar uploads de mesmo destino em ambos os drenos, retenção até a fence e uma sequência de listas setup interrompida por prelúdio ou fence. Medir as chaves isoladas no mesmo executável, com 1440p, DLSS Qualidade, RT ligado e FG desligado, conforme relatório da Fase 2. |

Referência local da Fase 2. [RELATORIO.md](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R2/RELATORIO.md)

## Builds release da fase 1

| Branch | HEAD | Tempo com a trava | Binário |
| --- | --- | --- | --- |
| `local/runtime-v126` | `9b44f55` | 37 s | [Log histórico](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126-20261208-025635.log). O controle foi reconstruído na fase 2 por causa do target compartilhado. |
| `local/runtime-v126-tr` | `4ea367f` | 68 s | [Log da fase 1](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126tr-20261208-025919.log). O rótulo foi reaproveitado na fase 2. |

Os logs históricos da fase 1 registraram `rc=0` e os SHA-256 das cópias. A leitura sintática com Rustfmt 2024 passou nos 45 arquivos Rust alterados. A seção da fase 2 registra a reconstrução do controle e do tradutor após detectar o reuso de bibliotecas no target compartilhado.

## PRs

Fase 2. Os cinco heads foram buscados anonimamente em `origin` via Git para `refs/remotes/pr/<N>`. Cada candidato de runtime parte de `local/runtime-v126` (`9b44f55`). Os autores upstream foram preservados. A comparação abaixo usa os diffs dos heads buscados.

| PR e head upstream | Branch e HEAD local | Alteração e chaves | Cache |
| --- | --- | --- | --- |
| [#2335](https://github.com/larpcity/larp/pull/2335) `1da3c20` | `local/v126-pr2335` `a89d98c` | O UAV `u252` dos contadores RT passa da memória compartilhada para DEFAULT VRAM. Sempre ligado em release quando DXR usa o buffer. O build `diagnostics` conserva a alocação compartilhada e a leitura CPU. | Tradução e replacements preservados. O manifesto quente usa a identidade do EXE. |
| [#3326](https://github.com/larpcity/larp/pull/3326) `cf4419b` | `local/v126-pr3326` `1bf0f72` | Corta submissões tardias elegíveis em até dois grupos, com peso mínimo 96. Uma submissão com corte envia o primeiro enquanto prepara o segundo. Sempre ligado no caminho elegível. `LARP_ASYNC_SUBMIT=1` conserva a fila local e deixa o corte inativo. Captura PIX também conserva o caminho sem corte. | Tradução e replacements preservados. O manifesto quente usa a identidade do EXE. |
| [#2253](https://github.com/larpcity/larp/pull/2253) `d8a71f4` | `local/v126-pr2253` `19c67b1` | Antecipa uploads COPY e seu sinal em relação a `texture_send`. O segundo commit mantém o upload de readbacks na GRAPHICS depois das texturas. Sempre ligado. Substitui `LARP_OVERLAP_COPY_SEND` neste candidato. `LARP_OPT_COPY_BATCH` ainda escolhe o dreno e `LARP_EARLY_OWNED_COPY` conserva o disparo adicional opt-in de R2d. | Tradução e replacements preservados. O manifesto quente usa a identidade do EXE. |
| [#2346](https://github.com/larpcity/larp/pull/2346) `400de05` | `local/v126-pr2346` `0be4519` | Em placas abaixo de 10 GiB, muda tamanho dos heaps DEFAULT de buffers, blocos D3D12MA de texturas e orçamento automático. Encurta para 250 ms o reclaim de chunks sparse ociosos sob pressão, de 2 s no caminho normal. `LARP_AUTO_TEXTURE_DROP=0` desliga só a redução adaptativa de detalhe, ligada por padrão abaixo de 10 GiB. A política restante é automática. Mantido o override local `LARP_TEXHEAP_MB=32` ou `64` e a separação opt-in de tiles. | Tradução e replacements preservados. `LARP_AUTO_TEXTURE_DROP` e `LARP_TEXHEAP_MB` ficam fora dos insumos de ambiente do manifesto quente, que ainda usa a identidade do EXE. |
| [#3354](https://github.com/larpcity/larp/pull/3354) `6dfc156` | `local/runtime-v126-tr` `c443f96` | Reaplica #484 e #3059 juntos no commit local `738131c`. `LARP_HOST_FLOAT=1` ativa os três bits em NVIDIA. `LARP_HOST_NVIDIA=1` identifica o alvo para a CLI offline. Mantido `703a343` como `c443f96`, com `LARP_VEC_SMEM=1` independente. Os modos começam desligados. | Identidade de tradução diferente de `v126`. A árvore inteira coincide com a variante TR da fase 1 (`c1876f1`), então a reaplicação agrupada não introduz mudança de código ou de chave de tradução em relação a ela. Alternar os modos ainda separa as entradas. |

### Integração e pontos de risco

- **#2335.** O formato e o tamanho do UAV e os offsets dos shaders estão preservados. O caminho release deixa de mapear o UAV para CPU. Conferir o buffer de contadores, os replacements RT ativos e o passe `6d7fe774…`. A alocação passa a disputar VRAM local.
- **#3326.** O planner rejeita listas duplicadas e cortes com escritas arbitrárias no sufixo, sobreposição de páginas ou refresh do mesmo shadow não carded nos dois grupos. Mantive `Host::submitted` durante o planejamento e todos os grupos, com uma reserva de aposentadoria da RC antes do lock e uma numeração de flight por grupo. O caminho síncrono solta o lock antes de `bury`. As referências de fence de #3033 e o descarte de listas intactas do #1230 continuam presentes. Um grupo a mais pode aumentar sinais e retenção. Verificar os waits de fim de pipe, o uso de recursos entre grupos, copyback e p99.
- **#2253.** Nos dois caminhos de batching, a COPY sinaliza antes de `texture_send`, os readbacks continuam depois na GRAPHICS e #2378 ainda põe os unmaps sparse atrás de COPY. O `early_owned_send` original da R2d permanece. Conferir o primeiro consumidor, as transições de mips e os handoffs de tile, inclusive com batching desligado e com readback de objetos na mesma submissão. `behind_copies` continua no envio dos grupos.
- **#2346.** O orçamento automático usa 46% do limite a partir de 7 GiB e abaixo de 10 GiB, e 38% abaixo de 7 GiB, com piso de 1 GiB limitado à metade de `min(orçamento do processo, VRAM física)`. Um orçamento explícito mantém prioridade. O head remove `LARP_TEXHEAP_BLOCK_MB` apesar do assunto do commit. Preservei a chave local `LARP_TEXHEAP_MB` como override sobre os tamanhos automáticos de 16/32/64 MiB e o tamanho real para contabilidade de heaps. Reclaim ainda exige zero usuários e usa o caminho de espera de #2378. Vigiar VRAM compartilhada, recarga de tiles, pressão de RAM e nitidez móvel.
- **#3354.** A diferença em relação ao TR anterior é de histórico e autoria. O mesmo lowering e hash efetivo estão na árvore final. Verificar o sinal de zero, NaNs, denormais, `med3`, `legacy_mul` e a fronteira de endereços de VEC_SMEM. Nenhum dos PRs de runtime entrou no TR, que serve como candidato isolado de shader.
- **Combinado.** `local/v126-prs` (`16ddc90`) reúne #2335, #3326, #2253 e #2346. O merge preservou a trava de grupos e o registro de aposentadoria, o sinal COPY antes das texturas, os readbacks depois delas e a espera COPY no reclaim de tiles. Os PRs de heap/escalonamento podem interagir com os contadores DXR pela pressão de VRAM. A inspeção cobre os caminhos de código. A execução combinada ainda precisa de comparação visual e de fences.

### Braços A/B em 1440p

Usar `LARP_RESOLUTION=2560x1440;LARP_FRAME_GENERATION=off`, DLSS Qualidade, DXR ligado, mesmos perfil Series, save, cache aquecido por braço, driver, clocks e configuração de texturas. Rodar ambos os roteiros por braço e alternar a ordem. [r10-parado-camera-fixa.txt](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r10-parado-camera-fixa.txt) · [r9-andar-camera-fixa.txt](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r9-andar-camera-fixa.txt)

| PR | A | B | Observar |
| --- | --- | --- | --- |
| #2335 | `bin-v126` release | `bin-v126pr2335` release | Tempo de `6d7fe774…`, fila gráfica, VRAM local e imagem DXR. |
| #3326 | `bin-v126` | `bin-v126pr3326` | Gap entre listas, ociosidade da fila, quantidade de envios, p99. Nos dois, deixar `LARP_ASYNC_SUBMIT`, `LARP_BATCH_SETUP_LISTS`, `LARP_EARLY_OWNED_COPY` e `LARP_OVERLAP_COPY_SEND` em `0` para isolar o corte. |
| #2253 | `bin-v126` com `LARP_OVERLAP_COPY_SEND=0` | `bin-v126pr2253` | Tempo atrás da COPY, fila gráfica e textura/readback no mesmo quadro. Manter `LARP_EARLY_OWNED_COPY=0` e batching igual nos dois. Repetir com A em `LARP_OVERLAP_COPY_SEND=1` para distinguir a variante local da ordem upstream dos readbacks. |
| #2346 | `bin-v126`, pool fixo com `--stream-budget` | `bin-v126pr2346`, mesmo pool e `LARP_AUTO_TEXTURE_DROP=0` | Recusas de streaming, pico/mínimo de VRAM, nitidez e p99. Primeiro compare com orçamento e detalhe comuns. Depois, em outra dupla com orçamento automático, meça a política de orçamento. Meça redução de detalhe em passada própria. |
| #3354 | `bin-v126tr`, `LARP_HOST_FLOAT=0`, `LARP_VEC_SMEM=0` | Mesmo EXE, `LARP_HOST_FLOAT=1`, `LARP_VEC_SMEM=0` | Aquecer cache próprio por braço, comparar imagem e PS `19acd330…` e `2af15279…`. Para VEC_SMEM, faça outra dupla com float `0` e altere apenas a vetorização. |
| Combinado | `bin-v126` | `bin-v126prs` | Só interpretável depois dos isolados. Em B adote o mesmo pool fixo e `LARP_AUTO_TEXTURE_DROP=0` do ensaio de streaming. Anotar frame time e contadores de memória/filas em ambos os roteiros. |

Para todos os braços, registrar p50/p95/p99, FPS renderizados, 1% low, hitches e eventuais DRED. A validação atual é revisão estática e compilação pela fila. Os roteiros, os testes unitários, a paridade em GPU e os benchmarks ficam para a rodada de medição.

Inventário local. [ACHADOS.md](/C:/ReC-relatorios/_work/runtime-30fps-20261207/UPSTREAM/ACHADOS.md)


### Builds verificados da fase 2

| Branch | HEAD | Tempo com a trava | Artefatos |
| --- | --- | --- | --- |
| `local/runtime-v126` | `9b44f55` | 90 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126-20261208-032446.log) |
| `local/v126-pr2335` | `a89d98c` | 100 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2335/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2335/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126pr2335-20261208-031124.log) |
| `local/v126-pr3326` | `1bf0f72` | 107 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr3326/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr3326/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126pr3326-20261208-031908.log) |
| `local/v126-pr2253` | `19c67b1` | 104 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2253/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2253/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126pr2253-20261208-033351.log) |
| `local/v126-pr2346` | `0be4519` | 103 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2346/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126pr2346/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126pr2346-20261208-033535.log) |
| `local/v126-prs` | `16ddc90` | 103 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126prs/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126prs/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126prs-20261208-033719.log) |
| `local/runtime-v126-tr` | `c443f96` | 109 s | [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126tr/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126tr/larp.pdb) · [log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126tr-20261208-032616.log) |

Todos os builds acima terminaram em release com `rc=0` pelo `build-larp.ps1 -Alvo v126`. Os logs registraram `larp-gpu` e `larp-shader` compilados a partir do worktree correspondente. Os SHA-256 dos EXEs exportados conferem com os logs e constam no `RESUMO.txt`. O diff e a leitura sintática do combinado passaram.

A primeira tentativa de rebuild de `v126tr` encontrou `E0425` depois de o Cargo reutilizar `larp-shader` do target compartilhado. A partir daí, usei `CARGO_ENCODED_RUSTFLAGS=-Cmetadata=larp_<rótulo>_<HEAD>` por candidato para separar as bibliotecas Rust no mesmo `-Alvo v126`. Também reconstruí o controle `bin-v126` no mesmo `9b44f55`. A verificação estática do EXE confirma o marcador de HOST_FLOAT no tradutor e a ausência dele no controle reconstruído. [Log da tentativa inicial](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126tr-20261208-031710.log)
