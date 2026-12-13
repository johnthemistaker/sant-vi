# R1 Fase 2 — Pedidos de Medição (Sobre `LARP_FEDHEAP_DIRECT=1`)

**Branch:** `local/runtime-r1b` (`48ecee0` = `local/runtime-r1q` `a82f062` + patches `0005..0008`).  
**Cache de shaders:** **100% preservado** (nenhum patch toca `crates/larp-shader`).  
**Regra desta rodada:** **todo braço entra combinado com `LARP_FEDHEAP_DIRECT=1`** (já vencedor confirmado na Fase 1: +2,0 FPS parado / +1,2 FPS andando, p99 63 → 54 ms).  
**Cenários obrigatórios:** **1080p DLSS Qualidade, FG off, DXR on, `texture_detail=full`** (settings do João), em **ambos**:
1. **`r3` (parado na cidade densa, save 70%)**;
2. **`r6-andar-cidade.txt` (andando na cidade densa)**.

> **Nota sobre ruído (±1,8 FPS observado entre aberturas iguais em `ctl p5a`):** para separar ganhos de 1–3 FPS do ruído, intercalar **ABAB** (mínimo 2× por braço em `r6` e 3× no braço vencedor/combo em `r3`), ou rodar o bloco isolado 1× primeiro para triagem rápida e depois confirmar os melhores em ABAB 3×.

---

## 1. Build e Testes Unitários

```powershell
# A partir do worktree R1\wt-r1b (branch local/runtime-r1b, commit 48ecee0)
# 1. Testes unitários dos módulos novos (heapfeed + draw)
cargo test -p larp-gpu --lib heapfeed::tests
cargo test -p larp-gpu --lib draw::fast_table_rebuild_tests
cargo test -p larp-gpu --lib draw::fast_draw_state_tests

# 2. Build release (cache quente de shaders mantido)
#    -> bin-r1b
cargo build --release -p larp

# 3. Build Tracy (opcional, para a captura de confirmação da seção 3)
cargo build --profile tracy --features tracy -p larp
```

---

## 2. Matriz A/B de Desempenho (Todos os Braços com `LARP_FEDHEAP_DIRECT=1`)

| Braço | Variáveis de ambiente | O que mede | Cenários |
|---|---|---|---|
| **`ctl-fed`** *(controle da Fase 2)* | `LARP_FEDHEAP_DIRECT=1` | Base vencedora da Fase 1 (todas as flags da Fase 2 OFF) | `r3` + `r6` |
| **`r1b-table`** *(prioridade #1)* | `LARP_FEDHEAP_DIRECT=1`<br>`LARP_FAST_TABLE_REBUILD=1` | Isola o corte em `draw: rebuild table list` (33,9 ms/f somados; 2,76 ms = 22,1% em `P1: lighting`) | `r3` + `r6` |
| **`r1b-fastfed`** *(prioridade #2)* | `LARP_FEDHEAP_DIRECT=1`<br>`LARP_FEDHEAP_FAST_DIRECT=1` | Isola remoção de 8.751 `_mm_sfence()`/f + 17,5k `LOCK XADD`/f + TLS `cards_own` no `heapfeed` | `r3` + `r6` |
| **`r1b-drawstate`** *(prioridade #3)* | `LARP_FEDHEAP_DIRECT=1`<br>`LARP_FAST_DRAW_STATE=1` | Isola dedup de `used_pipeline`/`keep` por lista + TLS batching de `DRAWN`/`CONSTANTS_IN_PLACE` | `r3` + `r6` |
| **`r1b-all`** *(combo R1 Fase 2)* | `LARP_FEDHEAP_DIRECT=1`<br>`LARP_FEDHEAP_FAST_DIRECT=1`<br>`LARP_FAST_TABLE_REBUILD=1`<br>`LARP_FAST_DRAW_STATE=1` | Efeito combinado de toda a Fase 2 sobre `FEDHEAP_DIRECT=1` | `r3` (ABAB 3× vs `ctl-fed`) + `r6` (ABAB 2×) |
| **`r1b-combo-total`** *(combo geral + vencedores P5/v1.2.4 + streaming 3600)* | `LARP_FEDHEAP_DIRECT=1`<br>`LARP_FEDHEAP_FAST_DIRECT=1`<br>`LARP_FAST_TABLE_REBUILD=1`<br>`LARP_FAST_DRAW_STATE=1`<br>`LARP_SPLIT_TABLE_COUNTS=1`<br>`LARP_OVERLAP_COPY_SEND=1`<br>`LARP_TEXTURE_AT_CACHE=1`<br>`LARP_COPY_MEMO=1`<br>`LARP_DESCRIPTOR_STRIPES=1`<br>`--stream-budget 3600` | Máximo alcançável sem mexer em qualidade visual nem shaders (alvo: aproximar ou bater 30 FPS reais) | `r3` (ABAB 3× vs `ctl-fed`) + `r6` (ABAB 2×) |

### Verificações obrigatórias nos logs e prints
1. **Ativação confirmada no `play.log`:**
   - `r1b-fastfed` / `r1b-all`: confirmar linha `"mapped directly in GPU_UPLOAD VRAM (LARP_FEDHEAP_DIRECT=1, LARP_FEDHEAP_FAST_DIRECT=1: batched WC flush + TLS counters/cards_own)"`.
   - Zero mensagens novas de `"draw: dropped"` ou `"table lists could not be put in one scratch chunk"` em `r1b-table` / `r1b-all`.
2. **Paridade visual (sem degradação):**
   - Comparar prints `print-0160s.png` / `print-0200s.png` de `r1b-all` e `r1b-combo-total` contra `ctl-fed` (checar ausência de artefatos em materiais, instâncias, sombras, água, iluminação e HUD).
   - Em especial para `LARP_FEDHEAP_FAST_DIRECT=1`: observar 20 s de movimento (`r6`) procurando qualquer flicker de matriz/instância/material que indicaria falta de `sfence` em algum hook de escrita fora dos pontos de flush (`flip`, `enqueue`, `kick`, `view_finish`, `submit`).
3. **Métricas de fluidez (além da mediana):**
   - Registrar **FPS mediana**, **p10**, **p99 (ms)** e **quadro máximo em jogo (ms)** (meta: p10 ≥ 27 FPS, p99 ≤ 50 ms, zero quadros > 100 ms).

---

## 3. Captura Tracy de Confirmação (Com `0005` + Flags Vencedoras ON)

Assim que `r1b-all` passar no A/B:
- Capturar 20 s em **`r3` parado** com o binário **Tracy de `local/runtime-r1b`** e **`LARP_FEDHEAP_DIRECT=1` + flags vencedoras ON**.
- Objetivos dessa captura:
  1. Confirmar diretamente no Tracy a queda em `heapfeed: written` (37,0 → ? ms/f) e `draw: rebuild table list` (33,9 → ? ms/f, e dentro de `P1: lighting`: 2,76 → ? ms/f).
  2. Usar as novas zonas coarse do Commit `0005` (`draw: bind`, `draw: stage_lists`, `draw: input_buffers`) para decompor exatamente os **11,59 ms restantes de `P1: lighting`** em **`larp` (`State::bind`) vs código nativo do título**, decidindo se a Fase 3 ataca o resto de `State::bind` ou parte direto para o **rebalanceamento LPT de `P1: lighting` em `frame_run_render_phases` (`0x43C_38A0`)**.
