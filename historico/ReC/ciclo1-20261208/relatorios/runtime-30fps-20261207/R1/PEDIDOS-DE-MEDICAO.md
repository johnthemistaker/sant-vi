# Pedidos de Medição — Frente R1 (Arquitetura de CPU para ≥ 30 FPS em 1080p)

**Meta de aceite (`PLANO.md`):** 1080p DLSS Qualidade (render 1280×720), FG off, DXR ligado, `texture_detail=full`, cidade densa (save 70%), em **duas cenas**:
- **Parado:** `r3-carregar-parado.txt`
- **Andando:** `r6-andar-cidade.txt` (40 s andando a partir de 175 s)

**Critérios:** mediana **≥ 30 FPS reais**, **p10 ≥ 27 FPS**, **p99 ≤ 50 ms**, **zero quadros > 100 ms** em 60 s após aquecimento, e **paridade visual total** (prints na mesma câmera sem artefatos, piscadas ou geometria faltando).

---

## Nota crítica sobre cache quente de shaders
Nenhum dos 4 patches de R1 (`0001–0004`) toca `crates/larp-shader/`.
- Para testar usando **100% do cache quente do João** sem recompilar shaders, aplique `0001–0004` sobre **`d0f53c3`** (P5 sem o commit `0006` de `larp-shader`) — já verificado com `git apply --check` 100% limpo!
- Alternativamente, a branch `local/runtime-r1` (`dc95acd`) aplica sobre `local/otim-p5` (`703a343`) se quiser medir já com `LARP_VEC_SMEM` disponível (em cache isolado).

---

## Passo 0 — Testes unitários (antes de abrir o jogo)

No build com `0001–0004` aplicados sobre `d0f53c3` (ou em `local/runtime-r1`):
```powershell
cargo test -p larp-gpu cards_own_seqlock fedheap_direct_flag async_submit_tests buffer_seq_tests fast_bind_cache_tests
```

---

## Passo 1 — Captura Tracy 0.14.1 com Commit `0001` (fechar o orçamento dos 45 ms)

Aplicar `0001` sobre `d0f53c3` (ou compilar `--profile tracy --features tracy` com os 4 patches aplicados e todas as flags R1 OFF).
Capturar 20 s no **Tracy 0.14.1** em 1080p DLSS Q FG off:
1. **`r3-carregar-parado.txt`** (controle parado)
2. **`r6-andar-cidade.txt`** (janela andando)

Exportar `zonas.csv` e `zonas-self.csv` para verificar:
- Quanto tempo real de parede consomem as zonas novas: `heapfeed: written`, `heapfeed: take_for_send`, `subrender: frame_run_render_phases`, `draw: rebuild table list`, `present: execute_own`.
- Se `title: submits` (`submission`) bloqueia `title: render` por 8 ms inteiros ou sobrepõe parte do quadro.
- Qual thread fecha a cauda dos ~45 ms (workers 0–4 vs 5–7 vs `title: main/update` vs `title: submits`).

---

## Passo 2 — A/B isolado de cada pilar R1 (mesmo binário release em `d0f53c3` + `0001–0004`, cache quente)

Usar `--stream-budget` igual em todos os braços (ex.: `auto` para isolar CPU pura; repetir o vencedor também em `sb2800`/`sb3200` no Passo 3). Rodar cada braço em **`r3` (parado)** e **`r6` (andando)**, comparando com o **Controle** (todas as flags R1/P5 OFF):

| Braço | Flags | O que provar & o que vigiar |
|---|---|---|
| **R1-ctl** | *(todas OFF)* | Linha de base limpa (FPS mediana/p10, p99, max frame, `preparing`, GPU busy %, VRAM). |
| **R1-fedheap** | `LARP_FEDHEAP_DIRECT=1` | **Verificar no log:** `"mapped directly in GPU_UPLOAD VRAM (LARP_FEDHEAP_DIRECT=1)"` (confirmar que não caiu no fallback). Medir ganho de FPS/p99, queda de `preparing`, e num passe curto com `LARP_CARD_TIMES=1` confirmar: (a) queda de `copy_queue` de ~5.400 → ~460 cópias/quadro e ~56 → ~28 MB/quadro, (b) tempo GPU dos passes não piorou em `GPU_UPLOAD` vs `DEFAULT`. Checar prints (constantes, materiais, partículas, instâncias). |
| **R1-async** | `LARP_ASYNC_SUBMIT=1` | **Verificar no log:** `"LARP_ASYNC_SUBMIT=1, dedicated larp-submit pipeline enabled"`. Medir ganho de FPS mediana/p10 e p99 em `r3` e `r6`; verificar zero travada/deadlock/flicker em 60 s andando; checar no Tracy que `title: submits` caiu de ~8 ms para <1 ms e o trabalho corre em `larp-submit`. |
| **R1-bind** | `LARP_FAST_BIND_CACHE=1` | **Verificar no log:** `"LARP_FAST_BIND_CACHE=1"`. Medir ganho de FPS mediana/p10 e p99 em `r3` e `r6`; verificar zero corrupção de geometria/sombras/buffers. Testar também um braço extra com `LARP_FAST_BIND_CACHE=1;LARP_COPY_MEMO=1` para medir `CopyMemo` agora livre dos 216 wipes/quadro. |

---

## Passo 3 — Braço combinado (R1 + vencedores P5 + escalonamento 6C/12T)

Somente com os braços que mostraram ganho limpo e paridade visual no Passo 2:

| Braço | Combinação sugerida | Objetivo |
|---|---|---|
| **R1-combo-w8** | Vencedores de R1 (`LARP_FEDHEAP_DIRECT=1`, `LARP_ASYNC_SUBMIT=1`, `LARP_FAST_BIND_CACHE=1`) + vencedores de P5 (`LARP_FAST_SUBRENDER_TRACK=1`, `LARP_OVERLAP_COPY_SEND=1`, `LARP_SPLIT_TABLE_COUNTS=1`) | Medir ganho composto em `r3` e `r6` (1080p FG off). |
| **R1-combo-w6** | Mesmo combo + `LARP_SUBRENDER_WORKERS=6` | Testar se reduzir oversubscription nos 6 núcleos do 8400F melhora p10/p99 quando `larp-submit` está ativa. |
| **R1-combo-w7** | Mesmo combo + `LARP_SUBRENDER_WORKERS=7` | Ponto intermediário de escalonamento em 6C/12T. |
| **R1-combo-w5** | Mesmo combo + `LARP_SUBRENDER_WORKERS=5` | Verificar impacto quando a GPU encostar nos ~33 ms (reativa `async_compute` do título). |
| **R1-combo-tracy** | Melhor braço com `--profile tracy --features tracy` | Confirmar o novo caminho crítico após os cortes de R1 e orientar **R1 Fase 2** se ainda faltar ms para ≥ 30 FPS (ex.: `ReadProcessMemory` `1.478` syscalls/quadro em `safecopy`, `pager` `VirtualAlloc`/`Free` 1,36 ms/quadro, ou `Host::present` assíncrono). |
