# R1 — Desenho da Arquitetura de CPU para ≥ 30 FPS Reais em 1080p

**Meta:** ≥ 30 FPS reais (≤ 33,3 ms/quadro, p10 ≥ 27 FPS, p99 ≤ 50 ms, zero quadros > 100 ms) na cidade densa (save 70%) em 1080p DLSS Qualidade (render 1280×720), FG off, DXR ligado, `texture_detail=full`, com **paridade visual total**.  
**Base de código:** `local/otim-p5` (`703a343`, e equivalente runtime `d0f53c3` sem alterar `crates/larp-shader`).  
**Hardware alvo:** Ryzen 5 8400F (6C/12T, CCD único Zen 4), 1×32 GB DDR5-6000, RTX 5060 Ti 8 GB (ReBAR / `D3D12_HEAP_TYPE_GPU_UPLOAD` suportado), Windows 11.  
**Estado dos dados no momento deste desenho:** os lotes Tracy 0.14.1 (`*-tracy-*`) e P5 (`*-p5-*`) ainda estão na fila do coordenador (`sombra-oficial` rodando às 19:41). Este documento separa estritamente **fatos verificados no código e nos logs reais** (`171412-cena70` release 1080p FG off + `170953-rec4-balanced` diagnósticos + `P2-cpu`) de **estimativas/hipóteses** que serão travadas pelo perfil Tracy.

---

## 1. Fluxo Exato de Um Quadro na CPU (Código `local/otim-p5`)

A tabela abaixo mapeia cada estágio do quadro do início do tick até o pouso na GPU, com `arquivo:linha`, thread dona, locks tomados e se bloqueia a linha crítica do título (**Síncrono**).

| # | Estágio | Arquivo:linha | Thread | Síncrono no quadro do título? | Locks / Contenção / Custo verificado |
|---|---|---|---|---|---|
| 1 | **Início do tick / Reflex** | `apps/larp/src/hooks.rs:1063`, `crates/larp-gpu/src/reflex.rs:387-425` | `title: main/update` | Sim | Em cidade densa (`171412`), `Reflex sleep = 0,0 ms` (só limita em menu 60 FPS). |
| 2 | **Anúncios de escrita no graphics heap (`heapfeed`)** | `apps/larp/src/heap_events.rs:179`, `crates/larp-gpu/src/heapfeed.rs:634-708` | Workers do título + `update` + `render` | **Sim (no chamador)** | **Fato (`170953`):** `5.410` chamadas `WriteBack` + `88,6` `TransientRelease` + `161,3` `Material` + `113,0` `RecordPool` + `122,0` `InstanceLists` = **~5.900 aquisições/quadro do mutex global `FEED`** (`heapfeed.rs:238`), mantendo o lock por **4.158 µs/quadro (4,16 ms)** + cópia de **28,25 MB/quadro** para arenas `UPLOAD` em RAM. |
| 3 | **Despacho das fases de gravação (`subrender`)** | `apps/larp/src/subrender.rs:607-640, 106-160` | `title: render` → 8 workers `subrender` (0–4 nativos + 5–7 expandidos) | **Sim** | Workers 5–7 chamam `track_cell` e `shadow_view` via `SRWLOCK` global (`TRACK`/`SHADOW_VIEWS` na v1.2.4; otimizado por P5 `0002` `LARP_FAST_SUBRENDER_TRACK=1`). 100 setters reexecutam inline no chamador para índices 5–7. `async_compute` do título é desligado (`subrender.rs:794`). |
| 4 | **Reset de listas de comando** | `crates/larp-gpu/src/list.rs:956-990` | 8 workers `subrender` | Sim | ~87 listas/quadro (`170953:67`). Limpa `uploads`, `State::reset()`, `host.reset()`. |
| 5 | **Gravação de draws/dispatches (`State::bind`, tabelas, memória, barreiras)** | `crates/larp-gpu/src/list.rs:2134-2390`, `crates/larp-gpu/src/draw.rs:3237-3553`, `5172-5695`, `7271-7450`, `crates/larp-gpu/src/barriers.rs:601` | 8 workers `subrender` | **Sim (paralelo em 8 threads; a cauda do último worker entra no caminho crítico)** | **Fato (`170953`):** ~8.400 draws + dispatches, `12.197` stage binds de tabelas (`26.050` view tables, `10.402` listas transientes construídas, `93.313` entradas), **`45.829` chamadas a `readable()`** (das quais **`24.982` = 54,5% são `of_nothing`/`OTHER`!**), **`10.502` buscas globais em `shadow::find`** (`4.599` `root_srv` + `3.635` `ExecuteIndirect`), `74.392` `hold_copy` (`65.862` repetidos). |
| 6 | **Close de listas** | `crates/larp-gpu/src/list.rs:948-955`, `crates/larp-gpu/src/fillclose.rs:90` | 8 workers `subrender` | Sim | Fecha `ID3D12GraphicsCommandList`. `fillclose` faz 0 fills no close (`1.079` de 0,15 MB ficam para o submit por estarem fora do transient pool). |
| 7 | **`ExecuteCommandLists` → `submit_cut` → `execute_late` → `Host::submit`** | `crates/larp-gpu/src/queue.rs:758-810, 288-366`, `crates/larp-gpu/src/host.rs:9879-9950, 10047-10569` | **`title: submits` (1 thread serial!)** | **Sim (100% SÍNCRONO no chamador!)** | **Fato (`171412` release):** **`8,0 ms/quadro` (`preparing`)** em ~10 submissões/quadro sob o lock global `self.submitted` (`host.rs:10070`). Executa: `detach` → `run_deferred` (`1.062` `Step::Fill` = 0,14 MB; `0` refreshes; `0` snapshots) → `texture_send` → `open_uses` → `small_and_heap_send` (**`4.938` `CopyBufferRegion` do `heapfeed` + `381` pieces + `84` owned**) → `signal_copies` → `sparse::send` → `card_before` → `Touch::of` → `behind_copies` (`8,1/8,1` waits na `copy_queue`) → `ExecuteCommandLists` + `Signal` D3D12 → empurra `Flight` para `LINE`. |
| 8 | **`Queue::Signal` / `Queue::Wait`** | `crates/larp-gpu/src/queue.rs:952-1027` | `title: submits` | Sim | ~7,9 signals/quadro enfileiram `Late::Signal` em `LINE` (`host.rs:6182`). |
| 9 | **`Present` → `Host::present`** | `crates/larp-gpu/src/queue.rs:1168-1290`, `crates/larp-gpu/src/host.rs:14910-15155` | `title: presents` | **Sim** | Drena `WAITING` (`release_held_at_present`), grava lista de cópia/DLSS, chama `execute_own` (toma `self.submitted`!), chama `IDXGISwapChain3::Present(0, flags)` (~0,46 ms médio no DXGI). |
| 10 | **Pouso e reciclagem (já assíncronos)** | `crates/larp-gpu/src/host.rs:6356-6480` | `larp-relay`, `larp-land`, `larp-late-wait`, `larp-reaper` | **Não (assíncrono)** | `larp-relay` espera fences D3D12, executa `relay_land` (~4,3 ms/quadro em `170953`, fora da thread do título), sinaliza fences do título e acorda `larp-land` para resetar listas pousadas. |

---

## 2. Onde Provavelmente Vai Cada ms dos ~45 ms (1080p FG off)

Base medida (`171412-cena70`, release v1.2.4, 1080p DLSS Q, FG off, cidade densa 8–10k draws): **45,3 ms/quadro** (22,1 FPS P50), GPU ~74% (**~33,5 ms**), `preparing` **8,0 ms**. Precisamos cortar **≥ 12 ms do caminho crítico de CPU** (45,3 → ≤ 33,3 ms).

| Bloco no caminho crítico de CPU | Tempo (ms/quadro) | Status | Evidência / O que depende do Tracy |
|---|---:|---|---|
| **`Host::submit` (`preparing`) na thread `title: submits`** | **8,0 ms** | **Fato medido (release `171412`)** | Diretamente medido pelo meter (`SUBMISSION_US[0]`). Não inclui espera pelo lock `self.submitted` nem `Host::present` (~0,5–1,0 ms). **Alvo direto de `LARP_ASYNC_SUBMIT` + `LARP_FEDHEAP_DIRECT`.** |
| **Cauda crítica das 8 recording threads (`subrender` + `draw.rs` + `barriers` + `rt`)** | **~16–22 ms** | **Estimativa (aguarda Tracy 0.14.1)** | Em `170953` (build diag), `draws' tables` soma 89,5 ms nos 8 workers (~11 ms/worker se perfeitamente balanceado, mas muito mais se houver cauda longa nos workers 5–7 ou em fases com poucos workers ativos). Parte em `170953` são checks `#[cfg(feature = "diagnostics")]` (`34k` `texture_check`, `28k` `resolved_check`, `24k` `repeat_checked`); **o Tracy em release-like (`--profile tracy`) vai dar o tempo real sem esses checks.** |
| **`heapfeed::written` (mutex global `FEED` + 28,25 MB memcpy + contenção)** | **~2–5 ms no caminho crítico (4,16 ms de lock somado)** | **Fato de lock (`170953`) / Estimativa de parede (aguarda Tracy com Commit 1)** | `170953:75` mede `4.158 µs/quadro` com o lock `FEED` segurado durante os ~5.900 anúncios. Sem zona Tracy em `heapfeed::written` hoje → **Commit 1 adiciona a zona.** |
| **Simulação do título + orquestração de fases + `pager` (`VirtualAlloc`/`Free` 1,36 ms) + `ReadProcessMemory` (`1.478` syscalls)** | **~10–16 ms** | **Estimativa (aguarda Tracy 0.14.1)** | `170953:85` mede `1,36 ms` em commits/decommits da arena do pager; `170953:24` mede `1.478` leituras via kernel (`7,0 MB`). O restante é lógica nativa do executável do jogo (update, culling CPU, física, IA, render graph). |

> **Conclusões que dependem diretamente do Tracy 0.14.1 (quando chegar em `*-tracy-*`):**
> 1. **Qual thread fecha os 45 ms:** se `title: submits` está bloqueando `title: render` por 8 ms inteiros (então `LARP_ASYNC_SUBMIT=1` devolve quase os 8 ms cheios), ou se parte dos 8 ms já sobrepõe a simulação do quadro seguinte (então devolve 3–6 ms).
> 2. **Quanto da cauda de gravação é `larp-gpu` (`draw.rs`/`shadow::find`/`readable`/`barriers`) vs código nativo do título:** define quanto `LARP_FAST_BIND_CACHE=1` + P5 `0002`/`0004` + flags v1.2.4 vão cortar na prática.
> 3. **Se `heapfeed::written` causa contenção real no caminho crítico dos workers/update** (visível assim que a zona do Commit 1 for capturada).

---

## 3. Veredito Técnico Sobre as 4 Hipóteses do Briefing

### Hipótese 1 — Tradução e submissão desacopladas do título (Pipelining)
Dividimos em duas metades com vereditos opostos:

- **1A. Submissão assíncrona em thread dedicada (`larp-submit`) — APROVADA (ALTO IMPACTO, PROTOTIPADA EM `0003`):**
  - `queue::execute` (`queue.rs:758`) → `submit_cut` (`queue.rs:288`) → `host.execute_late` (`host.rs:9879`) já **desanexa** os `HostList` (`crate::list::detach`) antes de executar, mas roda os **8,0 ms** de `Host::submit` **síncronos** no chamador!
  - O que em `Host::submit` realmente lê memória viva mutável do título? Apenas:
    1. `Step::Fill` (`1.062` cópias de constantes = **0,14 MB total/quadro** ≈ 0,1 ms!) e `at_close.run(false)`;
    2. `l.take_open_uses()` → `shadow::object_written()` (buffer objects sob write lock aberto);
    3. Passos raros que exigem ordenação síncrona contra `LINE` (`Step::Refresh` = **0/quadro**, `Step::Exact` = **0/quadro**, `Step::Run`, `Step::HostRead`, `Step::Copy`, ou `Step::Fill` colidindo com escrita shader em voo = **0/quadro** em `170953:16`).
  - **Tudo o resto** (`texture_send`, `small_and_heap_send`, `sparse::send`, `card_before`, `Touch::of`, `behind_copies`, `ExecuteCommandLists`, `Signal` D3D12, `LINE.push`) opera **100% em buffers já copiados ou objetos D3D12 do host**!
  - **Solução:** fazer o pré-snapshot mínimo (`Step::Fill` + `open_uses`, ~0,1–0,2 ms) na thread do título e despachar `(lists, order, queue, after)` para um FIFO dedicado **`larp-submit`**. `Queue::Signal` também entra no mesmo FIFO (`AsyncOp::Signal`) para manter ordem exata com `late_signal`; `Present`, `Wait`, `settle_now`, `late_met` e `drain_held` drenam o FIFO (`flush_async_submit()`).

- **1B. Gravação de "registro bruto" (deferred recording) com tradução um quadro atrás — DESCARTADA PARA ESTA CPU (6C/12T):**
  - **Motivo 1 (saturação de 6 núcleos):** o jogo já roda em **78,6%–89,7% de CPU** nas 12 threads lógicas (`P2-cpu:66`) com 8 recording threads do próprio título. Deslocar `draw::State::bind` para outra piscina de threads **não elimina ciclos de CPU** — pelo contrário, adiciona serialização/desserialização de `8.400` draws + cópia de `93.313` descritores de 32 bytes (**~3 MB/quadro**) por causa das tabelas transientes sobrescritas a cada quadro (`draw.rs:5542`), agravando contenção nos 6 núcleos físicos.
  - **Motivo 2 (alternativa superior):** em vez de mover o trabalho de `draw.rs` para outra thread, **eliminamos** o trabalho redundante direto na fonte (Hipóteses 2 e 3 abaixo), reduzindo os ciclos totais nos 6 núcleos!

### Hipótese 2 — Cache de estado de draw entre quadros
- **Veredito parcial (Fato verificado em `170953:53,55,65`):**
  - **Por que um cache ingênuo "draw idêntico entre quadros" NÃO entrega grande ganho:** o `larp` já faz cache permanente de views entre quadros em `descriptor/stage.rs` (`43.238` hits/quadro vs só `6` criações/quadro!) e carry-over de tabelas transientes em `draw.rs:5546` (`6.738` de `10.402` listas carregam `23.478` entradas, mas apenas `594` listas saem sem nenhuma palavra mudada porque os offsets de CBV no transient heap mudam a cada quadro/draw!).
  - **ONDE ESTÁ O VAZAMENTO GIGANTE DE CACHE NO BIND PATH (APROVADO E PROTOTIPADO EM `0004`):**
    1. **Bug arquitetural de invalidação em `State::memo` (`draw.rs:635-641`) e `CopyMemo` (`descriptor/host.rs:2705`):** ambos invalidam **todo o cache de buscas `shadow::find`** sempre que `descriptor::stage::seq()` avança. Porém `texevents.rs:1462` e `resource.rs:2961` chamam `stage::changed()` **215,9 vezes/quadro** por eventos de **textura** que jamais alteram o mapa de buffers de `shadow::find`! Resultado medido (`170953:55`): `State::memo` tem apenas **9,7% de acerto** (`1.134` hits vs **`10.502` buscas globais** em `shadow::find` — `4.599` `root_srv` + `3.635` `ExecuteIndirect`!). Separar `stage::buffer_seq()` (só incrementado por `shadow.rs`, `pieces.rs`, `bufobj.rs`) + ampliar `MEMO_SLOTS` de 64 para 256 elimina **~8.000–9.500 buscas globais em `shadow::find` por quadro**.
    2. **24.982 chamadas/quadro a `readable()` desperdiçadas em views vazias (`of_nothing`):** `170953:49` mostra `24.982` de `45.829` asks (`54,5%`!) caindo em `OTHER` (`draw.rs:7294`: `stage::of_nothing(view)` → `Some(Steady::Any)`). Como `Steady::Any` mapeava para `Lasts::Counts`/`Lasts::Buffers` em vez de `Lasts::List`, toda vez que `buffers_emptied`/`textures_emptied` avança, o bind revalida dezenas de milhares de slots nulos. Promover `Steady::Any` para `Lasts::List` + `owned_read`/`owned_write` elimina essa revalidação por toda a vida da lista.

### Hipótese 3 — Coerência de memória mais barata (`GPU_UPLOAD` / ReBAR direto)
- **Veredito: APROVAÇÃO MÁXIMA — MAIOR MUDANÇA RADICAL DE COERÊNCIA (PROTOTIPADA EM `0002`):**
  - **Descoberta crítica em `170953:49,75,77`:** a coerência baseada em `write-watch` / `Step::Refresh` já é **0/quadro** na v1.2.4 graças ao `heapfeed` e `owned_sends`! Os "39–45 ms de asks" medidos pela P2 em `170953` eram na verdade o custo de **`readable()`** (`45.829` chamadas, 54,5% `of_nothing` + checks de diagnóstico) — **não** `GetWriteWatch`!
  - O gargalo **real** de coerência na v1.2.4 hoje é o **`heapfeed` por `copy_queue`**:
    - `Pool::FedHeap` ocupa **592 MiB** em `D3D12_HEAP_TYPE_DEFAULT` (`shadow.rs:2093`, `host.rs:15989`).
    - A cada quadro, **~5.900 anúncios** tomam o **mutex global `FEED`** por **4,16 ms**, copiam **28,25 MB** para RAM (`UPLOAD` staging), enfileiram **`4.938` cópias individuais**, e no `Host::submit` gravam **`4.938` `CopyBufferRegion`** na `copy_queue` (**91,4%** de todas as cópias da `copy_queue`!), forçando `8,1/8,1` submissões da `graphics_queue` a esperarem a `copy_fence`!
  - **Arquitetura radical (`LARP_FEDHEAP_DIRECT=1`):**
    - A RTX 5060 Ti já tem `GPUUploadHeapSupported == TRUE` (`host.rs:15762`) e o próprio `larp-gpu` já cria buffers `GPU_UPLOAD` com `ALLOW_UNORDERED_ACCESS` (`host.rs:15739`).
    - Alocar o heap de `Pool::FedHeap` (`LEAD + 592 MiB`) em **`D3D12_HEAP_TYPE_GPU_UPLOAD`** (`Host::uav_buffer_in_heap_mapped`), mapear o buffer principal uma única vez na CPU (`DIRECT_PTR`), e publicar `cards_own` (2–4 faixas, atualizadas 1×/quadro no flip) num **seqlock 100% lock-free**!
    - Cada `heapfeed::written(addr, len)` passa a ser **zero lock**, **zero staging**, **zero `CopyBufferRegion`**, **zero `copy_queue` sync**: um único `copy_known` direto para VRAM via ReBAR + `_mm_sfence()`!
    - **Custo extra de VRAM:** **0 MiB** (substitui os 592 MiB `DEFAULT` por 592 MiB `GPU_UPLOAD` no mesmo pool LOCAL, e ainda libera ~64–128 MiB de arenas `UPLOAD` em RAM!).
    - **Nota sobre os `1.478` syscalls `ReadProcessMemory`/quadro (`170953:24`):** ficam mapeados como alvo da Fase 2 de R1 caso o Tracy mostre custo relevante em `read_title` / `safecopy` fora do `heapfeed`.

### Hipótese 4 — Escalonamento em 6 núcleos / 12 threads (Ryzen 5 8400F)
- **Inventário de threads ativas em jogo (`git grep thread::Builder`):**
  - Título: `main/update`, `render/submits`, `presents`, **8 `subrender` workers**, áudio/streaming (~138 threads totais, ~11–12 ativas por quadro).
  - `larp`: `larp-relay`, `larp-land`, `larp-late-wait`, `larp-value-wait`, `larp-textures`, `larp-reaper` (below normal), `larp-dstorage` (até 12 below normal, ~0,67 ativo em média), `larp-pipelines-0..8` (9 below normal, ociosas com cache quente), `larp-xma` (above normal), e agora **`larp-submit`** (1 thread nova quando `LARP_ASYNC_SUBMIT=1`).
- **Implicação prática no 8400F (6C/12T):**
  - Como `larp-submit` usa 1 thread lógica dedicada para absorver os ~8 ms de `Host::submit`, testar **`LARP_SUBRENDER_WORKERS=6` e `7`** (e `5` com async compute nativo) junto com `LARP_ASYNC_SUBMIT=1` reduz a oversubscription nos 6 núcleos físicos sem necessidade de patch novo (chave já existente em `subrender.rs`).
  - `larp-submit` não usa spin-loop: bloqueia em `Condvar` quando a fila está vazia, consumindo 0% de CPU ociosa.

---

## 4. Arquitetura Proposta, Riscos e Plano de Prova

### Pilares implementados em `local/runtime-r1`

| # | Commit | Patch | Flag (default OFF) | Ganho alvo (hipótese) | Riscos & Mitigações |
|---|---|---|---|---|---|
| 1 | `b296984` | [0001-tracy-add-coarse-CPU-critical-path-zones-for-heapfee.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0001-tracy-add-coarse-CPU-critical-path-zones-for-heapfee.patch) | *(ativo apenas em `--features tracy`)* | **0 ms** (visibilidade total de `heapfeed::written`, `take_for_send`, `send`, `subrender::run_phases`, `present: execute_own` e `draw: rebuild table list` no Tracy coarse). | Zero em release (`larp_tracy::zone!` compila para no-op). |
| 2 | `c8d3479` | [0002-gpu-add-LARP_FEDHEAP_DIRECT-lock-free-GPU_UPLOAD-wri.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0002-gpu-add-LARP_FEDHEAP_DIRECT-lock-free-GPU_UPLOAD-wri.patch) | `LARP_FEDHEAP_DIRECT=1` | **~2–5 ms CPU** (zera 4,16 ms de lock `FEED` + elimina gravação de 4.938 `CopyBufferRegion` no submit) + **corta 91% dos `CopyBufferRegion` e 50% do tráfego `copy_queue`**. | **Risco 1:** driver recusar `CreateHeap(GPU_UPLOAD)` de 592 MiB → fallback automático para `DEFAULT` + `copy_queue` com `tracing::warn!`. **Risco 2:** visibilidade de escrita WC → `_mm_sfence()` após escrita e antes do `ExecuteCommandLists` na `graphics_queue`. **Risco 3:** `cards_own` desatualizado → seqlock `Acquire`/`Release` com fallback ao lock se >8 faixas. **Risco 4:** performance de leitura GPU em `GPU_UPLOAD` vs `DEFAULT` → medir `LARP_CARD_TIMES=1` (em RTX 5060 Ti ReBAR ambos são GDDR7 L1). |
| 3 | `2ef32e9` | [0003-gpu-add-LARP_ASYNC_SUBMIT-dedicated-submission-pipel.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0003-gpu-add-LARP_ASYNC_SUBMIT-dedicated-submission-pipel.patch) | `LARP_ASYNC_SUBMIT=1` | **~4–7 ms CPU na thread `title: submits`** (desacopla `Host::submit` do chamador, sobrepondo submissões #1..#9 com a gravação do título). | **Risco 1:** corrida com memória viva do título em `Step::Fill` / `open_uses` → pré-snapshot síncrono (~0,1–0,2 ms) na thread do título antes do envio; qualquer `Step::Refresh`/`Exact`/`Run`/`HostRead`/`Copy`/`GpuWrite`, readback ou `Fill` sobrepondo escrita shader em voo cai no caminho síncrono (`flush_async_submit()`). **Risco 2:** ordem de `Signal`/`Wait`/`Present`/`settle_now`/`late_met` → `Signal` entra no mesmo FIFO `larp-submit`; todos os pontos de sincronização drenam o FIFO (`flush_async_submit()`). **Risco 3:** deadlock reentrante em `fence::set` → guarda `IN_ASYNC_SUBMIT_WORKER` TLS em `flush_async_submit()`. |
| 4 | `dc95acd` | [0004-gpu-add-LARP_FAST_BIND_CACHE-buffer-only-memo-epoch-.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0004-gpu-add-LARP_FAST_BIND_CACHE-buffer-only-memo-epoch-.patch) | `LARP_FAST_BIND_CACHE=1` | **~1–3 ms CPU nos recording workers** (eleva hit-rate do `State::memo` de ~9,7% para >90% cortando ~8–9,5k `shadow::find`/quadro + zera revalidações de 24,9k views `of_nothing`/quadro). | **Risco 1:** `buffer_seq` deixar passar mutação de buffer → toda chamada em `shadow.rs`, `pieces.rs` e `bufobj.rs` incrementa `BUFFER_SEQ` via `stage::changed()`; somente `texevents.rs` e `resource.rs` (texturas) usam `changed_texture()`. **Risco 2:** `Steady::Any` (`of_nothing`) mudar durante a lista → em `State::stand`, `built.records[i] == record` e `built.counts.moved == now.moved` garantem que o descritor continua sendo a mesma view nula. |

### Verificação estática executada
- `git diff --check local/otim-p5 HEAD`: **0 erros**.
- `git apply --check` **isolado** e **empilhado** dos 4 `.patch` em `local/otim-p5` (`703a343`) **e** em `d0f53c3` (cache quente de shaders, sem tocar `crates/larp-shader`): **4/4 isolados + stack OK em ambas as bases**.
- `rustfmt --edition 2024 --emit=stdout` nos 10 arquivos `.rs` alterados: **10/10 OK**.
- Não compilado e não executado nesta frente (regra operacional).

### Compatibilidade com o cache quente de shaders
Nenhum dos 4 commits de R1 toca `crates/larp-shader/`. Embora a branch `local/runtime-r1` parta de `local/otim-p5` (`703a343`, que contém o commit P5 `0006` em `larp-shader`), todos os 4 patches `.patch` aplicam limpos também diretamente sobre **`d0f53c3`** (cache 100% quente!) para medição imediata sem recompilar shaders.

### Plano de Prova (resumo — detalhes em `PEDIDOS-DE-MEDICAO.md`)
1. **Testes unitários** (`cargo test` nos 4 módulos novos: `CardsOwnSeq`, `async_submit` ordering/flush, `buffer_seq` isolation, `Steady::Any -> Lasts::List`).
2. **Captura Tracy 0.14.1** com Commit 1 em `d0f53c3` (parado `r3` + andando `r6`) para fechar o orçamento exato dos 45 ms.
3. **A/B isolado** em 1080p DLSS Q FG off (`r3` parado + `r6` andando) de cada flag (`LARP_FEDHEAP_DIRECT=1`, `LARP_ASYNC_SUBMIT=1`, `LARP_FAST_BIND_CACHE=1`) contra o controle (todas OFF), conferindo: FPS mediana/p10, p99/máximo (zero >100 ms), `LARP_CARD_TIMES=1` (garantir que GPU não regrediu nos ~33 ms), e prints comparativos de paridade visual.
4. **Braço combinado** com os vencedores de P5 + R1 + ajuste `LARP_SUBRENDER_WORKERS=6/7` mirando **≥ 30 FPS reais** em `r3` e `r6`.


---

# Fase 2 (07/12 22:00) — Caminho Crítico Real no Tracy 0.14.1 e Otimizações nas Fases de Gravação

**Base de código:** `local/runtime-r1q` (`a82f062` = `d0f53c3` + R1 `0001..0004`, cache de shaders 100% quente).  
**Nova branch:** `local/runtime-r1b` (`48ecee0`, worktree `R1\wt-r1b`), **zero alterações em `crates/larp-shader`**.  
**Capturas Tracy analisadas (`tracy-csvexport.exe -u -s "|"`, 1080p DLSS Q, FG off, knobs OFF):**
- `agua-20261207-205311-tracy-parado-t1080\captura.tracy` (453 quadros, 44,20 ms/quadro médio = 22,6 FPS sob Tracy).
- `agua-20261207-205744-tracy-andando-t1080\captura.tracy` (661 quadros, 38,07 ms/quadro médio = 26,3 FPS sob Tracy).
- `agua-20261207-200717-p5-diag1080\play.log.err` (contadores reais de `tablefill` e `stage::ways` na mesma cena).

---

## 5. Caminho Crítico Real Medido no Tracy (`-u` por Thread e por Fase)

### 5.1 Quem fecha o quadro (FATO VERIFICADO em 1.114 quadros)

| Métrica (`tracy-csvexport -u`) | Parado (`parado-t1080`, 453 f) | Andando (`andando-t1080`, 661 f) |
|---|---:|---:|
| Delta quadro-a-quadro (`frame_run` → próximo) | **44,20 ms** (p50 43,71 / p90 47,56 / p99 52,76) | **38,07 ms** (p50 37,65 / p90 41,41 / p99 46,37) |
| Duração de `subrender: frame_run_render_phases` | **41,82 ms** (p50 41,29 / p90 45,02 / p99 50,35) | **35,85 ms** (p50 35,47 / p90 39,17 / p99 44,30) |
| Gap fora de `frame_run_render_phases` | **2,38 ms** (5,4% do quadro) | **2,22 ms** (5,8% do quadro) |
| Soma das fases nos 8 workers (`÷ 8` piso teórico) | **200,75 ms** (**25,09 ms** teórico) | **180,22 ms** (**22,53 ms** teórico) |
| Fim do último worker (a partir do início do `frame_run`) | **38,90 ms** | **33,67 ms** |
| Fim do worker mais cedo | **26,43 ms** (12,5 ms ocioso) | **23,36 ms** (10,3 ms ocioso) |
| **Cauda solo (`último worker − 2º último`)** | **7,30 ms méd. (p50 7,34 / p90 8,67 ms)** | **5,90 ms méd. (p50 5,75 / p90 7,46 ms)** |
| **Fase que fecha o quadro antes da `P64`** | **`P1: lighting` em 449/453 = 99,1%** (`P78` 0,9%) | **`P1: lighting` em 655/661 = 99,1%** (`P78` 0,9%) |
| `submission` (`title: submits`, `tid=9`) | 9,75 ms/f (10,0 submissões/f) — **em thread separada** | 9,6 submissões/f — **em thread separada** |
| `wait: the card (a fence)` (`tid=7`, `larp-relay`) | 14.635 ms / 2.885 esperas — **100% em thread de fundo** | 4.394 esperas — **100% em thread de fundo** |

**Por que `LARP_ASYNC_SUBMIT=1` ficou neutro no A/B da Fase 1 (24,9 vs 24,1 parado / 25,7 vs 25,8 andando):**  
`submission` (`tid=9`, 9,75 ms/f) já roda em paralelo à `render_tid` (`tid=13` parado / `tid=20` andando), enquanto o quadro inteiro é fechado por **`subrender: frame_run_render_phases` (41,82 ms = 94,6% do tempo de parede)** — que termina com **`P1: lighting` rodando SOZINHA por 7,30 ms (parado) / 5,90 ms (andando)**!

### 5.2 Por que `P1: lighting` roda sozinha no fim (DESCOBERTA ARQUITETURAL)

Analisando a ordem de início (`avgRank`) e sobreposição de todas as 63 fases nos 453 quadros (`parado`):
- `P62: begin of the frame's draws` roda no `render_tid` (`rank 0.0`, `[0,0..2,8 ms]`).
- Em seguida, os 8 workers consomem uma fila fixa de ~61 fases em **ordem sequencial de execução na GPU**:
  - `P65` (rank `3.2`), `P69` (`26.9`, 15,84 ms), `P78` (`35.0`, 10,68 ms), `P74` (`37.0`, 8,04 ms), sombras `P23..P26` (`44.0..47.0`), `P42` (`50.0`), `P46`/`P47` (`53/54`), e somente no **`rank 55.0` (t = 23,90 ms médio!)** algum worker pega **`P1: lighting` (14,98 ms)**!
- **Prova de paralelismo no momento em que `P1: lighting` inicia (`t = 23,90 ms`):**
  - `P25: cascade shadows 2` ainda está rodando em **100,0%** dos quadros; `P42` em **92,3%**; `P69: batch lod` em **74,6%**; `P26` em **71,1%**; `P78` em **70,6%**; `P24` em **50,6%**; `P74: decals` em **35,8%**.
  - O intervalo entre o fim da fase imediatamente anterior (`P47` em 86,8% / 71,7% na mesma thread) e o início de `P1: lighting` é **0,015 ms (15 µs)** — um mero pop de índice atômico!
- **Veredito sobre rebalanceamento de fases (`subrender.rs`):**
  - **Potencial teórico (hipótese):** despachar `P1: lighting` (e `P11: water`) por LPT (*Longest Processing Time first*) no início da onda (~`t = 3 ms`), **mantendo intacta a ordem de submissão das command lists na GPU**, pode cortar **5–7 ms diretos do tempo de parede** (aproximando o `frame_run` do piso de 25 ms + 4 ms `P62/P64` ≈ **~29–30 ms = 33 FPS**!).
  - **Por que NÃO foi prototipado às cegas nesta rodada:** `apps/larp/src/subrender.rs:593` já intercepta `frame_run_render_phases(list)` (`rva 0x43C_38A0`), mas este repositório não contém o executável/disassembly de `0x43C_38A0` e `0x43C_41DB` (`frame_subrender_worker_main`). Sem confirmar no disassembly (a) que a ordem de submissão GPU usa o índice original da fase e não a ordem de conclusão dos workers, e (b) se `P1` não depende de estado CPU mutável gravado por `P47`/`P66`/`P71`, reordenar `list` poderia corromper a ordem dos passes na GPU. **Fica marcado como o alvo #1 da próxima rodada assim que o disassembly de `0x43C_38A0` for inspecionado.**

### 5.3 Quanto de cada fase pesada é custo do `larp` (Janela de 10 quadros medianos no Tracy `-u`)

**Parado (`fi=69..78`, médias por quadro):**

| Fase | Total (ms/f) | `heapfeed: written` | `draw: rebuild table list` | `list: reset` | `list: close` | % `larp` medido | Restante (não zonado)* |
|---|---:|---:|---:|---:|---:|---:|---:|
| `P67` | 17,56 | 0,00 (2) | **3,77 ms** (2.200) | 0,05 | 0,00 | **21,8%** | 13,73 ms |
| `P65: g-buffer, depth prepass` | 16,37 | 0,00 (0) | **1,93 ms** (757) | 0,10 | 0,00 | **12,5%** | 14,33 ms |
| `P69: g-buffer, batch lod` | 15,99 | 0,00 (0) | **5,28 ms** (2.509) | 0,01 | 0,00 | **33,1%** | 10,70 ms |
| **`P1: lighting` (CRÍTICA 99,1%)** | **14,86** | 0,01 (6) | **2,76 ms** (824) | 0,25 | 0,26 | **22,1%** | **11,59 ms** |
| `P76: g-buffer, trees` | 12,11 | 0,00 (0) | **2,21 ms** (925) | 0,02 | 0,00 | **18,4%** | 9,88 ms |
| `P78` | 11,28 | 0,01 (6) | 0,10 ms (12) | 0,03 | 0,00 | 1,2% | 11,15 ms |
| `P70: g-buffer, lod` | 8,79 | 0,00 (0) | **2,73 ms** (1.144) | 0,01 | 0,00 | **31,2%** | 6,05 ms |
| `P74: g-buffer, decals` | 8,21 | 0,00 (0) | **2,25 ms** (764) | 0,02 | 0,00 | **27,7%** | 5,93 ms |
| `P36` | 7,99 | 0,38 (5) | 0,55 ms (206) | 0,28 | 0,25 | 18,2% | 6,53 ms |
| `P11: scene, water` | 7,12 | 0,00 (3) | **1,15 ms** (577) | 0,09 | 0,18 | **20,0%** | 5,70 ms |
| `P73: g-buffer, cutout` | 6,98 | 0,00 (0) | **1,71 ms** (622) | 0,03 | 0,00 | **24,9%** | 5,24 ms |
| `P25: cascade shadows 2` | 6,86 | 0,00 (0) | **1,32 ms** (1.135) | 0,02 | 0,00 | **19,6%** | 5,51 ms |
| `P85` | 6,23 | **2,78 ms** (411) | 0,13 ms (8) | 0,07 | 0,00 | **47,8%** | 3,25 ms |

*\*O "Restante" inclui tanto código nativo do título quanto `State::bind` fora de `!stands` (`stage_lists`, `Sent::set`/`constants`, `input_buffers`, `targets_used`, `DrawIndexedInstanced`), porque `State::bind` estava em `zone_fine!` (compilado fora do perfil Tracy). O Commit `0005` promove `draw: bind`, `draw: stage_lists` e `draw: input_buffers` para zonas coarse para que a próxima captura Tracy feche exatamente essa divisão.*

**Onde roda `heapfeed: written` (37,04 ms/f parado / 27,03 ms/f andando somados):**
- **85%+ roda fora das fases de gravação**, em **5 threads de jobs de update/drawpacket/view_finish** (`tid=35..39` parado: `643 + 1.425 + 1.329 + 1.445 + 1.487 = 6.329 chamadas/f = 29,46 ms/f`; `tid=24..28` andando: `4.701 chamadas/f = 21,68 ms/f`), mais **47,8–54,0% da `P85`** (`411` chamadas/f = `2,78 ms`) e `render_tid` (`93` chamadas/f = `1,57 ms`).
- **Por que isso ainda dói nos 6 núcleos (8400F) mesmo com `LARP_FEDHEAP_DIRECT=1`:**
  1. `COUNTS[2*event]` e `COUNTS[2*event+1]` executam **`17.502` `LOCK XADD`/quadro** sobre as mesmas 3 cache lines entre 6 threads concorrentes (`heapfeed.rs:793-794`)!
  2. `flush_wc()` (`_mm_sfence()`) executa **`8.751×/quadro`** após cada escrita pequena de 92 bytes (`drawpacket_built`, `record_rebuilt`, loop de `view_finished`), quebrando o write-combining PCIe/ReBAR!
  3. `CARDS_OWN_SEQ.snapshot()` copia 128 bytes + `fence(Acquire)` + `outside()` **8.751×/quadro**, embora `cards_own` mude apenas **1×/quadro** no `frameheap_flip`!

---

## 6. Raiz do Custo de `draw: rebuild table list` (33,86 ms/f) e Patches da Fase 2

Os contadores reais de `p5-diag1080/play.log.err:1069` mostram por quadro:
- `16.404` fills → **`15.120` listas transientes + `100` persistentes construídas** (`109.205` entradas, **`41.533` `bytes_word` no fed heap**);
- `10.247` (`67,8%`) atingem `from_before` (`34.341` entradas carregadas), `4.873` (`32,2%`) perdem `from_before`;
- **`14.506` builds/quadro** chamam `State::put()` → `State::place()`.

Os 5 gargalos verificados em `crates/larp-gpu/src/draw.rs` e `descriptor.rs`:
1. **2×–3× `read_record::<8>` redundantes por entrada não-carregada (~75k entradas/f):** `State::stand` (`draw.rs:5651`) lê os 32 bytes com `read_unaligned`; depois `bytes_word` chama `staged_record` → `read_record::<8>` (seqlock + 2× `read_volatile::<__m128i>` + `fence(Acquire)`); se não for `bytes_word`, `list_entry` chama `staged_record` **de novo**; se for CBV, cai em `descriptor::view` → `read_record::<3>` uma **terceira vez**!
2. **`State::place()` toma `HostList::scratch.lock()` ~14.506×/quadro e desperdiça 9× memória WC:** cada lista típica de 7 dwords (28 bytes) arredonda para **256 bytes** (`scratch_at` linha 12433) queimando ~3,7 MB/f de scratch WC + ~45.000 buscas SipHash em `self.list_views` (`draw.rs:5978, 5537`), embora `SLOT_TABLES` só precise de alinhamento de **4 bytes** (já usado em `draw.rs:5486, 5515`).
3. **`bytes_word` (41.533×/f) + `table_constants` repetem atomics `host.heap_view()` + `heapfeed::copy_holding()` + `hold_copy()`:** quando `host.heap_view` é constante após criado e `list.hold_copy(fed)` é no-op após a 1ª entrada da lista.
4. **`from_before` (10.247×/f) re-caminha o mesmo `rage_desc_table_layout` imutável + `SlotTable` só guarda 1 layout:** desperdiça swap + `tablefill::entries` + loop `zip().all()` em 67,8% dos builds e perde carry ao alternar `A → B → A`.
5. **Contenção de `DRAWN`/`CONSTANTS_IN_PLACE` (~45k `LOCK XADD`/f) e 3 mutexes em `State::bind` a cada troca de pipeline repetida** (`list.used_pipeline` + `list.keep(&p.pso)` + `list.keep(&p.root)`).

### Patches implementados em `local/runtime-r1b` (sobre `local/runtime-r1q` `a82f062`)

| # | Commit | Patch | Flag (default OFF) | Alvo verificado | Ganho alvo (hipótese) |
|---|---|---|---|---|---|
| 5 | `f006ad3` | [0005-tracy-promote-draw-bind-stage_lists-and-input_buffer.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0005-tracy-promote-draw-bind-stage_lists-and-input_buffer.patch) | *(só em `--features tracy`)* | Visibilidade do "Restante" de `P1: lighting` (11,59 ms) | 0 ms (diagnóstico para fechar `State::bind` vs título) |
| 6 | `26c182d` | [0006-gpu-add-LARP_FEDHEAP_FAST_DIRECT-batched-WC-flush-TL.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0006-gpu-add-LARP_FEDHEAP_FAST_DIRECT-batched-WC-flush-TL.patch) | `LARP_FEDHEAP_FAST_DIRECT=1` *(sobre `LARP_FEDHEAP_DIRECT=1`)* | `heapfeed::written` (8.751×/f, 17,5k `LOCK XADD`, 8,7k `_mm_sfence()`, `P85` 48%) | **~0,5–2 ms** na parede (menos contenção nos 6 núcleos + WC burst + `P85` mais rápida) |
| 7 | `af6c7c0` | [0007-gpu-add-LARP_FAST_TABLE_REBUILD-single-read-decode-l.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0007-gpu-add-LARP_FAST_TABLE_REBUILD-single-read-decode-l.patch) | `LARP_FAST_TABLE_REBUILD=1` | `draw: rebuild table list` (33,86 ms/f; **2,76 ms = 22,1% de `P1: lighting`**, 5,28 ms de `P69`, 3,77 ms de `P67`) | **~1,5–3,5 ms** na parede (~50–65% de corte em `rebuild table list`, direto em `P1` e todos os workers) |
| 8 | `48ecee0` | [0008-gpu-add-LARP_FAST_DRAW_STATE-pipeline-keep-dedup-and.patch](file:///C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0008-gpu-add-LARP_FAST_DRAW_STATE-pipeline-keep-dedup-and.patch) | `LARP_FAST_DRAW_STATE=1` | `State::bind` + `draw_*` (3 mutexes/troca de PSO repetida + ~45k `LOCK XADD`/f em `DRAWN`/`CONSTANTS_IN_PLACE`) | **~0,5–1,5 ms** na parede (menos locks/atomics nos 8 workers) |

### Verificação estática (Fase 2)
- `git diff --stat a82f062..HEAD`: 6 arquivos (`heapfeed.rs`, `heap_events.rs`, `descriptor.rs`, `descriptor/host.rs`, `tablefill.rs`, `draw.rs`), **0 arquivos em `crates/larp-shader`**.
- `git diff --check a82f062..HEAD`: **0 erros**.
- `git apply --reverse --check` do stack `0005..0008`: **OK**.
- `rustfmt --edition 2024 --emit stdout` em todos os 6 arquivos `.rs`: **6/6 OK**.
- Autor `john <local@localhost>`, branch `local/runtime-r1b` (`48ecee0`), sem compilar nem rodar o jogo.

---

## 7. Fase 4 — O que fecha a gravação depois da R1b

A R1b reduziu `heapfeed: written` de **835 para 96 ms/s**, mas o miolo da gravação ficou em **41,82 → 42,29 ms** por quadro no Tracy. A mediana foi **41,29 → 40,84 ms**. A R1b inclui um quadro de **322,66 ms** cuja P1 durou **292,58 ms**, dos quais 280,68 ms ficaram fora das zonas internas. Retirando apenas esse quadro como análise de sensibilidade, a média R1b passa a **41,66 ms**. O número principal inclui o quadro. Essa comparação muda o executável, três knobs em conjunto mais o FEDHEAP_DIRECT e a granularidade do Tracy. O volume capturado passou de 11,84 para 27,55 milhões de zonas em cerca de 20 s. Comparar causalmente os braços exige nova coleta com o mesmo executável e o mesmo perfil. [Estado às 23h30](/C:/ReC-relatorios/_work/runtime-30fps-20261207/ESTADO.md:147) · [Captura R1q](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205311-tracy-parado-t1080/tracy-capture.out.txt) · [Captura R1b](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-232258-tracyb-parado-tall/tracy-capture.out.txt) · [Quadro 208](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-QUADROS.tsv:1037)

### 7.1 Decomposição por ocorrência

Usei `tracy-csvexport 0.14.1 -u` com separador TAB. Selecionei janelas completas de `frame_run_render_phases` que contêm P1/P65/P69/P78, P62/P64 e oito workers. Foram **453** quadros na R1q e **445** na R1b. Cada zona foi cortada no intervalo da fase, no mesmo TID Tracy. Tempos abaixo são de parede, em média por quadro. `bind` e `stage_lists` são exclusivos das categorias mais específicas. `rebuild` está dentro de `stage_lists` e reaparece no inclusivo dos TSVs. A coluna residual inclui código nativo, caminhos do larp sem zona, tempo fora da CPU e espera não instrumentada. O Tracy deste build desabilita amostragem, pilhas e trocas de contexto, por isso o residual é o limite superior do código nativo de cada fase, sem atribuição de CPU exclusiva. O hook de fase mede o callback e deixa a preparação/sincronização externa ao callback fora desta tabela. [Método reproduzível](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-TRACY.py) · [Eventos por quadro R1q](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1q-QUADROS.tsv) · [Eventos por quadro R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-QUADROS.tsv) · [Configuração do Tracy](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-tracy/Cargo.toml:11) · [Hook da fase](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/apps/larp/src/hooks.rs:973)

| R1b, ms/quadro | Total | Residual | Bind excl. | Stage excl. | Rebuild | Input | Host call | Espera explícita | Reset + close | RT | Heapfeed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 iluminação | 16,481 | 6,957 | 4,106 | 1,900 | 2,874 | 0,028 | 0,179 | 0 | 0,431 | 0 | 0,006 |
| P65 depth prepass | 14,645 | 4,782 | 7,772 | 0,417 | 1,488 | 0,081 | 0,058 | 0 | 0,046 | 0 | <0,001 |
| P69 batch LOD | 16,156 | 8,212 | 2,242 | 1,985 | 3,490 | 0,185 | 0,017 | 0 | 0,026 | 0 | 0 |
| P78 | 11,360 | 9,061 | 0,140 | 0,067 | 0,121 | 0 | 0,026 | 0 | 0,016 | 1,922 | 0,007 |
| P1 só após o fim dos outros workers | 5,004 | 1,671 | 1,488 | 0,773 | 0,861 | 0,014 | 0,059 | 0 | 0,136 | 0 | 0,002 |

| R1q → R1b, ms/quadro | Total da fase | Rebuild | Host call | Residual antes das novas zonas → residual com novas zonas |
|---|---:|---:|---:|---:|
| P1 | 14,979 → 16,481 | 2,813 → 2,874 | 0,170 → 0,179 | 11,571 → 6,957 |
| P65 | 15,312 → 14,645 | 1,712 → 1,488 | 0,055 → 0,058 | 13,507 → 4,782 |
| P69 | 15,839 → 16,156 | 3,932 → 3,490 | 0,015 → 0,017 | 11,881 → 8,212 |
| P78 | 10,677 → 11,360 | 0,100 → 0,121 | 0,029 → 0,026 | 8,802 → 9,061 |

**Cauda.** Na R1q a P1 fecha **449/453** quadros paralelos. Na R1b fecha **356/445 (80,0%)**, seguida de P30/HUD (84), P78 (4) e P65 (1). Os 84 fechamentos da P30 se concentram a partir do bloco de quadros 200. A P30 passa de 2,07 para 8,02 ms por ocorrência nas zonas agregadas. A captura atravessa a janela em que a ligação pode passar pelo HUD. A atribuição específica da P30 à ligação permanece uma hipótese. A P1 começa em média a **22,84 ms** da entrada na R1b, rank de início **53,98**, e a cauda que começa quando o penúltimo worker termina mede **5,00 ms** incluindo zero nos quadros sem cauda da P1. Condicionada aos 356 quadros positivos, a cauda mede **6,26 ms**. O rank anterior era 54,99. [Dados R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-calculo.txt:8) · [R1q](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1q-calculo.txt) · [Janela de ligação](/C:/ReC-relatorios/_work/runtime-30fps-20261207/ESTADO.md:132)

**O que roda nesse trecho.** Dos 5,00 ms de cauda por quadro, **3,12 ms** estão dentro de `bind` inclusive. Ali a P1 ainda resolve as listas de descritores usadas pelos estágios (1,63 ms inclusive, com 0,86 ms de reconstrução), além da preparação de pipeline, parâmetros e vistas que o `bind` faz fora de `stage_lists` (1,49 ms). Nos **356/356** quadros com cauda, o último `list: close` observado termina até 0,10 ms antes do fim do callback, com mediana de **0,014 ms** desse fim até a saída de P1. O fechamento soma 0,099 ms por quadro na cauda, e os resets 0,037 ms. O gargalo medido está na preparação e gravação anterior ao fechamento. O restante sem zona, incluindo o hitch de 322,66 ms, requer pilhas e eventos do escalonador para atribuição. [Fechamento de P1 na cauda](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-FECHAMENTO.tsv) · [Bind](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/draw.rs:3485) · [Listas de descritores](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/draw.rs:5481) · [Close](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/list.rs:948)

### 7.2 Trabalho simultâneo e SMT

A tabela soma por categoria a união dos intervalos de cada **outro** TID dentro da P1. As médias usam todos os quadros válidos, inclusive caudas zeradas. Categorias podem se sobrepor no mesmo TID. Os valores medem zonas concorrentes em tempo de parede, com esperas incluídas onde a zona as contém.

| Atividade R1b em outro TID | P1 inteira (ms/quadro) | Cauda (ms/quadro) | Quadros com sobreposição na cauda |
|---|---:|---:|---:|
| DirectStorage inflate | 3,454 | 1,302 | 130 |
| DirectStorage read / read the source | 5,068 | 1,366 | 105 |
| DirectStorage request e outras etapas | 8,859 | 2,731 | 135 |
| Heapfeed | 0,644 | 0,040 | 124 |
| Relay e landing (trabalho com zona) | 0,961 | 0,136 | 116 |
| Relay esperando fence | 11,657 | 4,821 | 353 |
| Submit | 3,154 | 0,232 | 94 |
| Outros callbacks de gravação | 41,930 | 0 | 0 |
| PSO, zona `host pipeline` | 0 | 0 | 0 |

A P1 rodou em todos os oito TIDs de gravação da R1b (1–6, 10 e 11). O DirectStorage teve 12 TIDs com sobreposição na P1. O heapfeed na cauda aparece só nos TIDs 13/14, com 0,04 ms de zona por quadro. A espera de fence do relay (TID 8) quase cobre a cauda, com apenas 0,136 ms das zonas de relay/landing ativas nela. A ausência de `host pipeline` delimita a compilação zonada nessas janelas. Trabalhos de título sem zona, áudio, scheduler do host e atividade do driver continuam fora desta contabilidade. [Concorrência por quadro e TID R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-CONCORRENCIA.tsv) · [Concorrência R1q](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1q-CONCORRENCIA.tsv) · [Workers de storage](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-hle/src/modules/dstorage.rs:505) · [Relay](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/stall.rs:167)

O 8400F tem 6 núcleos e 12 lógicos. Mesmo entre os oito workers de gravação, sete ou oito workers simultâneos já podem dividir núcleos físicos. O log do host registra classe uniforme, com `LARP_CORES=fast` sem amarra e lógicos 0–11. As zonas mostram que DirectStorage é o primeiro concorrente instrumentado a testar. Demonstrar preempção ou SMT requer ETW com CPU lógico, trocas de contexto, espera Ready e topologia. Número de TID Tracy e ordem dos núcleos Windows são independentes. [Placement efetivo](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-232258-tracyb-parado-tall/play.log.err:12)

### 7.3 Por que o FAST_TABLE_REBUILD pouco mexeu

No agregado, **687 → 628 ms/s** de reconstrução corresponde a **2,034 → 1,880 µs por chamada** (−7,6%) com **14.916 → 15.001 chamadas por quadro**. Dentro da P1, a média ficou de **2,81 → 2,87 ms**. O custo por evento quase empatou (**3,411 → 3,384 µs**) e o número de reconstruções cresceu de **825 para 849 por ocorrência**. P65 e P69 caíram nominalmente, mesmo com mais eventos por quadro (757 → 796 e 2.520 → 2.651, respectivamente). O patch R1b elimina leituras e alocações repetidas quando suas condições batem, mas continua entrando em `stand` a cada lista, e o ramo de rebuild ainda percorre entradas para comparar registros, detectar invalidações, tornar vistas legíveis e eventualmente emitir um bloco novo. Um cache de layout e um slab reduzem custo por chamada. Para reduzir chamadas seria preciso aumentar reutilização com a mesma janela de validade de todos os descritores, sem pular esse trabalho. A cauda também tem 2,26 ms/quadro de `bind` e `stage_lists` exclusivos fora do rebuild. O próximo A/B isolado separa ganho do FAST_TABLE de ruído e de outros knobs da R1b. [R1q, agregado](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205311-tracy-parado-t1080/zonas.tsv) · [R1b, agregado](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-232258-tracyb-parado-tall/zonas.tsv:75) · [Reconstrução e checagem dos registros](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/draw.rs:5813)

### 7.4 Patches R1c e limites de validação

A branch `local/runtime-r1c` parte de `48ecee0`. Os quatro commits estão desligados por padrão e preservam os shaders, o tradutor e a ordem de despacho/submissão. Os cortes de CPU são hipóteses sobre trabalho mensurado em `bind` e `stage_lists`, sem ganho de FPS medido.

| Commit | Knob e efeito | Evidência de correção e alvo |
|---|---|---|
| `cd42455` | `LARP_RECORDING_SCHED=priority` eleva os workers nativos a acima de normal onde necessário. `split` reserva um núcleo físico para DirectStorage e workers PSO em jogo. | Entrada do worker em `043C4140`, prologue validado por hash e bytes, antes do original. A função chamada em `043C4158` só ajusta flags TLS em `04FAB4B0`. Em split, usa máscaras de núcleos físicos completos do grupo 0, requer ≥4 núcleos homogêneos e cai para prioridade quando não pode separar. Em 6C, avalia 5C para gravação e 1C para esses pools. DirectStorage já é abaixo de normal. PSO preserva seu boost e só é separado em trabalho que começa após a fase inicial de compilação. Submit, relay, áudio, driver e jobs nativos conservam seus escalonamentos. Esse isolamento parcial evita deslocar o próprio progresso do quadro por hipótese. |
| `cb333ce` | `LARP_FAST_TABLE_STANDING=1` reutiliza no slot uma lista transiente atual e sem trabalho devido. | O fast path exige identidade de lista, parte, serial, heap e os mesmos contadores de validação, com zero trabalho devido. Executa a mesma limpeza e contagem do retorno existente; evita retirar o `Built` de seu slot e reencontrá-lo. Casos persistentes, alterados ou com trabalho devido seguem pelo percurso original. Os descritores e seus offsets passam pelas mesmas etapas posteriores. |
| `fbd4b0c` | `LARP_FAST_BIND_USER_DATA=1` monta constantes em uma única escrita por palavra quando os índices são um prefixo denso e ordenado. | A elegibilidade é calculada ao montar o estágio. O código resolve as palavras na mesma ordem, completa padding com zeros e usa o mesmo `Sent::constants`. Estágios esparsos, duplicados ou fora de ordem usam a escrita indexada. O custo isolado dessa parte de `bind` ainda requer medição. |
| `60b8926` | `LARP_BIND_DETAIL=1` separa pipeline/heaps, preparação de estágio, memória por endereço, user data e root views em captura Tracy. | Zonas opcionais com profiler conectado. Permitem medir a parte exclusiva de `bind` e priorizar o custo remanescente sem supor que todo o residual seja nativo. |

[Patch 0009](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0009-runtime-make-recording-priority-and-background-core-.patch) · [Patch 0010](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0010-gpu-reuse-ready-transient-descriptor-lists-in-place.patch) · [Patch 0011](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0011-gpu-write-ordered-root-user-data-words-in-one-pass.patch) · [Patch 0012](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/0012-tracy-split-the-binding-work-into-opt-in-recording-z.patch) · [Matriz de medição](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/PEDIDOS-DE-MEDICAO-4.md)

A tarefa usou as capturas existentes e análise estática do código. O parsing Rust 2024 e o diff foram verificados. Queda de tempo, política efetiva em host e paridade visual dos patches ficam para os braços de medição.

---

## 8. Fase 5 — Amostragem dentro do processo

O braço pós-ligação do coordenador fica perto da meta parado. Com r7 e janela 235–335 s, os controles R1c deram **29,12 / 28,63 / 28,34 FPS**, com p99 de 50–60 ms. O braço com seis workers de DirectStorage fez **29,68 / 29,35 FPS**. A variação das aberturas de controle e a câmera ociosa continuam relevantes. A meta do João é sustentar 30 FPS na cidade densa andando, inclusive nos piores trechos. [Resultado do coordenador](/C:/ReC-relatorios/_work/runtime-30fps-20261207/ESTADO.md:177) · [Briefing da Fase 5](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE5-BRIEFING.md)

### 8.1 Sampler release e tempo de suspensão

A branch `local/runtime-r1d` parte de `60b8926`. O sampler funciona em release comum. `LARP_SAMPLER=<pasta>` seleciona uma subpasta por PID e tempo de criação. `LARP_SAMPLER_WINDOW=<início_s>,<duração_s>` usa a idade do processo ancorada em `GetProcessTimes`. A mesma janela aceita dois-pontos (`240:5`) para uso no harness que separa braços por vírgula. Os defaults são `240,5` e `LARP_SAMPLER_HZ=1000`, com intervalo válido de 50 a 2.000 Hz. A frequência solicitada é de rodadas por segundo, com um alvo por rodada para cada thread selecionada. Há timer de alta resolução com fallback e o sampler perde rodadas atrasadas em vez de recuperá-las em rajada. Desligado, faz só a leitura de configuração durante a inicialização. O release padrão fica sem hook de fase adicional, thread, buffer de amostragem ou DbgHelp carregado pelo sampler. As três variáveis são excluídas de `blob_env`. [Configuração e coleta](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/sampler.rs:29) · [Hook de fase](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/apps/larp/src/hooks.rs:988) · [Variáveis runtime-only](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-gpu/src/pipeline/manifest.rs:50)

O sampler redescobre os alvos a cada 500 ms. Dá preferência às gravadoras e mantém cobertura de DirectStorage, relay e PSO antes dos demais threads do título (até 64 alvos). Reconhece gravadoras pelos slots de fase e classifica os demais por `GetThreadDescription` ou pelo endereço de entrada no módulo do título principal. O sampler exclui a si próprio. Dentro do hook `frame_render_phase_invoke`, publica o ID em um slot atômico por TID Windows até o callback retornar. Fase externa e chamadas aninhadas preservam o estado anterior. Se o hook ou o reconhecimento falhar, aparecem amostras sem fase ou sem o nome esperado. O slot marca o callback, do mesmo modo que a zona de fase, e não cobre o trabalho do worker antes de invocá-lo. [Seleção por papel](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/sampler.rs) · [Trampolim e identidade do título](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/apps/larp/src/run.rs:282)

Encontra o limite superior da pilha antes de suspender. A sequência parada é `SuspendThread → GetThreadContext → leitura atômica da fase → ReadProcessMemory de até 64 KiB → ResumeThread`, com contexto alinhado e buffer preparado fora da suspensão. O unwind é feito depois do resume, sobre a cópia, com até 32 quadros e o caminho existente `RtlLookupFunctionEntry/RtlVirtualUnwind`. A imagem preparada é carregada como módulo via `LoadLibraryExW`, que registra a tabela de unwind de x64. O sampler verifica a existência da entrada no início de `frame_run_render_phases` para builds mapeados. Sem entrada, o unwinder conserva o RIP e tenta o retorno no topo da pilha disponível. Se a cópia falhar, a amostra conserva o RIP. Ausência de CFI, thunks, pilhas fora do trecho copiado e funções sem símbolo podem truncar ou reduzir a precisão dos frames superiores. [Captura](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/stacks.rs:168) · [Unwind sobre a cópia](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/crash.rs:745) · [Carregador do título](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/windows.rs:52)

### 8.2 Saídas, custo e limites

`samples.tsv` agrega o IP observado por thread, fase e módulo+RVA. `stacks.folded` agrega pilhas completas em ordem raiz → folha. `sampler.tsv` registra idade efetiva do início, tempo de parede, CPU da thread de coleta, frequência efetiva medida, contadores de falha por diferença entre tentativas e capturas, amostras descartadas pelo limite de pilhas únicas, alvos excluídos pelo limite e estado do timer e do probe de unwind. O custo durante a coleta é medido com `GetThreadTimes`. A escrita e a simbolização acontecem depois da janela, em prioridade baixa. O DbgHelp é carregado sob demanda do diretório do sistema. O sampler procura `larp.pdb` ao lado do executável e consulta nomes e linhas (`SymFromAddrW` e `SymGetLineFromAddrW64`). Nas DLLs conserva módulo+RVA. Para o título de hash reconhecido, nomeia as funções do hook e a entrada/corpo da P1 confirmados na R3. [Saída e agregação](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/sampler.rs:554) · [Símbolos](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-loader/src/sampler/symbols.rs)

Estas são amostras de pilha por tempo de parede. A coleta pode observar threads fora da CPU ou paradas em waits. O total de CPU por TID e a distribuição de pilhas são medidas complementares. Nenhuma delas revela o núcleo SMT compartilhado com outra thread. O orçamento e a taxa dependem da quantidade de threads, do custo do unwind e da resposta do scheduler. Os hitches eventualmente introduzidos pela suspensão só podem ser quantificados no A/B off/on no host. [Pedidos de medição](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/PEDIDOS-DE-MEDICAO-5.md)

### 8.3 Próximo corte estrutural no bind

A Fase 4 deixa **4,11 ms de `bind` exclusivo por P1** e **6,96 ms fora das zonas internas**, com **1,49 ms de bind exclusivo na cauda**. A medição conhecida da R1c não demonstrou ganho repetível para os braços `standing` e `userdata`. Os TSVs disponíveis não têm as cinco zonas de `LARP_BIND_DETAIL`. O próximo corte estrutural fica condicionado à coleta dos sub-blocos no mesmo roteiro r8 e à pilha amostrada nos caminhos do larp que o perfil coarse não discriminou. [Fase 4, por quadro](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE4-r1b-QUADROS.tsv) · [Balanço R1c](/C:/ReC-relatorios/_work/runtime-30fps-20261207/ESTADO.md:172)

**Candidato se a coleta confirmar custo de preparação das raízes.** `State::memory_ready` refaz a cada estágio que lê memória por endereço a varredura de raízes, produzindo vetores de endereços e constantes antes de `memory::ready`. O corte proposto guarda só esses vetores imutáveis para a revisão das raízes de graphics/compute da lista. A identidade precisa mudar para toda escrita de raiz, troca de layout e reset/replay que invalide os dados, com teste de equivalência da ordem e dos valores. `memory::ready` continuaria a publicar a acessibilidade e a registrar o uso em cada chamada conforme as regras vigentes. Se a zona mostrar que o custo está nesse segundo passo, cachear os vetores não responde ao gargalo. Se prevalecer `root views`, medir quais resoluções repetidas custam tempo e verificar identidade de heap, geração e escrita antes de propor cache. A medição descrita no pedido separa essas hipóteses. [Varredura de raízes](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-gpu/src/draw.rs:3280) · [Uso de memória no bind](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-gpu/src/draw.rs:3654) · [Resolução das vistas](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1d/crates/larp-gpu/src/draw.rs:3702)

### 8.4 Verificação

Os dois testes release do crate `larp-loader` passaram com a trava da fila. Um testa agregação de folhas e pilhas, separação de fases, ordem folded e sanitização de campos. O outro suspende e captura uma thread sintética do próprio processo de teste, verifica uma amostra marcada P1 e a saída do contador de CPU. Nenhum deles carrega o título. [Log dos testes](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/FASE5-TESTES.txt)

O build release do commit final `96713f5` terminou pelo `build-larp.ps1 -Rotulo r1d -Alvo otim4` com `rc=0` em 43 s. O script empacotou `larp.exe` e o PDB adjacente em `bin-r1d`. SHA-256 do executável `0FC9AA7B2E7692EC3825BAD0F1E7FE1D3C2E275062A8A69427EAEAB818CABD96`. O jogo não foi iniciado nesta fase. A taxa efetiva por thread, a cobertura de símbolos durante gameplay e a sobrecarga em FPS ainda dependem dos braços da fila. [Log do build](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-r1d-20261208-012550.log) · [Executável](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-r1d/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-r1d/larp.pdb)
