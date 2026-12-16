# Auditoria Técnica: `ka1qux/clancy-larp` (`v1.8.6` `694b91f3`..`HEAD` `12728795`) vs `Sant-VI Next` (`bff2f560`)

- **Escopo verificado em código real**:
  - Repositório auditado (clone `--no-checkout` em `S:/Sant-VI-dev/engenharia/next/onda1/clancy`): `ka1qux/clancy-larp`, tags até `v1.8.6` (`694b91f3cf3ef78b61a2016183ec058e9651b765`) e `HEAD` (`12728795a85de45a3a2eb4e4688a9ebda81ed81e`).
  - Alvo de comparação (somente leitura): `S:/Sant-VI-dev/engenharia/next/src` (`bff2f56059ff8acf1b2131ad4d9c686aecc11186`).
  - **Delta `694b91f3..12728795` (9 commits)**: **0 alterações em `crates/` ou `shaders/`** — exclusivamente scripts de lista de apoiadores (`tools/donors.py`, `tools/donors-*.txt`), automação Discord (`tools/release_discord.py`, `.github/workflows/`), `README*.md` e `.gitignore`. Toda a superfície técnica relevante encerra em `v1.8.6` (`694b91f3`), com a última onda de commits de engine em `v1.8.3`–`v1.8.4` (`05231d08`..`a0f12ef7`).
- **Critério estrito da Onda 1**: paridade visual e de simulação estrita, **zero** alteração em chaves de cache DXIL / root signature / PSO / warm manifest, risco baixo-médio, aplicável cirurgicamente.

---

## 1. Averiguação dos 7 Eixos Obrigatórios

### 1.1 Definição de `CPU preparing` (~5 ms vs ~12 ms alegados)

Verificação direta em `host.rs` de ambos os repositórios:

- **Fórmula idêntica nos dois repositórios** (`clancy-gpu/src/host.rs:10882,11175,11283,14935,15213` vs `larp-gpu/src/host.rs:10343,10730,10858-10859,14435,14698`):
  - A linha de log `{cpu:.1} ms preparing: copies {copy_ms:.1} ms {copy_mb:.1} MB` lê `SUBMISSION_US[0] / 1000.0 / frames`.
  - `SUBMISSION_US[0]` acumula `(prepared - started).saturating_sub(settled)` dentro de `Host::submit`.
  - **O que ESTÁ incluído em `started..prepared`**:
    - `AskOnce` (write-watch), loop de passos adiados (`Step::Refresh`/`Copy`/`Fill`/`Run`/`Host`/`HostRead`), prelúdios/barreiras, `pieces_send`, `texture_send`, uploads de `bufobj` com lock aberto, `small_send` + `heap_send` (unificados em `small_and_heap_send` no Clancy), `signal_copies`, `sparse::send`, `card_before` e `sends_signal`.
  - **O que NÃO está incluído em `preparing`**:
    - Espera pelo `SUBMIT_LOCK` (`copystat::Submitter::lock`);
    - `settle` de flights em voo e `sweep` antes de `started` (`copystat::Submitter::before`), além de `object_send` (e `pool_init_send` no Clancy);
    - Qualquer tempo de `settled` (esperas/copy-back no meio da preparação);
    - `Touch::of`, `behind_copies`, `ExecuteCommandLists` (`send_groups`), pós-submit (`After`) e gravação das command lists nas threads do jogo.
- **Por que os números divergem (~1,2–5 ms no Clancy vs ~12 ms ou ~20 ms em relatos)**:
  1. **Armadilha de build `diagnostics` documentada pelo próprio Clancy** (`24b947ff`, `PERF_PLAN.md`): em build `diagnostics`, os contadores e verificações inflam o lado CPU drasticamente (~20 ms/frame na thread de submit e GPU aparentemente ~75% ocupada); em **release** (`CLANCY_SUBMIT_TIMES`), a submissão cai para ~0,22 ms (~2 ms/frame). Comparar `preparing` entre builds com flags/features diferentes invalida a leitura.
  2. **Defaults diferentes de uploads diretos via ReBAR (`GPU_UPLOAD`)**:
     - No **Clancy**: `CLANCY_FED_MAPPED=1` (`25f21397`, reduziu `preparing` de 2,4 → 1,4 ms/frame na RX 7800 XT), `CLANCY_BUFOBJ_MAPPED=1` (`b7352bf0`, reduziu `preparing` de 1,65 → 1,22 ms/frame e espera de copy queue de 0,33 → 0,003 ms/frame) e `CLANCY_OPT_COPY_BATCH=1` (`small_and_heap_send` + `copy_send_refs`) são **ON por padrão**.
     - No **Sant-VI (`bff2f560`)**: versões **mais seguras** (compatíveis com `submitahead`, com rastreamento por faixa `COPY`/`DIRECT`) **JÁ EXISTEM** em `crates/larp-gpu/src/heapfeed/direct.rs` (`LARP_HEAP_DIRECT`) e `crates/larp-gpu/src/shadow/objdirect.rs` (`LARP_OBJECT_DIRECT`), **porém estão OFF por padrão**! Sem eles, todo `heap_send` + `small_send` passa por staging/copy queue dentro da janela `started..prepared`.
  3. **Arquitetura de submit**: o Clancy **não** tem `submitahead.rs` nem `host/sendprep.rs` (send-as-prepared); o Sant-VI tem ambos, e em `larp-gpu/src/host.rs:10378-10391` + `10630-10689` executa drenos antecipados (`heap_send`, `pieces_send`, `small_send`) **dentro** de `started..prepared` (enquanto no Clancy não há `sendprep`).
  4. **Bug de contabilidade no sub-contador `copies {copy_ms}` (`PREPARING[0]`)**: no `src` (`larp-gpu/src/host.rs:13525-13526`), `PREPARING[0]` conta em **microssegundos** e usa `fetch_sub(summed - elapsed)` após `wide_for_each`, corrompendo/distorcendo leituras quando dois flushes paralelos se sobrepõem ou ocorrem junto ao swap da linha de frame. O Clancy portou `7ee4935f` (`larp #4909`), contando em nanossegundos e somando wall-time via `count_wide_wall` (com teste `preparing_tests`).

---

### 1.2 Opacity Micro-Maps (OMM) e RTX 5060 Ti

- **SHAs**: `568d8d1f`, `91683c8f`, `c15d581a`, `7bb85016`.
- **Arquivos no Clancy**: `clancy-gpu/src/rt_hw.rs`, `rt_omm_bake.rs` (1.952 linhas + `rt_omm_bake/bake.dxil` 9,2 KB), `rt.rs` (+467), `draw.rs` (+731), `pipeline/host.rs` (+267), `pipeline/manifest.rs`, `shader_cache.rs`, `clancy-shader/src/emit/{omm.rs,omm_bake.rs,rayquery.rs,by_hash.rs}`.
- **Comportamento na RTX 5060 Ti (Blackwell, `0x10de:0x2d04`/`0x2d05`)**:
  - `rt_hw::omm_by_default(vendor, device)` (`7bb85016`) desliga OMM por padrão em NVIDIA `< 0x2600` (RTX 30/Ampere, que anuncia DXR 1.2 via driver mas não possui hardware OMM e regrediu tempo de GPU em `#144`).
  - Na **RTX 5060 Ti** (`>= 0x2600`, DXR Tier 1.2 + hardware OMM nativo), ficaria **ON por padrão** em modo 4-state (`OmmMode::Bake`, com fallback para teste de alfa em micro-triângulos mistos; 2-state via `CLANCY_RT_OMM_FORMAT=2` sacrifica paridade visual).
- **Por que está BLOQUEADO na Onda 1 (vai para Onda 2)**:
  1. **Altera chaves de cache PSO mesmo no modo padrão**: `pipeline/host.rs:1060-1081` passa `tag = "omm"` para `super::blobs::name("compute", &root_blob, &[dxil(0)], tag)` e ativa `D3D12_PIPELINE_STATE_FLAG_RAYQUERY_ALLOW_OMM_PRE_SM69` (`0x80`), exigindo Agility SDK 1.620+.
  2. No modo `replace`/`experimental`, **altera DXIL e chaves de cache/manifesto** (`clancy-shader/src/emit/rayquery.rs:43` `RAY_FLAG_FORCE_OMM_2_STATE`, `pipeline/manifest.rs:570` `CLANCY_RT_OMM=1`).
  3. Superfície grande (~4.700 LOC, pipeline próprio de bake compute + hooks em draws/BLAS) — exige validação em GPU e ciclo próprio de cache na **Onda 2**.

---

### 1.3 Async Compute

- **Clancy (`694b91f3`) NÃO implementa async compute real em D3D12**:
  - Em `crates/clancy-gpu/src/queues.rs:82`: `pub(crate) const COMPUTE_TYPE: D3D12_COMMAND_LIST_TYPE = D3D12_COMMAND_LIST_TYPE_DIRECT;` — as filas de compute do título são apenas mapeadas para uma **segunda fila `DIRECT`**.
- **Sant-VI (`bff2f560`) JÁ está à frente**:
  - `crates/larp-gpu/src/queues.rs:88-118` já implementa `LARP_ASYNC_COMPUTE=1` (**default ON**), criando fila real `D3D12_COMMAND_LIST_TYPE_COMPUTE`, alocadores/listas compute e sanitização de barreiras.
- **Veredito**: **nada a portar** do Clancy em async compute.

---

### 1.4 Filas D3D12 e Escalonamento

- **Sincronização de filas D3D12**:
  - **Lacuna crítica no `src` (`0149d095`)**: em `larp-gpu/src/sparse.rs:53-54` e `527-528`, o `src` só sinaliza `host.geometry_tiles_sent()` em **novos mapeamentos** de chunks, assumindo explicitamente *"An unmapping needs no such wait"*. Quando um chunk ocioso de um buffer vivo é desmapeado para `NULL` na fila gráfica, escritas posteriores da **copy queue** em outros chunks do mesmo buffer reservado correm contra o `UpdateTileMappings` (D3D12 message 1047 / device removed). Clancy `0149d095` corrige em 5 linhas sinalizando o fence também em unmaps de `Class::Geometry`. **→ Onda 1**.
  - **Já presentes no `src`**: ordenação cross-queue RT (`b194d52c` / `#5507`), `PERFORM_UPDATE` + barreiras UAV intra-batch (`04e81dc3` / `#5464`), `LARP_OPT_RELEASE_HELD` (`queue.rs:416`), esperas limitadas com checagem periódica de device removed (`#3372`).
- **Prioridade das threads de gravação (`9be9ccfc`, `CLANCY_RECORD_PRIORITY`)**:
  - Ausente no `src` (`larp-gpu/src/list.rs:964-973`). No PC, threads de gravação de command lists compartilham núcleos com job threads do jogo que rodam em `THREAD_PRIORITY_HIGHEST`, sendo preemptadas durante a gravação do frame. `9be9ccfc` (52 linhas em `list.rs`, `perf_flags.rs`, `audio.rs`) eleva threads que chamam `list::reset` e o decodificador XMA para `THREAD_PRIORITY_HIGHEST` (nunca rebaixa). Medido pelo Clancy: **+11% FPS** em CPU-bound 4 cores (35,6 → 39,7 FPS, 16 runs), paridade estrita. **→ Onda 1**.
- **Unificação de envios na copy queue (`CLANCY_OPT_COPY_BATCH`: `small_and_heap_send` + `copy_send_refs`)**:
  - No `src`, `host.rs` já possui `PreludeSends` coalescido + dreno antecipado (`10378-10391`) + `submitahead`. Unificar em `small_and_heap_send` exige adaptação cuidadosa para não quebrar o contrato de `PreludeSends` nem `LARP_HEAP_DIRECT` cut-order. **→ Onda 2**.

---

### 1.5 Barreiras

Quatro correções reais de barreiras no Clancy estão **ausentes** no `src` (`bff2f560`):

1. **`df5c08d2` (`clancy-gpu/src/list.rs:1046-1102`) — Lifetime em barreiras Aliasing/UAV**:
   - No `src` (`larp-gpu/src/list.rs:1017-1020`), `host_barrier` retorna o ponteiro cru `copy.texture.as_raw()` / `twin.as_raw()` **sem chamar `list.keep(...)`**. Se o título liberar o objeto antes da lista executar, a GPU executa barreira de aliasing/UAV em recurso já destruído (UAF / `0x887A0006`). Correção de ~15 linhas. **→ Onda 1**.
2. **`f903b8d7` (`clancy-gpu/src/resource.rs`, `host.rs`) — Clamp de subresource range em barreiras e `record_twin_copy`**:
   - No `src` (`larp-gpu/src/host.rs:2641-2650` e `resource.rs`), `sub[2] + sub[3]` / `sub[0] + sub[1]` pode dar overflow quando o título passa "todos os restantes" a partir de mip/slice > 0, e `sub[1] == 0` passa `sub[0]` sem validar contra `[mips, slices, planes]`. Clancy centraliza em `resource::subresources_named`. **→ Onda 1**.
3. **`6944a2dd` + `848fdc1f` (`CLANCY_ALIAS_INIT`) — Inicialização DISCARD de texturas `placed` no alias pool**:
   - D3D12 exige clear/discard/copy antes do primeiro uso de RT/DSV `placed` (não `committed`). Clancy mediu **12/62 device losses → 0/25** (`p = 0.012`) em budget 8 GB. No `src`, quando `LARP_ALIAS_TILED=1` (default em GPUs suportadas) o pool usa recursos reservados/tiled, mas no fallback `placed` (`LARP_ALIAS_TILED=0` ou hardware/Wine sem tiled) o risco permanece integralmente. **→ Onda 1** (aplicar no caminho `placed` do `poolheap.rs`, baixo custo: ~25–30 barreiras uma única vez por layout).
4. **`524e4fe8` (`CLANCY_POOL_ZEROS=clear`) — Clear para zero de RTs do alias pool lidos sem escrita após DISCARD**:
   - Quando o jogo tira um RT compartilhado de `UNDEFINED+DISCARD` direto para leitura em shader sem escrever todos os texels, no PC lê lixo do membro anterior do heap (blocos coloridos no focus view / franjas na água). O modo `clear` (apenas RTs, sem cópias pesadas de UAVs) custa ~1–3% apenas nos alvos afetados e restaura **paridade visual com console**. (O modo `all` custou -21% FPS e deve ficar opt-in/off). **→ Onda 1 (sob flag `LARP_POOL_ZEROS`, default `clear` apenas quando alias pool está compartilhado)**.

---

### 1.6 VRAM e Alocadores

- **O que o `src` (`bff2f560`) JÁ possui (não duplicar!)**:
  - `poolheap.rs`: `LARP_ALIAS_TILED` (`#5693`, 64 KiB tiled), `LARP_RESIDENCY_ALIAS_POOL` (`HIGH` residency priority, default ON), `LARP_ALIAS_OVERLAP_LIMIT`, `is_shoreline_float_pair` (`#443`).
  - `texheap.rs` + `d3d12ma/`: pools separados por tamanho/uso + pool de alinhamento 4 KiB + compactação/relocação (`#5691`) + `LARP_TEXTURE_ALLOC_INFO_CACHE` + `LARP_TEXHEAP_FAST_SEARCH` (`g_LarpTlsfNarrowSearch`).
  - `heaps.rs:514`: `trim_idle_card_spare()` (equivalente ao `CLANCY_SPARE_TRIM`, já presente!).
  - `ownedslab.rs`: heaps compartilhados de 16 MiB para cópias owned (já presente!).
  - `mips.rs:3320`: `_mm256_stream_load_si256` (AVX2 streaming loads de memória WC — superior ao `movntdqa` SSE4.1 `c7548042` do Clancy!) e `Memory::for_read` já fora do lock (`mips.rs:902`).
- **O que FALTA no `src` com alto impacto direto em VRAM/estabilidade**:
  1. **`4434c3fc` (`descriptor.rs`, `descriptor/stage.rs`, `resource.rs`) — Liberar `Kept` views imediatamente em `Resource::drop`**:
     - Verificado em `larp-gpu/src/descriptor/stage.rs:2245` e `resource.rs:2643-2652`: `stage::forgot` no `src` apenas zera `e.key` e deixa `Kept::texture` (com `Arc<HostTexture>` segurando a textura em VRAM!) vivo até o sweep ocioso; além disso, `Resource::drop` chama `descriptor::forget` **depois** de aposentar `made`.
     - `4434c3fc` libera os `Kept` views fora de `VIEWS.lock()` na hora (evitando deadlock de ordem de locks) e chama `descriptor::forget` **antes** de soltar `made`. **Reduz retenção morta de VRAM em streaming intenso sem custo de cache ou visual**. **→ Onda 1**.
  2. **`da609f05` (trecho `texevents.rs:1197-1201`) — Devolver `q.bytes` de textura liberada durante leitura**:
     - Verificado em `larp-gpu/src/texevents.rs:1197-1200`: quando `settle(...)` falha (`READ_RELEASED`), `counted` não é subtraído de `q.bytes`, fazendo a fila de upload parecer cheia e forçando uploads da thread de texturas para o dreno síncrono no submit até o próximo drain! Patch de 3 linhas. **→ Onda 1**.
  3. **`36f87afa` (`D3D12MemAlloc.cpp:4875`) — Inicializar `nextListIndex`/`prevListIndex = m_ListsCount`**:
     - O `src` já tem `g_LarpTlsfNarrowSearch`, mas ainda inicializa ambos em `0`, podendo re-varrer a lista `lowest` quando vazia; `36f87afa` é polimento trivial de 2 linhas sobre o que já existe. **→ Onda 1**.
  4. **`270aaa68` (`CLANCY_COPY_SLAB=0`)**:
     - Permite desativar `ownedslab` em placas 8 GB sob pressão extrema de VRAM (escape diagnóstico/emergencial de 10 linhas). **→ Onda 1 (opcional, opt-out)**.
  5. **VRAM para Onda 2**: `29a40ee1` (`CLANCY_ALIAS_REUSE`: reuso de heaps do alias pool em troca de modo de upscaler — útil para fallback `placed`, menos crítico com `LARP_ALIAS_TILED` mas importante em 8 GB quando `placed`), `097e806e` (`CLANCY_PACK_COPIES`: empacotar cópias <= 192 KiB em heaps de 256 KiB, -430 MB VRAM em AMD/<=10 GB), `CLANCY_RESIDENCY_PRIORITY` geral (prioridades `HIGH`/elevada/`LOW` em RTs committed, UAVs e uploads além do alias pool).

---

### 1.7 Mitigação de `device removed` (`v1.8.3` e adjacentes)

A release `v1.8.3` do Clancy (`05231d08`..`a9bd0495`) foi uma bateria focada de mitigação de `0x887A0005` / `0x887A0006` (TDR / GPU page fault / D3D12 invalid state). Cruzando **commit por commit** com `bff2f560`, **9 de 11 correções estão AUSENTES no `src`**:

| SHA Clancy | Causa de `device removed` / corrupção | Status no `src` (`bff2f560`) |
|---|---|---|
| `05231d08` | Root CBV não vinculado (lixo/fault), view heap não setado (tabela sem zeros), VB/IB view maior que o buffer host (OOB na GPU), falha de alocação do buffer de zeros presa para sempre no `OnceLock` | **AUSENTE** (`draw.rs:4046-4075`, `shadow.rs:4827`) |
| `50eb1f7a` | Desenho de retângulos lê vértices de `pieces` no submit após bloco do `pager` já ter sido devolvido/descomitado | **AUSENTE** (`pager.rs:750-756`, `pieces.rs:1002`) |
| `df5c08d2` | Barreira Aliasing/UAV referencia textura/depth twin sem `list.keep` (UAF na GPU se o título der Release antes do execute) | **AUSENTE** (`list.rs:1017-1020`) |
| `f903b8d7` | Subresource range de barreira/cópia de depth twin faz wrap em `sub[0]+sub[1]` ou passa índice OOB para `CopyTextureRegion` | **AUSENTE** (`host.rs:2641-2650`, `resource.rs`) |
| `0149d095` | Unmap de chunk ocioso (`sparse`) não sinaliza fence para a copy queue (corrida D3D12 msg 1047) | **AUSENTE** (`sparse.rs:53-54,527`) |
| `04766f2a` | `Shadow` com lado card é publicado em `BUFFERS` antes de entrar em `CARDED` (escrita concorrente atrasa 1 submit → GPU lê dados velhos) | **AUSENTE** (`shadow.rs:5342,5817`) |
| `00aa1ce0` | Dispatch RT sobre TLAS ainda não construído trava driver AMD (`0x887A0006`) nos primeiros frames com cache frio | **AUSENTE** (`rt.rs`) |
| `5134114a` | FSR FG chamado com dispositivo já removido ou imagem vazia gera AV nulo dentro da DLL da AMD mascarando o `device removed` | **AUSENTE** (`fsrfg.rs:284`) |
| `a9bd0495` | Views sem dono (cap 1M) sofrem evicção FIFO cega em sessões longas, quebrando views ainda usadas ao voltar a uma área | **AUSENTE** (`descriptor.rs:875`) |
| `cfb21b3f` | Pedido de shadow que começa abaixo da faixa de `pieces` e invade-a cria janela sobre páginas reservadas não mapeadas | **AUSENTE** (`shadow.rs:4711,4767`) |
| `07f1de2b` | Diagnóstico/helper `tdr` (`TdrDelay`/`TdrDdiDelay` + dica no log após device removal) | **AUSENTE** (ferramenta auxiliar; baixa prioridade) |

---

## 2. Plano de Portagens — Onda 1 (Alta Prioridade, Paridade Estrita, Zero Mudança de Cache DXIL/Root/PSO)

Ordenado por **impacto / retorno por linha de código**:

| # | Item / SHA Clancy | Arquivos / Funções (Clancy → Sant-VI `src`) | Impacto Principal | Dependências | Riscos |
|---|---|---|---|---|---|
| **1** | **Hardening GPU v1.8.3 — Barreiras, Sparse & Lifetimes**<br>`df5c08d2`, `f903b8d7`, `0149d095`, `04766f2a`, `cfb21b3f` | `list.rs` (`host_barrier` → `list.keep`), `resource.rs` (`subresources_named`) + `host.rs` (`record_twin_copy`), `sparse.rs` (`send` → `geometry_tiles_sent` em unmap), `shadow.rs` (`CARDED.push` antes de publicar em `BUFFERS`; `pieces::meets`) + `pieces.rs` (`meets`) | Elimina 5 causas diretas de `0x887A0006` / UAF / D3D12 msg 1047 / page fault em memória reservada | Nenhuma (auto-contido, ~130 LOC total) | Muito baixo. Verificar em `shadow.rs` se `CARDED.lock()` antes de `BUFFERS.write()` não inverte ordem de lock em nenhum outro callsite (em `card_dirty` `CARDED` não toma `BUFFERS`). |
| **2** | **Hardening GPU v1.8.3 — Root/VB/IB Zeros & Rect LivePiece**<br>`05231d08`, `50eb1f7a` | `draw.rs` (root CBV unbound → `zeros()`, unset view heap → tabela zeros 8 MiB sob demanda, clamp VB/IB a `shadow.left`, drop draw se IB 0 bytes), `shadow.rs` (`zeros()` com retry por frame após falha OOM), `pager.rs` (`pieces::released` antes de `blocks.remove`/`give`), `pieces.rs` (`LivePiece::read`, `readable_live`) | Elimina leituras OOB/lixo em root views, VB/IB e vértices de retângulos reciclados; evita "morte permanente" após 1 OOM no `zeros()` | Nenhuma (~240 LOC) | Baixo. Em `pager.rs`, respeitar ordem de locks documentada: lock do `pager` → lock de `pieces` (`LivePiece::read` não pode chamar `pager`). |
| **3** | **Liberação Imediata de Views em `Resource::drop` + Refund de Upload**<br>`4434c3fc`, `da609f05` (parte `texevents.rs`) | `descriptor.rs` (`forget` coleta entradas e solta `Kept` fora de `VIEWS.lock()`), `descriptor/stage.rs` (`forgot` / drop imediato de `Kept::texture`), `resource.rs` (`Resource::drop`: chamar `descriptor::forget` antes de aposentar `made`), `texevents.rs` (`read_late`: subtrair `counted` de `q.bytes` em `READ_RELEASED`) | **VRAM + Stutter**: devolve texturas host imediatamente à memória de vídeo em vez de aguardar idle sweep; impede entupimento falso da fila de upload | Nenhuma (~65 LOC) | Baixo. Atenção estrita à ordem de lock em `4434c3fc` (liberar `Kept` **após** dropar `VIEWS.lock()`). |
| **4** | **Prioridade de Threads de Gravação + XMA**<br>`9be9ccfc` (`CLANCY_RECORD_PRIORITY`) | `larp-gpu/src/list.rs` (`raise_recording_thread` em `reset`), `larp-gpu/src/perf_flags.rs`, `larp-hle/src/modules/audio.rs` (default prioridade XMA `HIGHEST` quando ativo) | **CPU FPS**: +11% FPS em cenários CPU-bound (impede preempção por job threads do jogo durante recording) sem cortar nada de qualidade/simulação | Nenhuma (~52 LOC), toggle via env var | Muito baixo. Garantir que o decodificador XMA suba junto (como no commit original) para não regredir áudio em CPUs <= 8 cores. |
| **5** | **Alias Pool `placed` Init & Zeros**<br>`6944a2dd` + `848fdc1f` (`ALIAS_INIT`), `524e4fe8` (`POOL_ZEROS=clear`) | `barriers.rs` (`discard_whole` + clear de RTs lidos após DISCARD), `poolheap.rs` (`to_init`/`take_to_init`), `host.rs` (`pool_init_send`), `resource.rs`, `shadow.rs` | Elimina `device removed` no início do mundo em 8 GB quando usando alias pool `placed` (12/62 → 0/25) e corrige blocos coloridos/franjas em RTs descartados e lidos sem escrita | Adaptar ao `PreludeSends` e ao caminho `placed` vs `LARP_ALIAS_TILED` do `src` | Baixo-Médio. Manter `POOL_ZEROS` em modo `clear` apenas (nunca `all` por padrão, que custa ~20% FPS); limitar `pool_init_send` a texturas realmente `placed` em alias pool compartilhado. |
| **6** | **Indirect Dispatches em Partes Dinâmicas (>1440p)**<br>`fdd6c9d9` + `a0f12ef7` (`INDIRECT_PARTS`) | `indirect.rs` (`parts_for(output)` substituindo `SPLIT = 2` no shader interno de clamp: 2 até 1440p, 3 em 3440×1440, 4 em 4K, até 8), `larp-core` (`OUTPUT_SIZE`), `perf_flags.rs` | Corrige final gather de luz indireta truncado acima de 2560×1440 sem pagar penalidade de 8 partes em <= 1440p (-3 ms P99 vs fixo em 8) | Nenhuma mudança em cache de shaders do título (é apenas o helper HLSL interno do `indirect.rs`) | Muito baixo. Confirmar que `OUTPUT_SIZE` reflete o tamanho de render/output efetivo antes da primeira compilação do `Clamp`. |
| **7** | **Guards AMD RT Unbuilt, FSR FG Dead Device, Ownerless LRU & Contadores**<br>`00aa1ce0`, `5134114a`, `a9bd0495`, `7ee4935f`, `36f87afa` | `rt.rs` (`skip_unbuilt` default AMD, `in_structure_memory`, `walks_unbuilt`), `fsrfg.rs` (`device_lost()` + guard imagem vazia), `descriptor.rs` (second-chance LRU em ownerless views), `host.rs` (`PREPARING[0]` em ns + `count_wide_wall`), `D3D12MemAlloc.cpp` (`nextListIndex/prevListIndex = m_ListsCount`) | Evita TDR em AMD com cache frio, evita crash falso na DLL FSR ocultando `device removed`, evita perda de views em sessões longas e corrige medição de `copies` no `preparing` | Nenhuma (~190 LOC combinados) | Muito baixo. `00aa1ce0` deve ficar gated por `is_amd()` + env var override exatamente como no Clancy. |

---

## 3. Já Presentes ou Superados no `Sant-VI Next` (`bff2f560`) — Não Portar

Verificado diretamente em código no `src`:
- **Async Compute real**: `src` já possui `LARP_ASYNC_COMPUTE=1` default ON (`larp-gpu/src/queues.rs:88-118`); Clancy só tem fila Direct secundária.
- **Uploads diretos em `GPU_UPLOAD` (ReBAR)**: `src` já possui `LARP_HEAP_DIRECT` (`heapfeed/direct.rs`) e `LARP_OBJECT_DIRECT` (`bufobj.rs` + `shadow/objdirect.rs`) com sincronização de cortes compatível com `submitahead` — superiores em segurança aos `CLANCY_FED_MAPPED`/`CLANCY_BUFOBJ_MAPPED`, apenas desativados por padrão (ver Onda 2 para promoção após benchmark).
- **Patch de loops `clzero` em Intel**: já existe em `larp-loader/src/console_insn.rs` (`LARP_PATCH_CLZERO`).
- **Streaming loads de upload WC (`mips.rs`)**: `src` já usa AVX2 `_mm256_stream_load_si256` (`mips.rs:3320`, `#6555`), mais rápido que o SSE4.1 `c7548042` do Clancy, e já aloca `Memory::for_read` fora do lock (`mips.rs:902`).
- **VRAM / Heaps / Residency**: `src` já tem `LARP_ALIAS_TILED`, `LARP_RESIDENCY_ALIAS_POOL`, `LARP_ALIAS_OVERLAP_LIMIT`, `is_shoreline_float_pair`, `texheap` por classe/4 KiB + compactação `#5691` + `LARP_TEXTURE_ALLOC_INFO_CACHE` + `LARP_TEXHEAP_FAST_SEARCH`, `heaps::trim_idle_card_spare` e `ownedslab.rs`.
- **Otimizações e estabilidade de CPU/RT/Descriptors**: `src` já tem `LARP_OPT_RELEASE_HELD`, `LARP_OPT_VIEW_MIRROR`, `null_for_retired` (incluindo melhoria Vodka `ed6e3296`), `rt.rs` `#5464` (`PERFORM_UPDATE`), `#5507` (`Touch` cross-queue RT), `#5470` (`retire` fora de `BUFFERS.write`), `#3372` (bounded card waits).

---

## 4. Onda 2 (Separados: Mudança de Cache/PSO/DXIL, Arquitetura Maior ou A/B em GPU)

1. **DXR 1.2 Opacity Micro-Maps (`568d8d1f`, `91683c8f`, `c15d581a`, `7bb85016`)**:
   - **Motivo**: altera chave de cache PSO (`blobs::name` com tag `"omm"` + flag `0x80` Agility 1.620) e, no modo replace, altera DXIL/shader cache (`rayquery.rs`, `manifest.rs`); ~4.700 LOC. Alto potencial na **RTX 5060 Ti** (hardware OMM nativo em 4-state), mas estritamente Onda 2.
2. **Ativação por padrão (A/B em GPU) de `LARP_HEAP_DIRECT` e `LARP_OBJECT_DIRECT` já existentes no `src`**:
   - O Clancy obteve grande queda de `preparing` e espera de copy queue habilitando `FED_MAPPED` + `BUFOBJ_MAPPED` por padrão em GPUs com ReBAR (`GPU_UPLOAD`). No `src`, a infra já está pronta e `submitahead`-safe — só falta validação/benchmark A/B em GPU (incluindo pressão de VRAM em 8 GB, pois `BUFOBJ_MAPPED` consome até ~700 MB–1 GiB de VRAM mapeada).
3. **Batching unificado de cópias (`CLANCY_OPT_COPY_BATCH`: `small_and_heap_send` + `copy_send_refs`)**:
   - Requer reconciliação com `PreludeSends`, dreno antecipado e `submitahead` do `src`.
4. **Otimizações de VRAM adicionais**:
   - `097e806e` (`CLANCY_PACK_COPIES`: sub-alocação 4× em heaps de 256 KiB para cópias ≤192 KiB; grande ganho em AMD e placas <10 GB).
   - `29a40ee1` (`CLANCY_ALIAS_REUSE`: reuso de heaps de alias pool ao trocar modo de upscaler no modo `placed`).
   - `CLANCY_RESIDENCY_PRIORITY` geral (`HIGH`/elevada/`LOW` em RTs committed, UAVs e staging buffers além do alias pool).
5. **CPU/Contenção a validar em Windows D3D12 (Clancy só validou alguns sob Proton/RTX 5090 ou ainda opt-in)**:
   - `121046a2` (`CLANCY_OPT_FENCE_WAIT`: detour em `+0x4FB0AD0` com `WaitOnAddress` — requer validação por build do jogo), `b51bd24a` (`CLANCY_DYNAMIC_CHUNK` + `loose()` lock-free), `CLANCY_COPY_MEMO`, `CLANCY_TEXTURE_AT_CACHE`, `CLANCY_DESCRIPTOR_STRIPES`, `CLANCY_OPT_LIST_REUSE`, `06c4b354` (`#5930` wrap de dynamic descriptor run — verificar se o alocador dinâmico do `src` compartilha o mesmo bug).
6. **Shader translator / cache epoch (`08e6e7a0`, `6f51d4dd` `MEMORY_40BIT`, `a6bc3e56` `CLAMP_HDR`, `270d9294` `RT_TMIN`, `CLANCY_HOST_FLOAT`, `CLANCY_LOOP_EXIT`, `CLANCY_JOIN_EDGES`)**:
   - Todos alteram DXIL ou chave de cache de tradução — estritamente fora da Onda 1.
7. **Diagnósticos úteis sem urgência**: `24b947ff` (`CLANCY_SUBMIT_TIMES` em release), `07f1de2b` (`clancy tdr` helper), `f11ea082` (`sessionwatch`).

---

## 5. Cortados / Não Portar

- **Mudanças de qualidade / simulação (cortadas por regra)**:
  - `62d294d9` (`CLANCY_CROWD_DENSITY`, `CLANCY_TRAFFIC_DENSITY`: detours alterando densidade de NPCs/tráfego — viola paridade de simulação).
  - `3a83cc32` / `771a27a0` (override/hold de object detail distance / LOD), `21d23272` (sliders de render/grass/texture distance), `ec87b2ff` (preset weak-PC), `CLANCY_TEXTURE_DETAIL` (rebaixar mips), `CLANCY_RT_OMM_FORMAT=2` (2-state OMM perde paridade visual).
  - `586fced6` / `b5979b92` (alterar orçamento automático de streaming 2800 → 3000 MB sem validação conjunta com o pager do `src`).
- **Regressões medidas ou no-ops confirmados pelo próprio Clancy**:
  - `CLANCY_OPT_SKIP_UNTOUCHED_LISTS` (`9e098060`: +3–4 ms/frame mais lento na RX 7800 XT).
  - `CLANCY_ALLOCATOR=mimalloc` (+0,7–1,0 GB commit sem ganho de FPS).
  - `CLANCY_PRIORITY=above_normal` / `CLANCY_MMCSS=1` (`97c8c12a`: sem ganho medido).
  - `CLANCY_POOL_ZEROS=all` (-21% FPS em 8 GB).
  - `CLANCY_NO_LIVE_QUADS` / `CLANCY_DEFER_DISCARDS` / `CLANCY_COHERENT_VIEWS` (compilação AMD de dezenas de minutos a >1 hora + mudam cache DXIL).
  - `da52d475` (`CLANCY_RT_FAST_TRACE`: revertido no próprio Clancy).
- **Fora de escopo de engine**:
  - Todo o redesign do launcher, páginas UI, localização, lista de apoiadores/PIX/Discord (`694b91f3..12728795`, `55d95307`, `deb4c00c`, `b5dda251`), mod de controles nativos, store offline (`536f1ed4`), downloader de versões DLSS (`1a07b456`) e branding Clancy.
