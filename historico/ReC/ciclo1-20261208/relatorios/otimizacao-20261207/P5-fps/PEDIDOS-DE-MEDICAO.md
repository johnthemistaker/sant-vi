# Pedidos de Medição — Frente P5 (FPS, GPU, CPU, VRAM não nomeada e PCIe)

**Objetivo:** Executar na **ordem exata abaixo** para (1) travar o gargalo real sem chute (caminho crítico de CPU no Tracy, top passes GPU no `LARP_CARD_TIMES=1`, decomposição do 1,2 GiB não nomeado e tráfego BAR1/PCIe RX), (2) medir alavancas que já existem na v1.2.4, (3) fazer A/B dos patches runtime `0001–0005` preservando **100% do cache quente de shaders**, e (4) só ao final testar o patch do tradutor `0006` em cache isolado.

**Cenário padrão para todos os braços (exceto onde indicado):**
- Save 70%, cidade densa (mesma rota/câmera fixa + câmera em movimento de 60–90 s após estabilizar streaming).
- Perfil Series S, `texture_detail=full`, DXR on, DLSS Qualidade (Preset M), `--stream-budget` igual em ambos os braços do par A/B (`auto` 2374 MB para isolar FPS puro sem spill; e `2800` MB apenas no braço combinado de VRAM).
- Critérios de aceite em **todos** os braços: zero degradação visual (comparar screenshot/diff de frame na mesma câmera), zero aumento de travadas (`p99`/`p99.9`), e ganho reproduzível acima do ruído de execução.

---

## Passo 0 — Testes unitários rápidos (antes de rodar o jogo)

1. No commit `d0f53c3` (patches `0001–0005`, sem alterar `larp-shader`):
   ```powershell
   cargo test -p larp-gpu p5_diag_tests overlap_copy_send_tests split_table_counts_tests scratch_spare_cap_tests
   cargo test -p larp fast_track_tests
   ```
2. No commit `703a343` (inclui patch `0006` em `larp-shader`):
   ```powershell
   cargo test -p larp-shader vec_smem_tests smem_vec_tests
   ```

---

## Passo 1 (Prioridade Máxima) — Diagnóstico de Gargalo Real (VRAM 1,2 GiB + GPU passes + PCIe RX + Tracy CPU)

**Build A (preserva 100% do cache quente de shaders):** compilar release no commit **`d0f53c3`** (`0001–0005`, **sem** o commit `703a343`).

### 1A. Telemetria de VRAM não nomeada + Passes GPU + Copy/Scratch BAR1 (1080p FG off e 1440p FG 3×)

Rodar **Build A** com:
```powershell
$env:LARP_P5_DIAG = "1"
$env:LARP_CARD_TIMES = "1"
```
Em dois cenários (60–90 s na cidade densa, save 70%, `--stream-budget` auto):
1. **1080p DLSS Qualidade, FG off**
2. **1440p DLSS Qualidade, FG 3×**

**O que extrair dos logs:**
- **Decomposição do 1,2 GiB não nomeado:** todas as linhas `p5 diag: video memory milestone` (`when`, `card_use_mb`, `card_named_mb`, `card_unnamed_mb`) antes/depois de:
  1. `swap chain is made`
  2. `view heap of ... is made`
  3. `right after queued pipelines were made`
  4. `DLSS feature is made`
  5. `frame generation feature is made`
  6. `with the memory line` (em regime permanente na cidade)
- **Top passes GPU & bolhas:** saída `INFO` de `LARP_CARD_TIMES=1` (top-15 pipelines por ms/quadro em graphics e compute, tempo ocioso/espera `WAIT_COPY`, `WAIT_COMPUTE`, `WAIT_GRAPHICS`).
- **Decomposição do PCIe RX (~2 GB/s):**
  - `the copy queue per frame: ...` (`MB` de `fed graphics heap`, `buffer objects`, `taken buffers`, `pieces`, e `host submissions put behind it X, of them Y it had not reached`).
  - `p5 diag: host list scratch per frame` (`calls_per_frame`, `mb_per_frame`, `live_mb`, `spare_mb`, `held_uploads_mb`).
- **CPU / waits / tabelas:** linha de `framewaits` (top call sites de `Sleep`), `draws' tables` (`Emptied`, `Skipped`, `Retaken`, `Carried`), `heapfeed` locality.

### 1B. Captura Tracy 0.14.1 (caminho crítico de CPU — 1080p FG off)

Compilar com `--profile tracy -p larp --features tracy` no commit `d0f53c3` (Tracy **0.14.1**, **sem** flags intrusivas de trace fino no 1º passe), conectar `tracy-capture` por **15–20 s** na cidade densa (1080p DLSS Q, FG off, onde GPU está em ~74% e CPU dita os ~45 ms/quadro).

**O que extrair da captura `.tracy`:**
- Anatomia de 1 quadro mediano (~45 ms) e 1 quadro p95 (~55 ms) da thread principal/render do título e dos 8 workers de `subrender`:
  - Quanto tempo fica em `Host::submit` (`preparing`, `texture_send`, `small_and_heap_send`, `card_before`, `Touch::of`).
  - Quanto tempo cada worker `subrender` (0–4 vs **5–7**) gasta gravando listas (e se workers 5–7 formam a cauda longa — valida ou refuta o impacto de `0002` `LARP_FAST_SUBRENDER_TRACK`).
  - Quanto tempo fica em `State::stand` / `draw.rs` / `barriers` / `rt` / `larp-hle` vs código do próprio título.

---

## Passo 2 — A/Bs sem patch novo (chaves já existentes na v1.2.4, mesmo Build A `d0f53c3`)

Cada braço contra o controle (mesmo Build A `d0f53c3`, todas as chaves P5 OFF, `LARP_P5_DIAG=1` + `LARP_CARD_TIMES=1` ou só `LARP_P5_DIAG=1` no braço de FPS limpo):

| Braço | Variáveis | Cenário | Pergunta respondida |
|---|---|---|---|
| **2.1** | `LARP_KEEP_DRAWN_PIPELINES=0 LARP_P5_DIAG=1` | 1440p Q FG 3× (só diagnóstico de VRAM após 60 s andando) | Quantos MiB do bloco "não nomeado" vêm dos 3.682 PSOs gráficos pré-aquecidos? (Se >= 150–250 MiB → abre P5 Fase 2: LRU de PSOs.) |
| **2.2** | `LARP_SUBRENDER_WORKERS=5 LARP_CARD_TIMES=1` | 1440p Q FG 3× e 1080p Q FG off | Reabilitar o `async_compute` nativo do título (5 workers) ganha ou perde ms reais de GPU/CPU? |
| **2.3** | `LARP_TEXTURE_AT_CACHE=1 LARP_COPY_MEMO=1 LARP_DESCRIPTOR_STRIPES=1` | 1080p Q FG off (CPU-bound) | Quanto as otimizações já embarcadas OFF na v1.2.4 cortam de ms/quadro e `preparing`? |

---

## Passo 3 — A/B isolado dos Patches Runtime P5 (`0002–0005`, mesmo Build A `d0f53c3`, cache quente)

Rodar cada patch **sozinho** contra o controle (Build A `d0f53c3` com todas as chaves P5 OFF), sem `LARP_CARD_TIMES=1` na medição de FPS (para evitar qualquer ruído de timestamp queries), mantendo `LARP_P5_DIAG=0` nos braços de FPS e `LARP_P5_DIAG=1` apenas quando precisar ler o contador:

| Braço | Flag ligada | Cenário principal | Métrica de sucesso & checagem de regressão |
|---|---|---|---|
| **3.1** | `LARP_FAST_SUBRENDER_TRACK=1` | 1080p Q FG off (CPU-bound) | Queda de ms/quadro médio e `p99`; se tiver Tracy no braço, confirmar desaparecimento da cauda nos workers 5–7. Paridade visual idêntica. |
| **3.2** | `LARP_OVERLAP_COPY_SEND=1` | 1080p Q FG off + 1440p Q FG 3× | Queda em `preparing` ms e em `host submissions put behind it X, of them Y it had not reached` (com `LARP_CARD_TIMES=1` num passe curto). Verificar zero artefato de textura/geometria. |
| **3.3** | `LARP_SPLIT_TABLE_COUNTS=1` | 1080p Q FG off | Queda de ms/quadro (CPU) e aumento de `Skipped` / redução de trabalho em `Emptied` em `draws' tables`. Verificar zero recurso desatualizado/cintilação. |
| **3.4** | `LARP_SCRATCH_SPARE_MB=32` | 1440p Q FG 3× (`auto` e `sb2800` combinado com P4) | Queda em `Pool::Bind` (`hostmem`) e ganho em DXGI LOCAL livre (esperado: até ~96 MiB). Checar que `p99` não piorou e que `SCRATCH_ON_CARD` não dispara recriações por quadro em regime permanente (`LARP_P5_DIAG=1`). |

---

## Passo 4 — A/B do Patch do Tradutor (`0006` `LARP_VEC_SMEM=1`, cache de shaders ISOLADO)

**Build B:** compilar release no commit **`703a343`** (HEAD de `local/otim-p5`).
**IMPORTANTE:** Usar uma pasta de cache de shaders **separada/isolada** da pasta quente do João (ex.: backup ou diretório de cache dedicado), pois tocar `crates/larp-shader` altera o hash de `larp_shader::sources()`. Dentro do Build B, `LARP_VEC_SMEM` está em `larp_shader::SWITCHES`, então `=0` e `=1` não colidem entre si.

1. **Aquecimento (fora da janela de medição):** rodar 1 passe com `LARP_VEC_SMEM=0` e 1 passe com `LARP_VEC_SMEM=1` até `shader_cache_misses == 0` / pipeline warmup completo.
2. **Medição A/B (1440p DLSS Qualidade, FG 3× — cenário GPU-bound 97–100%):**
   - Controle: `LARP_VEC_SMEM=0`
   - Tratamento: `LARP_VEC_SMEM=1`
   - Rodar primeiro sem `LARP_CARD_TIMES` (FPS real + ms/quadro + `p99`), depois 1 passe curto com `LARP_CARD_TIMES=1` para ver quais pipelines (ex.: `BatchCullMeshlets`, sombras, materiais, RT) encolheram em ms de GPU.
3. **Verificação obrigatória de paridade visual:** capturar 2–3 cenas da cidade densa (prédios, reflexos RT, sombras, vegetação, água, UI) em `=0` vs `=1` na mesma posição/hora do jogo e inspecionar diff visual para garantir zero geometria faltando ou corrupção em borda de buffer.
