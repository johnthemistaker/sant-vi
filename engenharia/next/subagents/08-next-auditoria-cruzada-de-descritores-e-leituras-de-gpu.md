# Next • auditoria cruzada de descritores e leituras de GPU

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3Afb5b8942-f922-43e8-b2ef-636e9197aa09`
- **Provider / Modelo:** `claudeAgent` / `claude-opus-5-5`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:35:23.482Z`
- **Atualizado em:** `2026-12-13T22:37:40.734Z`
- **Branch:** `teste-nvidia-fg2-vram`
- **Itens de texto copiados:** 1 prompt, 14 thinking/reasoning, 3 mensagens/respostas (de 35 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:35:23.483Z)

Act as the review sub-agent for this task.

Revisão independente adversarial somente leitura no repositório S:/Sant-VI-dev/engenharia/next/src. Examine git diff 2af5020 em crates/larp-gpu/src/draw.rs, descriptor.rs, descriptor/stage.rs, renderopt.rs e host.rs com host/card_runs.rs (pode estar untracked), list.rs e o novo take_all e consolidate de heapfeed.rs. Procure regressão concreta de concorrência, índice e referências inválidas, locks, lifetime, reads em voo, sincronização e alias. Traga bloqueios ou justificativa e linhas. Não alterar código, não tocar D:, não iniciar jogo/GPU/compilação, nem delegar. Retorne em até 7 min.

---

## Thinking #1 (item #1 · 2026-12-13T22:35:28.780Z)

I'm going to look over the diff first, keeping it quick since I only have about seven minutes.

---

## Thinking #2 (item #3 · 2026-12-13T22:35:36.824Z)

I'm keeping this brief and looking at how heapfeed's diff uses take_all around submission, along with host.rs, list.rs, and card_runs.rs. I'll grep for take_all to see where it gets called and whether those callers can be consolidated.

---

## Thinking #3 (item #6 · 2026-12-13T22:35:40.109Z)

I'm going to check the heapfeed submit section around lines 3420–3570 and the WriterWaiters wait, plus card_runs.rs. Time is tight, so I'll focus on those first.

---

## Thinking #4 (item #9 · 2026-12-13T22:35:59.586Z)

I'm checking the absorbed range in host.rs: it has zero groups but is marked as compared, so the fetch loop should count it as zero pieces for the flagged list. I'm still working out whether the head's groups cover the absorbed pieces.

I'm checking whether the head's grown groups actually cover the absorbed pieces, since the flagged tuples rely on head.first + p. Then I want to confirm that the indexing at line 9512 lands on the head's results, and whether the union stays contiguous when the absorb condition is checked against reserved positions.

I'm confirming that the absorbed pieces stay valid because the union remains contiguous and the head's region covers their indices. The unused reserved slots from the absorbed range aren't read anywhere, since every reader goes through the head's position, and `head` resets per shadow, so the ordering holds.

I'm checking the halves of the hash-pass grouping: joined spans merge overlapping or touching pieces, so each piece is hashed once, as long as the hash pass runs after all uploads have finished. Since the compare step also stores into one shared slot per piece, a second range covering the same piece gives the same flag result, so the grouping doesn't change the outcome.

Next I'm reading the fetch loop around line 9026 to see how the flagged pieces get counted and turned into piece bounds. The open question is whether `card_piece` gets called with a head-span index that runs past the head's own piece count. I'll also check the inflight landed path near line 9243, where tickets are built over `pass.groups` starting at `pass.at`.

I'm checking the fetch loop around line 9026 to see how the flagged entries get turned into piece bounds, and whether the inflight landed path at 9243 keys its tickets the same way. The open question is whether uncompared ranges were previously iterated with garbage offsets and whether the new `tickets.get` lookup that continues on a miss is now safe.

I'm going back to the fetch loop and the inflight path to see whether the uncompared ranges were previously read at offsets that weren't valid, and whether the new `tickets.get` miss-and-continue is safe.

---

## Thinking #5 (item #11 · 2026-12-13T22:36:06.290Z)

The 9026 path looks fine: a piece flagged by an uncompared range still applies to every range that shares it, as before. Next is the `inflight_fetch` path for the in-flight CARD_FETCH compute shader, which dispatches the groups at `pass.at` using `r.span.first` and its constants. I need to confirm the shader numbers its table entries and fetched slots per piece from span.first plus the group id.

I'm checking whether `inflight_piece_from` depends on the range's declared byte bounds, since an absorbed range's piece start has to match the head's when the skew is the same. If it clips to `span.from` for the first piece, the shader's head dispatch would read from the wrong start, so I'm looking at that function and how the shader uses `span.from` and `span.to`.

---

## Thinking #6 (item #13 · 2026-12-13T22:36:22.079Z)

I'm checking that the scratch pool swap stays consistent with how sealed small offsets point into it, and that it only happens when there's pending data, same as before. Now I'm looking at the early return when there's no work, which is where I was partway through when this cut off.

Now I'm checking the early-return path for the case where there's no heap, and whether the sealed slots stay empty there. I'm also checking whether the writes buffer can still be non-empty when take_all's debug assertion runs, given where it gets cleared.

I'm checking that the sealed small offsets still line up with the swapped scratch pool, and that the swap only happens when there's pending data. On the no-heap early return, the sealed slots should already be empty, and I'm making sure the writes buffer is always cleared before take_all's debug assertion runs.

I'm checking the WriterWaiters handshake next: finish does a SeqCst fetch_sub and then loads the waiters count, while wait does a SeqCst fetch_add and then loads the writing flag, which is the standard Dekker pattern, so it should be sound. I still need to confirm whether the wake call is WakeByAddressAll or Single, since a single wake could miss waiters if several submitters are parked on the same address.

Still checking whether the writers_done call runs with the guard held on the main path. Even if several submitters wait on one address with a single wake, the 1 ms timeout keeps them from hanging. Next I want to confirm whether any other writers decrement WRITING.

I'm still checking whether any other path decrements the writing counter without going through the finish helper, since a plain decrement would leave waiters relying on the 1 ms timeout. I'll grep for those and then skim the descriptor and renderopt changes.

---

## Mensagem Intermediária #1 (item #14 · 2026-12-13T22:36:22.080Z)

Revisando agora heapfeed (contadores de escrita) e depois descriptor/renderopt/draw.

---

## Thinking #7 (item #16 · 2026-12-13T22:36:34.842Z)

I'm checking the writer drop path for the descriptor stripe parking. The last writer is detected from the old counter value when it's parked, and it then clears PARKED and wakes. I'm also looking at the race where a reader's CAS sets PARKED while another writer starts again before the clear.

I'm checking the reader's CAS against the writer's drop: if the observed value already has PARKED set, the reader just waits on it, and the 1 ms timeout covers any missed wake. The counter moving to bit 17 still leaves enough room before wraparound, so that's fine too.

I'm checking the stripe hash, `(slot ^ (slot >> 12) ^ (slot >> 24)) % 4096`, and the test that the same slot maps to the same stripe. Sharing a stripe between different slots only adds contention, and the mapping is deterministic, so that holds. I'm also checking the lock index against the `count.min(STRIPES)` length, including the empty case.

I'm checking whether `will_write` actually takes a lock, since the call here may be redundant with the one in `write_words_in_table`. I also want to confirm the lock index in `renderopt` stays in range when the count is small.

---

## Thinking #8 (item #18 · 2026-12-13T22:36:37.806Z)

I'm checking whether the index can ever reach or exceed the locks length, since the stripe count is capped at the smaller of count and STRIPES. If the keys array is also indexed directly, that access would already panic in the same cases, so the existing bounds should cover this too. I'll look at the code around lines 65 to 90 to confirm.

---

## Thinking #9 (item #20 · 2026-12-13T22:36:46.319Z)

I'm checking the bounds on the index into the keys and the stripe locks, and it looks fine in both paths. The lock is taken before the key lookup, so an out-of-range index would panic there first, but either way it panics.

I'm now checking the lock-ordering concern: whether any path holds one stripe lock while taking another, since a std Mutex isn't reentrant. The single-mode try_lock fallback looks fine, but I still need to check how the stripe lock interacts with the persistent table's rewrite lock.

I need to check whether `table_writing` is a lock or a counter, since the earlier `will_write` call might be double-counted. I'm also going to skim the `draw.rs` diff for unsafe code and lock usage, given the time limit.

---

## Thinking #10 (item #23 · 2026-12-13T22:36:56.528Z)

I'm checking the locking order here: the table write locks are already idempotent per thread, so the duplicate will_write call was harmless to remove. What I still need to confirm is whether apart_from_makings takes a host slot lock, since it runs after will_write in event_record.

I'm tracing the lock order now: event_record takes the table write lock before the made lock, while write_record seems to take made first and then reaches the table lock. That could be an ABBA deadlock, but it was already possible before this change, so it's not a regression unless the striped default alters the ordering. I also need to check that every spot that used to set spans_dirty now clears published instead.

---

## Thinking #11 (item #25 · 2026-12-13T22:36:58.662Z)

Six call sites are replaced one-for-one, so the change is mechanical. I still need to check how the heap_tables cached and current invalidation behaves around line 3402 and in the 4680–4740 range.

---

## Mensagem Intermediária #2 (item #26 · 2026-12-13T22:36:58.662Z)

Último trecho: cache de heap_tables no draw.rs.

---

## Thinking #12 (item #28 · 2026-12-13T22:37:02.199Z)

I'm checking whether the heap_buffers cache short-circuits the per-frame pass, and comparing it with how heap_tables was cached in the old code. My concern is whether a cached entry could carry over across frames when a list spans a frame boundary, so I'm looking at the old diff region to see if it behaved the same.

---

## Thinking #13 (item #30 · 2026-12-13T22:37:07.139Z)

I'm checking whether the new cached() path matches the old behavior: it skips the heap lookup when the cache is current and the list is the same, and set_heaps clears that flag. The one edge case is a heap swap with the same list, which the new code re-resolves, so the outcome should still match. I still need to confirm whether self.heaps changes anywhere besides set_heaps, and whether a heap's strides_gpu can change underneath the cache.

I'm wondering whether the heap's strides_gpu could get rebuilt when the host table grows, since the old code would have caught a GPU-side change that the new cache misses, so I'll check the shifts_gpu and strides_gpu handling.

---

## Thinking #14 (item #32 · 2026-12-13T22:37:22.485Z)

Everything checks out so far, and I don't see any blockers. The main residual risks are a possible lock-ordering issue in the striped default and a panic window between take_all and consolidate, and I'll note both without confirming them.

I'm working through a possible ABBA lock-ordering issue in the striped default, but I haven't confirmed it, so I'll treat it as a residual risk. The panic window between take_all and consolidate could leave sealed data non-empty and cause stale writes to be re-queued and reordered, though only after a recovered poison. I'm also noting a minor nit about the 16-bit writer count and the lost bit in the DONE counter.

---

## Resposta Final (item #33 · 2026-12-13T22:37:35.836Z)

**Veredito: nenhum bloqueio.** Não encontrei regressão concreta de concorrência, índice, lifetime, read em voo ou alias. Li só o código: não compilei, não rodei testes nem iniciei jogo/GPU, e não alterei nada. No draw.rs (1.258 linhas de diff) olhei só os pontos de risco listados abaixo, não o arquivo inteiro.

**heapfeed.rs: `take_all` / `consolidate` / `Sealed`**
- **`take_all` (~1779-1805):** os lotes vão para `sc.sealed[idx]` enquanto todos os locks dos shards estão presos.
  - `Sealed::take` só faz o swap quando o produtor não está vazio, e o debug_assert garante que o slot estava vazio. Assim `take_queued_pieces` marca só os arenas deste lote.
  - O scratch troca com `scratch_pool[idx]` no mesmo índice, então `scratch_off` e `shard` continuam válidos.
- **`consolidate` (~1762) e a submissão (3432-3454):** roda depois de soltar o guard e os shards, mas ainda com `SUBMIT_COALESCE` preso, que serializa as gerações.
  - Large: append de tudo e depois `sort_unstable_by_key(seq)`. O SEQ é global e único, então equivale ao antigo `merge_in_seq`.
  - Small: segue a ordem dos shards, como antes.
  - `direct::sent` cobre feed e sealed antes de `drop(guard)`, então nenhuma janela fica sem marca.
  - No caminho `!have_work`, todo o sealed está vazio, então não sobra nada.
- **`WriterWaiters` (1893-1921):** é um par Dekker com SeqCst dos dois lados (`fetch_sub` seguido de load dos waiters, contra `fetch_add` seguido de load de `writing`). Wake perdido é impossível; e mesmo se acontecesse, o timeout de 1 ms do `wait_on_address` limita a espera.
- **`partition_overlapping_small_writes`:** a varredura por componentes estritos com `covered_to` acumulado não deixa sobrar overlap.
  - O atalho de cobertura total troca os vetores, e `clear_submit_batch` limita a capacidade dos dois.
  - `assemble_block_with`: a janela de `partition_point` depende de `len ≤ SMALL_MAX`, e isso tem debug_assert. A ordem por endereço é restaurada quando `more` ou `cursor > span_end`.
- **Risco residual (nit):** se der panic entre `take_all` e `consolidate` (o `expect("queued copies have a fed heap")`), o sealed fica cheio. Como o mutex é recuperado com `into_inner`, no release o próximo `Sealed::take` devolve ao produtor o lote velho. Só acontece depois de um panic.

**host.rs + host/card_runs.rs**
- **`absorb` (card_runs 39-55):** exige mesmo skew e união contígua dentro da reserva original (`self.at + self.groups ≤ other.at`). O `at` continua avançando por `span.pieces`, então a capacidade de `differs` e o fallback não mudam.
- **`head`:** zera a cada shadow e a cada range sem comparação (host 8717-8741). O índice `head` é tirado antes do push, então aponta para o range certo.
- **Leitores de resultados:**
  - Em 9026, 9243-9270 e 9512, os ranges absorvidos indexam pelo dword do head (`pass.at` deslocado).
  - Em `inflight_tickets_landed` (4188) e no despacho do fetch em voo, só entram ranges com `groups != 0`.
  - Os dwords reservados que ficaram sem uso nunca são lidos.
  - `inflight_piece_from` (3536) depende só de `first + i` e `skew`, não de `span.from`. Por isso o slot de um range absorvido bate com o que o shader do head copiou.
- **`tickets.get … else continue` (9270):** equivale ao antigo `fetched.contains` + `return false`, porque todo piece flagged recebe ticket.
- **`readbacks`:** só funde cópias consecutivas da mesma origem que se encostam nos dois lados, então os offsets de destino (`at`) ficam intactos.

**descriptor.rs / stage.rs**
- **Stripe com `PARKED` (~1250-1313):** o último writer limpa o bit e acorda os leitores. O CAS do leitor parte exatamente do estado observado, e o timeout de 1 ms cobre a corrida com o `fetch_and`. Não achei wake perdido que cause espera longa.
- **`stripe()`:** a função é determinística por slot, então não há alias que quebre a correção, só contenção.
- **Nits:** o contador de "done" perdeu 1 bit (sobram 47, irrelevante). Writers ≥ 65.536 transbordariam para o bit `PARKED` (irreal).
- **`write_words_in_table`:** tirar a segunda chamada de `will_write` é seguro, porque `table_writing` é idempotente por thread (`LOCKED`, thin.rs 1374).
- **`history_window`:** os índices batem com logs de números consecutivos. Faltar entrada devolve `None`, que preserva o fallback de varredura completa.
- **`met_in`:** `MET_LOOK` só dá `true` a mais (conservador).

**renderopt.rs (67-85)**
- `locks` agora tem `count.min(4096)` entradas e é indexado com `index % STRIPES`. Fica dentro dos limites sempre que `index < count`, o que `keys[index]` já exige.
- **Mudança de comportamento (não é bug):** o modo striped agora vem ligado por padrão. Uma possível inversão de ordem de locks já existia antes da mudança e independe do modo: `event_record` pega o lock da tabela e depois o slot, enquanto `made.lock` seguido de `write_record` pegaria o slot e depois a tabela. Não confirmei que `apart_from_makings` pega o lock do slot.

**draw.rs**
- **`published_spans`:** os 6 `spans_dirty = true` viraram `published = None`, um por um (2571-2620).
- **Cache `heap_tables` (3402, 4684, 4721):** `set_heaps` invalida com `current = false`, e o reset volta ao `Default`. `strides_gpu`/`shifts_gpu` são campos fixos do host (descriptor/host.rs 1277-1285), então perder a comparação de `gpu` antes do cache não deixa endereço velho.
- **`HeapPass`:** só subiu de escopo; a semântica continua igual.

---
