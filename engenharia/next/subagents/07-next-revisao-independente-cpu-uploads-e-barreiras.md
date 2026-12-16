# Next • revisão independente CPU, uploads e barreiras

- **Thread pai:** `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070` (Runtime Performance Reengineering)
- **Thread ID:** `thread:delegated-task:command%3Amcp%3A57da91a5-e9f3-4831-a1b5-8204787e4028%3Adelegate-task%3A0b494679-0ee5-49cd-b36e-803d20bf84c1`
- **Provider / Modelo:** `claudeAgent` / `claude-opus-5-5`
- **Status:** `completed`
- **Criado em:** `2026-12-13T22:30:42.200Z`
- **Atualizado em:** `2026-12-13T22:33:32.064Z`
- **Branch:** `teste-nvidia-fg2-vram`
- **Itens de texto copiados:** 1 prompt, 18 thinking/reasoning, 3 mensagens/respostas (de 43 itens totais na atividade)

---

## Prompt (item #0 · 2026-12-13T22:30:42.201Z)

Act as the review sub-agent for this task.

Revisão adversarial independente somente leitura no repo S:/Sant-VI-dev/engenharia/next/src, git diff 2af5020 -- crates/larp-gpu/src. Examine especialmente as mudanças já feitas pelo integrador em heapfeed.rs, list/thin.rs, host.rs, barriers.rs e residency.rs. Procure corridas, lifetime, alias, comandos perdidos e risco de TDR em 8GB. Verifique se o perfil com 4 tradutores, LARP_BARRIER_MERGE=1, LARP_HEAP_DIRECT=0 ou 1 é seguro. Proponha ajustes concretos se necessário e diga se há bloqueio. Só leitura, zero jogo, GPU ou compilação, não tocar D:, não delegar, não publicar. Retorne resultados objetivos mesmo quando não encontrar problemas, em até 8 minutos. Nenhum relatório em disco.

---

## Thinking #1 (item #1 · 2026-12-13T22:30:47.081Z)

I'm starting a read-only review of the diff between commit 2af5020 and the larp-gpu source under crates/larp-gpu/src in the S:/Sant-VI-dev/engenharia/next/src repo. I've got an 8-minute limit, so I need to keep it efficient.

---

## Thinking #2 (item #4 · 2026-12-13T22:30:52.838Z)

I'm opening the residency.rs gate function to see how it works, and checking the host's copy_send context alongside it.

---

## Thinking #3 (item #6 · 2026-12-13T22:30:56.687Z)

I'm checking whether the copy queue's skipped gate matters. A later texture user on that queue still goes through execute() and waits, so the skip is fine there. What I still need to rule out is whether the destination buffer could sit in a heap created as NOT_RESIDENT.

I'm checking where texture_heap_flag is actually used, and whether the placed buffers in the heapfeed heaps could ever be created with CREATE_NOT_RESIDENT.

---

## Thinking #4 (item #9 · 2026-12-13T22:31:02.729Z)

I'm checking whether the copy queue handles anything besides buffer uploads for textures, so I'll grep its other ExecuteCommandLists call sites. Pooled textures are skipped and never enqueued, and the copy destinations are buffers, which looks fine. The open question is whether those buffers could be placed in a NOT_RESIDENT heap, so I'm tracing where the texture heap flag is used.

Those two copy-destination questions are settled, so I'm moving on to the larger diffs. heapfeed.rs and thin.rs are 726 and 925 lines, so I'll start by reading the heapfeed diff.

---

## Mensagem Intermediária #1 (item #10 · 2026-12-13T22:31:02.730Z)

Estou revisando o diff: host/residency/barriers lidos; agora heapfeed.rs e list/thin.rs.

---

## Thinking #5 (item #12 · 2026-12-13T22:31:08.779Z)

I'm checking the concurrency here: the wait uses a 1 ms timeout, so it can't block forever. The finish/wait ordering looks like a standard Dekker pattern under SeqCst, so a lost wakeup shouldn't happen, and WaitOnAddress returns right away if the count has already changed. I'm now looking at a possible issue with wait_on_address.

I'm checking whether `finish` wakes all waiters or just one: if it's a single wake and several translator threads wait on the same counter, one could be missed until the 1 ms timeout recovers it. I also want to confirm whether the removed `note_hitch_us` call is used anywhere else.

---

## Thinking #6 (item #14 · 2026-12-13T22:31:21.670Z)

I'm checking whether the partition logic still gets the same results. The new sweep records a queued span as a conflict when its start is before the end of the current small write and its end is past the component's start. A span that sits entirely left of the component gets consumed by the sweep but not recorded, which seems fine since it doesn't conflict with anything.

Now I'm checking the leftover cases: a span that reaches past the component's start can only overlap writes in that component, since the component's union is contiguous with no gaps. A span that carries beyond the component's end gets recorded once and still covers later components it reaches, so the result holds. Next I want to look at the transitive closure in the old code, starting with small writes that overlap m.

Now I'm checking whether the whole-batch fast path's bounds hold: if small_min and small_max are the true extremes of the writes, every write overlaps each span, so the shortcut is safe. I still need to confirm how send() computes those values, and how zero-length writes behave under the old overlap test.

Now I'm checking how `writes` gets sorted by `(at, seq)` after the partition, and whether anything downstream depends on the old seq order. I'll look at the send code after the partition to confirm the clean writes and overlaps end up sorted the way they need to be.

---

## Thinking #7 (item #16 · 2026-12-13T22:31:23.502Z)

I need to check the small_min and small_max values that come from take_all, so I'll grep for them.

---

## Thinking #8 (item #18 · 2026-12-13T22:31:37.059Z)

I'm checking whether the min and max of the pending writes actually bound the shard range, since retained unflushed writes from an earlier drain might sit outside it.

Now I'm checking whether the full-cover fast path can misfire: if a write falls outside the span bounds, it would just be moved to the overlap set, which is conservative but safe. The real risk would be a write outside the bounds that overlaps a span while the span gets filtered out, and the old code had the same filter, so nothing regressed. I'm also looking at whether the overlap_bytes cache keyed by first and count could collide across distinct groups, which seems unlikely since each block's first is unique.

I'm checking whether the restore condition in assemble_block_with is enough to keep the group sorted for the next split window. If no write extends past span_end, nothing later needs it, but a retry that keeps the full group after a partial flush could leave it unsorted.

Now I'm checking how the pair fast path and the overlap_bytes fast path behave across split windows, since a group that stays unsorted could break the next window's partition. I'm also confirming that the scratch borrows end before the copy and that retained writes get handled in the next flush call.

Now I'm checking how the WriterWaiters wait uses SeqCst ordering, and whether the wake path calls WakeByAddressAll, so I'll grep for address_wait.

---

## Thinking #9 (item #20 · 2026-12-13T22:31:41.635Z)

I'm dropping the HITCH_HEAPFEED note_hitch_us call, which looks like a telemetry regression: heapfeed_ms would always read 0 in the hitch report. It may be a deliberate removal, so I'll flag it as a nit. I also want to check whether every WRITING/SHARD_WRITING fetch_sub goes through WRITER_WAITERS.finish.

I'm going to check whether the other fetch_sub call sites on WRITING and SHARD_WRITING all go through WRITER_WAITERS.finish. If one doesn't, a waiter would only stall until the 1ms timeout, so it's bounded rather than a hang. I'll grep for fetch_sub to confirm.

---

## Thinking #10 (item #22 · 2026-12-13T22:31:43.560Z)

The heapfeed check is fine, so I'm moving on to the thin.rs diff, which at 925 lines is the biggest one. I've used about four to five minutes of my time budget, so I'll skim it quickly.

---

## Mensagem Intermediária #2 (item #23 · 2026-12-13T22:31:43.560Z)

heapfeed ok até aqui; lendo list/thin.rs (maior parte do diff).

---

## Thinking #11 (item #25 · 2026-12-13T22:31:55.528Z)

I'm checking the worker handoff: when `run()` returns `Some(next)`, the current recording goes back onto the ready queue with `scheduled` still set, so nobody else will requeue it and a worker will pick it up. What I still need to confirm is whether the chunk state is consistent at that point, since this runs after `finish_chunk` but before `next_chunk`.

Next I'm checking whether the lock ordering is safe: the handoff holds the recording's inner lock and only uses try_lock on the ready queue, so that should rule out a deadlock. I also want to confirm that a recording can only sit in the ready queue once, and that the closed and wake flags behave as expected on the handoff path.

I'm going to look at the `UPLOAD` drop in `impl Front` around line 243, since a double free could happen if those words also go to a recording that frees the upload after translation. I also want to check the `Drop` for `Recording`: the untranslated chunks it returns could still hold upload pointers, which would leak boxes if the translated chunks free them.

Next I'm checking the `Drop` path for `Recording` and the memory behavior of the BACKS selection, since leftover untranslated chunks could hold upload pointers that never get freed. I'll also look at the worker stack size across threads, then open the code around those spots.

---

## Thinking #12 (item #27 · 2026-12-13T22:32:01.559Z)

I'm checking whether `leave()` can run after the words have already been handed off, since that would mean `self.words` was taken and is now empty. If the recording gets abandoned, I also need to see whether the translator skips chunks that were never finished.

I'm checking whether `leave()` is ever called after the words have been handed off and taken out of `self.words`, and whether abandoned chunks that the translator skips would leave their Upload boxes unfreed. I also want to look at what Upload owns, whether a partially handed stream could still be referenced, and whether any other path frees those words on reset, which would be a double free. Next I'll view the code around line 1936 and the places where `leave()` is called, plus Front Drop.

---

## Thinking #13 (item #29 · 2026-12-13T22:32:09.160Z)

Checking whether the recording-dropped-with-pending-chunks case can actually happen: if the Arc is still held while the recording sits in READY, the workers still run it, so I think that leak path is closed. Next I'm turning to the `submitted` function.

I'm checking how the submitting thread waits and whether it could deadlock with the worker handoff. With early_priority off by default, nothing ever sets `required`, so `take_required` returns None and the handoff never fires. With the env flag on, submits mark their recordings as required and workers hand off only non-required ones, which should eventually get picked up when a submit requires them. The `waiters` check also blocks handoff while someone is waiting on the current recording, so I don't see a deadlock there.

---

## Thinking #14 (item #31 · 2026-12-13T22:32:19.127Z)

Checking whether `required` is ever reset: it's set only on submit, and recording is per-front, so after submit it's done and that's fine. Next I'm looking at the wake condition in the worker's `needs_wake`, which wakes on progress waiters or on close with waiters, and how a thread waiting with `whole=true` registers.

Now I'm checking the handoff case, where the worker might pass a recording back to the ready queue while a submitter is waiting on it. If `required` gets set right after the worker has checked it, the submitter still claims the recording from the ready queue and runs it inline, so nothing is lost. I'm also checking that only one thread runs a given recording at a time, via the `scheduled` flag and exclusive removal from the ready queue.

I'm checking whether the handoff could leave a thread-local translator state behind, since a back list can move between threads between chunks. I'll grep for `thread_local` in the list module to see if any translation state lives per-thread rather than inside the List.

---

## Thinking #15 (item #33 · 2026-12-13T22:32:22.606Z)

I'm checking the give_back_to change: if kept_local is an error because the thread's TLS is gone, the streams get freed rather than spilled to the global pool, which seems fine. When the local store is just full, the leftovers go to the global pool. Next I need to look at the streams inside the while loop that have capacity above 16*CHUNK.

Next I'm going to look at what actually happens in the function, since the streams with capacity above 16*CHUNK inside the while loop are still unclear to me.

---

## Thinking #16 (item #35 · 2026-12-13T22:32:33.333Z)

I'm checking where the give_back call actually lives now: it seems to have moved from the end of the run into Recording's Drop, which is why the translated chunks stay alive until the recording itself is dropped.

I'm now checking the memory side: none of these changes touch VRAM allocation, the residency change only drops a gate on the copy queue, and the barrier and dedup changes are both more conservative. Next I want to confirm the tie-breaking in the covers check of step 2 holds, since the earlier kept entry always wins and covers looks transitive.

I'm working through the FULL branch of `retain` now: keeping a NO_ACCESS global barrier alongside FULL looks valid, and keeping the first FULL changes ordering only slightly. I also want to confirm the non-merge path still keeps duplicate split halves so they stay paired.

I'm going to grep the codebase for LARP_HEAP_DIRECT to see whether direct-mode writes skip the partition logic, since the diff didn't touch direct code.

---

## Thinking #17 (item #38 · 2026-12-13T22:32:53.637Z)

I'm checking what HEAP_DIRECT=1 does: it places the fed heap in GPU_UPLOAD (ReBAR) memory, which on an 8GB card takes up VRAM the CPU can see, and I still need the heap size. The diff doesn't touch that path. Since direct mode uses the single-lock feed path and skips the shard path, the new partition and coalesce changes to shard writes would mostly have no effect while it's on.

I'm checking whether the copy path is safe with direct mode on: copies only target buffers, since CopyBufferRegion can't write to textures, and pending entries are textures only, so the fed heap's buffer can't be hit by a texture-only flag. The one thing to watch is if a future change adds texture copies to copy_send.

Next I'm checking the copy path: with direct mode on, copy_send only moves buffers, and CopyBufferRegion can't write textures, so the fed heap is safe. I'm also confirming that the thread count, the stack sizes, and the barrier dedup fix don't add GPU work or VRAM that could push the 8GB card toward a TDR.

I'm looking at the barrier-merge logic now: the old FULL path dropped split halves when merging was off, which could orphan barriers and trigger a debug-layer error, and the fix applies to both modes. Next I'm checking whether the pair fast path's adjacency condition still produces a correct union window when one barrier sits inside the other, or when a split chain leaves a group of exactly two.

I'm checking the overlap fast path: the sequence cache is keyed by first block and count, and the retry loop could break a flush and start a new one, which is fine since the cache is rebuilt. I'm also confirming that `latest` takes the max sequence, which matches the old behavior for sharded writes.

I'm checking `overlap_bytes`: when the latest sequence covers the window, it returns the scratch slice directly and leaves `block_buf` alone, which seems fine since only the copy path reads those bytes. Next I'm looking at `Front::leave` in thin.rs to confirm that `self.words` only holds commands not yet handed over, and whether `hand_over` really moves them with `mem::take` or might leave copies behind.

I'm going to look at `hand_over` to see whether it actually moves the words out with `mem::take`, or whether it leaves copies behind.

---

## Thinking #18 (item #40 · 2026-12-13T22:33:14.592Z)

I'm checking whether the grouped bindings prefix fast path could skip over an UPLOAD op, and I'm assuming the prefix only covers binding ops. Then I'm looking at `put`'s early return when recording is none, to see whether an upload allocated without a recording leaks its box. That looks pre-existing and the test covers it.

I'm checking whether `leave()` can safely free the upload block, since the GPU could only reference it if commands were already translated, and these weren't. The open question is whether `begin` calling `leave()` on reset could still leave the caller holding a pointer into that block.

I'm wrapping up the review now and going to list the findings. The main point is that nothing blocks the change. There is one nit: removing the heapfeed hitch note means the report always shows zero for heapfeed_ms, so the call should go back into writers_done.

Now I'm going over the remaining risks: retained writes in sc.writes that fall outside the small bounds, and whether a recording dropped with untranslated chunks could still leak an upload block. Both look minor, and the barrier changes only make things more conservative, which should help with TDR risk.

Now I'm thinking about the ReBAR memory point: that's pre-existing, it needs a large BAR, and on an 8GB card it counts against the VRAM budget. The diff doesn't touch it, and with HEAP_DIRECT=1 the shard path is bypassed, so the new partition code does nothing there.

---

## Resposta Final (item #41 · 2026-12-13T22:33:28.960Z)

**Não há bloqueio.** O perfil com 4 tradutores, `LARP_BARRIER_MERGE=1` e `LARP_HEAP_DIRECT=0` ou `1` parece seguro pela leitura do código. Revisei `git diff 2af5020 -- crates/larp-gpu/src` (5 arquivos, +1527/−268) só lendo: nada de compilação, jogo, GPU ou D:, e nenhum arquivo gravado.

**barriers.rs: seguro, e as mudanças corrigem defeitos reais**
- `access_covers`: antes, qualquer acesso "cobria" `ACCESS_COMMON` (porque `a & 0 == 0`). Com isso, uma barreira COMMON podia ser apagada por uma de SRV, o que pode virar condição de corrida na GPU e TDR. A correção está certa.
- `dedup_globals_with`: antes, ao encontrar `FULL`, o caminho com merge desligado descartava metades de barreira dividida e entradas `NO_ACCESS`. Agora elas são mantidas nos dois modos. O desempate entre máscaras equivalentes (fica a mais antiga) e a cobertura transitiva estão certos. O teste com todas as combinações de 3 entradas cobre isso.
- O resultado só mantém mais barreiras do que antes, nunca menos. Não aumenta o risco de TDR.

**residency.rs / host.rs: seguro**
- `execute_buffer_copies` deixa de chamar `gate` só em `copy_send`. Essa lista é reaberta antes de cada uso e contém apenas `CopyBufferRegion`. Só texturas somente-leitura são criadas fora da memória da placa e entram na fila de residência (`resource.rs:2338`), e `CopyBufferRegion` não aceita textura como operando. A fila de cópia continua passando por `gate` em qualquer `execute()` posterior.
- Ajuste sugerido: colocar um `debug_assert` ou comentário em `copy_send` dizendo que qualquer `CopyTextureRegion` futuro tem de voltar para `execute()`.

**heapfeed.rs: correto, com uma pendência de telemetria**
- **`partition_overlapping_small_writes`:** a varredura ordenada agrupa escritas que se sobrepõem de fato. Cada grupo é um intervalo contínuo, então um intervalo grande que toca o grupo toca alguma escrita dele, e `covered_to` leva a cobertura adiante sem erro. O resultado é igual ao do algoritmo antigo, e o teste aleatório de 400 rodadas compara os dois.
- **Atalho de cobertura total:** é seguro. No pior caso trata como sobreposta uma escrita que não é, o que só custa desempenho.
- **`assemble_block_with` e `GroupSequence`:** a janela de `SMALL_MAX` é limitada porque nenhuma escrita pequena passa desse tamanho. A ordem por endereço é restaurada quando ainda há janela seguinte. O caminho rápido de "escrita mais nova cobre a janela inteira" está correto, e o par exato também.
- **`WriterWaiters`:** a sincronização com `SeqCst` dos dois lados evita perder o aviso, o sistema acorda todos os que esperam (`WakeByAddressAll`) e a espera tem limite de 1 ms. Não há risco de travar para sempre. Todos os decrementos passam por `finish`.
- **Pendência:** a chamada `note_hitch_us(HITCH_HEAPFEED, …)` foi removida de `writers_done`. Com isso, o `heapfeed_ms` do relatório de travadas (`host.rs:14385`) passa a mostrar sempre 0, o que engana o diagnóstico. Ajuste: voltar com `crate::host::note_hitch_us(crate::host::HITCH_HEAPFEED, elapsed.as_micros() as u64)` antes de `waited_long`.
- **Com `LARP_HEAP_DIRECT=1`:** o `direct.rs` não mudou no diff. O cabeçalho dele diz que, com o modo ligado, as escritas não passam pelo caminho por fragmentos, então o código novo de partição fica praticamente inativo; só a nova espera de `writers_done` vale. A pilha de alimentação na memória de upload da GPU (que exige BAR grande e consome VRAM) já existia antes do diff.

**list/thin.rs: correto**
- **`Front::leave`:** agora libera os `Upload` que ainda não foram entregues, onde antes eles vazavam. Só percorre comandos inteiros (o teste com um cabeçalho falso dentro de `RESET` confirma), e as partes já entregues saíram de `self.words` por `mem::replace`. Não há liberação dupla. Os blocos liberados nunca chegaram à GPU.
- **Fila `chunks`/`finished`, `take_finished` e `take_all` no `Drop`:** consistentes. Nenhuma parte fica em processamento quando a gravação é destruída.
- **Repasse entre tradutores (`handoff`):** só acontece com `LARP_THIN_EARLY_PRIORITY=1`, porque sem isso `required` nunca é ligado. No perfil padrão de 4 tradutores ele fica inativo. Ligado, também é seguro: a gravação volta para `READY` com `scheduled` ainda ligado, enquanto o tradutor segura o lock dela, e ele não a toca depois de retornar. `try_lock` evita impasse. Não há estado por thread na tradução além do pool de buffers.
- **`back_list` filtrado por `compute`:** evita reaproveitar a lista de um tipo de fila na outra. Pilha de 8 MiB × 4 tradutores não é problema.
- **Risco residual pequeno, que já existia:** se uma gravação for destruída com partes nunca traduzidas, `give_back` devolve as palavras sem liberar os `Upload`. Isso não deve acontecer, porque `READY` mantém a referência até alguém traduzir.

**Risco de TDR em 8 GB:** nenhuma mudança aloca VRAM nem aumenta trabalho da GPU. Barreiras ficaram mais conservadoras, cópias continuam esperando pelo fence da fila de cópia, e a espera de residência continua para tudo que usa textura.

**Ajustes concretos, nenhum bloqueante:**
1. Restaurar `note_hitch_us(HITCH_HEAPFEED, …)` em `writers_done`.
2. Pôr o `debug_assert`/comentário em `copy_send` sobre manter `CopyTextureRegion` em `execute()`.
3. Manter `LARP_THIN_EARLY_PRIORITY` desligado no perfil até haver um A/B próprio.
4. Conferir à parte se `sc.writes` pode carregar escritas fora de `[small_min, small_max)` entre envios. O filtro de intervalos já existia antes do diff, e não confirmei isso dentro do prazo.

---
