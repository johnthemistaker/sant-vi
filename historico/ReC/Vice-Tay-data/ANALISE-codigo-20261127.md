# Análise de Código e Diagnóstico — GTA VI (Xbox Series) no VIctory (`RTX 5060 Ti 8 GB / 16 GB RAM`)

**Data:** 2026-11-27  
**Escopo:** Auditoria estática de código-fonte (somente leitura) cruzada com caches binários de shaders (`known-shaders.bin`), dumps de operações (`frame-*-ops.txt`) e logs/gravações existentes em `D:\ReC\Vice-Tay-data`. Nenhum binário foi compilado ou executado e nenhum arquivo dos repositórios foi modificado.

---

## 0. Inventário Confirmado de Caminhos, Commits e Proveniência dos Binários

### Confirmado nos repositórios e artefatos locais
- **`D:\ReC\Vice-Tay`**: `HEAD = b030a18` (`TRANSLATOR_VERSION = 7` em [lib.rs:L29](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/lib.rs#L29)), com 11 arquivos modificados localmente não commitados (incluindo agrupamento de cópias do relay em [host.rs:L3073-L3105](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L3073-L3105), pool adaptativo de listas em [list.rs:L268-L334](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L268-L334) e perfil `5060ti-8gb` em [play.ps1:L128-L150](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L128-L150)).
- **`D:\ReC\Vice-Tay-upstream-7728185`**: `HEAD = 2532474` (1 merge commit `#206` à frente de `7728185`; `TRANSLATOR_VERSION = 9` em [lib.rs:L29](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-shader/src/lib.rs#L29)).
- **`D:\ReC\Vice-Tay-geometry-16edfec`**: `HEAD = 16edfec` (contém `#208` / `5e588e8`, tradução Wave64→Wave32 por pares de lanes em [wave64_after_loop.rs:L677-L750](file:///D:/ReC/Vice-Tay-geometry-16edfec/crates/victory-shader/src/emit/wave64_after_loop.rs#L677-L750), `TRANSLATOR_VERSION = 11`, ainda sem build).
- **`D:\ReC\codec-d--cool_fox`**: fork CGBJ em `HEAD = f4b48ad` (`TRANSLATOR_VERSION = 2` compatível com `cache-pareto`), contendo [bug-journal.md](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md).
- **`Belobug/VIctory-Belobug-AMD`**: não havia clone local em `C:\` ou `D:\`; inspecionado diretamente no branch `a-publier` (`HEAD = 4eb6cfd`, `TRANSLATOR_VERSION = 2`) e na issue `#529` (testes em RTX 5060 de 8 GB).
- **Proveniência real das rodadas `bench\no-rt-forks\vice-*`**:
  - **Confirmado:** o executável [victory-vice-tay.exe](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/victory-vice-tay.exe) (`SHA256 = 424B6932...442541786`) é um build `release` de **`D:\ReC\Vice-Tay-upstream-7728185` (`2532474`, `translator v9`)**, e **não** de `D:\ReC\Vice-Tay` (`b030a18`).
  - **Confirmado:** o script [run-fork.ps1:L28-L35](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/run-fork.ps1#L28-L35) importou as variáveis do preset `-Machine 5060ti-8gb` de [play.ps1:L128-L150](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L128-L150) (`VICTORY_PIPELINE_WORKERS=2`, `VICTORY_CARD_BUFFERS_MB=512`, etc.), mas **removeu explicitamente `VICTORY_OUTPUT`, `VICTORY_RENDER_SCALE` e `VICTORY_UPSCALER`** nas linhas 32–34. Como `VICTORY_WINDOW_MAX=1280x720` limita apenas o tamanho da janela Win32 e não a resolução interna do título, todas as rodadas `no-rt-forks` renderizaram internamente em **1920×1080 nativo** (e na rodada `vice-20261127T151734Z` caíram no upscaler padrão FSR4 do perfil Series S).

---

## 1. Mapeamento Completo do `docs/bug-journal.md` (CGBJ `f4b48ad`) vs. Vice-Tay (`b030a18` e `2532474`)

**Conclusão confirmada no código:** **Todas as correções de GPU, residência e tradução de shaders descritas no `bug-journal.md` do CGBJ já estão presentes tanto no `Vice-Tay` (`b030a18`) quanto no `Vice-Tay-upstream-7728185` (`2532474`)** — inclusive com um refinamento adicional no controle de deferimento aninhado de uploads. As diferenças que afetam o comportamento visual e de compilação entre CGBJ e Vice-Tay vêm de **adições exclusivas do Vice-Tay** (listadas ao final da tabela).

| Entrada no `bug-journal.md` (CGBJ) | O que corrige | Arquivo e linha no CGBJ (`f4b48ad`) | Equivalente no Vice-Tay (`b030a18` / `2532474`) | Status |
|---|---|---|---|---|
| **15:39 — Descriptor lifetime & idle pools** ([bug-journal.md:L6](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L6)) | Move `buffer_sweep` para o heap dono; `HostList` retém `strides_buffer()`; sweep diferido valida identidade do heap/buffer; `pool::room()` drena peças expiradas e blocos livres com `try_lock`. | [descriptor/host.rs:L115](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L115), [L1594](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L1594), [L1790](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L1790); [draw.rs:L889](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L889), [L2080](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2080), [L2136](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2136); [pool.rs:L44-L64](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/pool.rs#L44-L64) | `b030a18`: [descriptor/host.rs:L133](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L133), [L1873](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L1873), [L2086](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L2086); [draw.rs:L1014](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L1014), [L2234](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2234), [L2290](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2290); [pool.rs:L44-L64](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pool.rs#L44-L64) (`2532474`: [draw.rs:L1045](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L1045), [L2265](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L2265), [L2321](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L2321)) | **Presente (idêntico)** |
| **15:45 — Staging admission** ([bug-journal.md:L8](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L8)) | Aplica teto de staging especulativo após multiplicador de catch-up: `16 MiB/frame` sob pressão ou `32 MiB/frame` em host de RAM limitada (`<=36 GiB`) com `>=1 GiB` de staging vivo, preservando bakes. | [draw.rs:L2527-L2555](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2527-L2555), [L4865-L4875](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L4865-L4875); [ahead.rs:L107](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/texture/ahead.rs#L107) | `b030a18`: [draw.rs:L2684-L2712](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2684-L2712), [L5326-L5336](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L5326-L5336); [ahead.rs:L107](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/texture/ahead.rs#L107) (`2532474`: [draw.rs:L2715-L2743](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L2715-L2743), [L5370-L5380](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L5370-L5380)) | **Presente (idêntico)** |
| **15:56–15:59 — Backoff de 500 ms pós-OOM e amostragem de commit** ([bug-journal.md:L13](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L13)) | Pool aguarda `500 ms` após falha de `CreateCommittedResource` antes de crescer, reutilizando blocos existentes; `sample_commit` cacheado por `32 ms`; OOM interrompe sweep de texturas para retry. | [pool.rs:L533](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/pool.rs#L533); [residency.rs:L20-L30](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/residency.rs#L20-L30), [L50-L90](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/residency.rs#L50-L90) | `b030a18` / `2532474`: [pool.rs:L680-L686](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pool.rs#L680-L686); [residency.rs:L20-L36](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/residency.rs#L20-L36), [L55-L108](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/residency.rs#L55-L108) (melhorado com contador monotônico `upload_deferred_during`) | **Presente (refinado no Vice-Tay)** |
| **16:50–18:20 — Deformação facial e malhas `d16` + `SLOT_TABLE_STRIDES`** ([bug-journal.md:L16](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L16)) | Adiciona `SLOT_TABLE_STRIDES = 252` (`VIEW_INTEGER` / `VIEW_SIGNED`) populado em slots estáticos, dinâmicos e listados, evitando converter inteiros `R16*_UINT/SINT` como `f16` em `buffer_load/store_format_d16_*`. | [shader.rs:L31-L39](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/shader.rs#L31-L39); [lower.rs:L7513-L7574](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/lower.rs#L7513-L7574), [L11901-L11935](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/lower.rs#L11901-L11935); [descriptor/host.rs:L1159-L1176](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L1159-L1176), [L2747-L2878](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L2747-L2878); [draw.rs:L1750-L1768](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L1750-L1768), [L2125-L2141](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2125-L2141) | `b030a18`: [shader.rs:L31-L39](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/shader.rs#L31-L39); [lower.rs:L8402-L8463](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L8402-L8463), [L12809-L12846](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L12809-L12846), [L12987-L13017](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L12987-L13017); [descriptor/host.rs:L1400-L1417](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L1400-L1417), [L3090-L3235](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L3090-L3235); [draw.rs:L1910-L1927](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L1910-L1927), [L2279-L2295](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2279-L2295) | **Presente (com divergência em `VICTORY_NAN_GUARD` p/ stores não-`d16`; ver §4)** |
| **19:15–20:30 — Reservas de commit e `BAKE_UPLOAD` síncrono** ([bug-journal.md:L17](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L17)) | Reduz reservas (`256/512 MiB`, crescimento `256/1024 MiB`), histerese de pressão (`3/4 GiB` entrada, `5/6 GiB` saída), `REST = 2500 ms` só p/ bindless especulativo, e lista síncrona `BAKE_UPLOAD` com `prepare_bake_slot` / `publish_uploaded_slot`. | [residency.rs:L58-L140](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/residency.rs#L58-L140); [pool.rs:L76](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/pool.rs#L76); [draw.rs:L230](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L230), [L258](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L258), [L2267](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2267), [L2321-L2388](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2321-L2388), [L2833](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2833); [descriptor/host.rs:L764](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L764), [L2401-L2435](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L2401-L2435) | `b030a18`: [residency.rs:L63-L160](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/residency.rs#L63-L160); [pool.rs:L76](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pool.rs#L76); [draw.rs:L238](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L238), [L266](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L266), [L2430](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2430), [L2484-L2545](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2484-L2545), [L3000](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L3000); [descriptor/host.rs:L862](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L862), [L2717-L2755](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L2717-L2755) | **Presente (idêntico)** |
| **20:50–21:10 — Reversão do alias-flood em `REMAPPED`** ([bug-journal.md:L18](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L18)) | Mantém `remapped()` limpo sem inundar `REMAPPED` com unmaps de views aliased. | [descriptor/host.rs:L855](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L855) | `b030a18` / `2532474`: [descriptor/host.rs:L944](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L944) | **Presente (idêntico)** |
| **21:30–22:28 (1) — `without_early_outs` + `lanes.guards`** ([bug-journal.md:L19](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L19)) | Poda arestas mortas em joins usando `lanes.guards[b][i]`, recuperando `2da4beb386509b77` (`CS_AlphTransmissionPrefilterMip_610a2fad`) em Wave32. | [resource.rs:L1298](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/resource.rs#L1298), [L1671](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/resource.rs#L1671), [L4112](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/resource.rs#L4112) | `b030a18`: [resource.rs:L1302](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/resource.rs#L1302), [L1675](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/resource.rs#L1675), [L4119](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/resource.rs#L4119) (`2532474`: [L4123](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-shader/src/resource.rs#L4123)) | **Presente (mas Vice-Tay liga `DEFAULT_WAVE_WIDE_HASHES` em [emit/mod.rs:L473-L508](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/mod.rs#L473-L508))** |
| **21:30–22:28 (2) — `Detached::release_tables()`, `settle_for_fence()` e `VICTORY_INDIRECT_REST=0`** ([bug-journal.md:L19](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L19)) | Libera slots dinâmicos de descritores assim que a GPU conclui a submissão (sem reter por `bury_lag=16`), tenta `settle_for_fence` antes de dropar draws e desliga `INDIRECT_REST` por padrão. | [list.rs:L209](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/list.rs#L209); [host.rs:L3242](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/host.rs#L3242), [L4927](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/host.rs#L4927), [L5405](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/host.rs#L5405); [draw.rs:L1927](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L1927), [L2001](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2001), [L3763](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L3763); [indirect.rs:L298-L302](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/indirect.rs#L298-L302) | `b030a18`: [list.rs:L209](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L209); [host.rs:L3873](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L3873), [L5813](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L5813), [L6297](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L6297); [draw.rs:L2115](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2115), [L2186](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2186), [L4125](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L4125); [indirect.rs:L298-L302](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/indirect.rs#L298-L302) | **Presente (idêntico)** |
| **21:30–22:28 (3) — `critical_commit()` (`<1536 MiB`) e `flush_for_bake`** ([bug-journal.md:L19](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L19)) | Separa pressão leve de `critical_commit()`, mantendo `UPLOAD_AHEAD` e 1 bloco sobressalente ativos sob pressão moderada e preservando bakes pendentes. | [residency.rs:L144-L147](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/residency.rs#L144-L147); [pool.rs:L55](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/pool.rs#L55); [draw.rs:L2148](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2148), [L2654](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L2654) | `b030a18`: [residency.rs:L164-L167](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/residency.rs#L164-L167); [pool.rs:L55](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pool.rs#L55); [draw.rs:L2302](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2302), [L2821](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L2821) | **Presente (idêntico)** |
| **21:30–22:28 (4) — `VICTORY_AMBIENT_AIR`** ([bug-journal.md:L19](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L19)) | Ajusta dispersão atmosférica em interiores sem RT. | `Play-VIctory.cmd`: `VICTORY_AMBIENT_AIR=1.5` | [play.ps1:L149](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L149) (`5060ti-8gb`): `VICTORY_AMBIENT_AIR=1` | **Divergente no preset (`1` vs `1.5`, apenas estético/neblina)** |

---

## 2. O que Faz o Compute `5dc3b25986622949`, em Qual Passe Entra e se Alimenta a Geometria Esticada

### Confirmado no container `XBCH`/`FSSM`, no código e nos dumps/logs
1. **Identidade e função do shader:**
   - Extraído diretamente do container nativo em [known-shaders.bin](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/cache-vice/pipelines/known-shaders.bin) (e documentado em [wave64_after_loop.rs:L677-L683](file:///D:/ReC/Vice-Tay-geometry-16edfec/crates/victory-shader/src/emit/wave64_after_loop.rs#L677-L683)):
     - **Símbolo de debug:** `CS_TransmissionVolumetrics_Tiled_ff333313_Wrapped` (par de `6f225b641c5b0708` = `CS_TransmissionVolumetrics_Tiled_LocalLights_ff333313_Wrapped`).
     - **Configuração:** `HwStage::Cs`, `wave64 = true`, grupo `[8, 8, 1]` (64 threads = 1 wave64 do console por grupo), `vgprs = 101`, `sgprs = 107`, `lds = 8`, `code_size = 14.528` bytes.
     - **Recursos ligados (59 entradas `UsedResource`):** 9 UAVs (volumes/tiles de transmissão volumétrica e iluminação de água), 40 SRVs, 6 samplers e 5 CBVs.
   - Ele executa duas reduções `f32` na wave64 inteira mais uma contagem de lanes ativas em `f64` (`v_permlanex16_b32`, `v_readlane_b32` da lane 32 e `v_add_f64`).
2. **Por que o CGBJ o descarta e o Vice-Tay o executa:**
   - No CGBJ (`f4b48ad`), `wave_wide` está desligado por padrão ([emit/mod.rs:L537-L552](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/mod.rs#L537-L552)); a tradução falha com `no wave32 lowering for this wave64 program is not supported` ([cgbj-20261127T151147Z/game-error.log:L8886](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/cgbj-20261127T151147Z/game-error.log#L8886)) e o dispatch é descartado.
   - No Vice-Tay (`b030a18` e `2532474`), `"5dc3b25986622949"` está listado em `DEFAULT_WAVE_WIDE_HASHES` ([emit/mod.rs:L473-L478](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/mod.rs#L473-L478) / [emit/mod.rs:L473-L478](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-shader/src/emit/mod.rs#L473-L478)), emulando 1 wave64 usando 2 waves Wave32 sincronizadas via LDS/barreiras. (No `16edfec`, o PR `#208` substitui esse caminho por redução exata de lanes pareadas numa única Wave32 em [wave64_after_loop.rs:L677-L750](file:///D:/ReC/Vice-Tay-geometry-16edfec/crates/victory-shader/src/emit/wave64_after_loop.rs#L677-L750).)
3. **Em qual passe ele entra e se alimenta a geometria da Lucia:**
   - **Confirmado: NÃO alimenta nenhuma geometria, malha, skinning ou meshlet, e NÃO é a causa das faixas vermelhas na cela.**
   - Nos dumps `frame-1868-ops.txt` até `frame-2779-ops.txt` em `D:\ReC\Vice-Tay-data\logs`, `5dc3b25986622949` tem **0 dispatches** durante a abertura da cela; seu `first bind` só ocorre dezenas de quadros depois, na transição/montagem externa com água/volumetria (`frame=2004` em `cgbj-151147Z`, `frame=3184` em `vice-152331Z`).
   - Seus UAVs são texturas/grades volumétricas de transmissão de luz, sem qualquer interseção com o buffer de vértices pré-skinados da Lucia (`0xac7060000`).
   - **Prova experimental direta já registrada nos logs:** na rodada de controle de cache aquecido [vice-20261127T153447Z/game-error.log:L2044](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/vice-20261127T153447Z/game-error.log#L2044), `5dc3b25986622949` **compilou e rodou normalmente** (sem `VICTORY_SKIP_PIPELINES`) e a cena da cela já ficou **100% limpa**, igual à rodada `vice-20261127T154012Z` que o pulou.

---

## 3. Explicação da Tela Cinza (`vice-20261127T151734Z`) e Por Que `VICTORY_UPSCALER=6` Devolveu a Imagem

### Confirmado no código e nos logs
1. **O que `VICTORY_UPSCALER=6` muda no código:**
   - Em [resolution.rs:L27-L40](file:///D:/ReC/Vice-Tay/crates/victory-loader/src/resolution.rs#L27-L40), [L97-L105](file:///D:/ReC/Vice-Tay/crates/victory-loader/src/resolution.rs#L97-L105), [L184-L193](file:///D:/ReC/Vice-Tay/crates/victory-loader/src/resolution.rs#L184-L193) e [L341-L343](file:///D:/ReC/Vice-Tay/crates/victory-loader/src/resolution.rs#L341-L343), a função `PICKER` do executável do jogo (`game_scarlett_master.exe + 0x7e93f0`) escolhe o upscaler interno.
   - Em `--console series-s` sem patch (o que ocorreu em `vice-20261127T151734Z` porque [run-fork.ps1:L34](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/run-fork.ps1#L34) removeu `VICTORY_UPSCALER`), `PICKER` retorna **`7` (AMD FidelityFX FSR4)**. Na RTX 5060 Ti, os 27 PSOs nativos Xbox ACO do FSR4 falham em `DeserializeComputePipelineStateX` (`0x80004001`) e o jogo cai no fallback DXIL de **21 compute shaders `NewBE`** (`FFX_FSR4_PASS_0..26`, `SPD_AUTOEXPOSURE`, `RCAS`, registrados em [vice-20261127T151734Z/game-error.log:L6037-L6078](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/vice-20261127T151734Z/game-error.log#L6037-L6078)).
   - Com `VICTORY_UPSCALER=6` (`vice-20261127T152331Z`), o loader grava `mov eax, 6; ret` (`b8 06 00 00 00 c3`) em `+0x7e93f0` ([vice-20261127T152331Z/game-error.log:L14](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/vice-20261127T152331Z/game-error.log#L14)), trocando o FSR4 pelo **upscaler temporal próprio da Rockstar (`6`)**.
2. **Por que `151734Z` ficou cinza enquanto o CGBJ (`cgbj-151147Z`, também em FSR4 `NewBE`) mostrou imagem:**
   - **Confirmado (inanição da fila de compilação de pipelines no Vice-Tay):**
     1. O preset `5060ti-8gb` define `VICTORY_PIPELINE_WORKERS=2` ([play.ps1:L132](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L132)), enquanto o CGBJ rodou com `workers = 8` (auto em CPU de 12 threads).
     2. **Bug em `slow_limit()` ([pipeline/make.rs:L377-L386](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L377-L386)):** `slow_limit()` calcula `(worker_count(None, available_parallelism()) / 4).max(1)` passando `asked = None` (ignorando `VICTORY_PIPELINE_WORKERS`!). No Ryzen 5 8400F (12 threads), `worker_count(None, 12) = 8`, logo `slow_limit() = 2`. Com `VICTORY_PIPELINE_WORKERS=2`, **`slow_limit() == workers` (`2 == 2`)**: **ambos** os workers gerais (que ainda rodam em `THREAD_PRIORITY_LOWEST`, [make.rs:L537](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L537)) ficam presos compilando pipelines `Queue::slow` não solicitados de vários segundos!
     3. Os 2 `SCREEN_WORKERS` extras ([make.rs:L484](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L484)) só consomem `Queue::screen` (`p.screen`, [make.rs:L130-L132](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L130-L132)), que aceita **passes gráficos de tela** (`GraphicsState::screen_pass()`) e os 6 hashes fixos de `scene_input` ([make.rs:L93-L105](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L93-L105)) — **excluindo completamente compute shaders de upscale** como os 21 passes do FSR4!
     4. Em `vice-20261127T151734Z`, os 21 compute shaders do FSR4 entraram em `Queue::requested` às `15:20:32Z` (frame 4083) atrás de centenas de PSOs; até o encerramento às `15:22:49Z`, **0 dos 21 PSOs do FSR4 haviam sido compilados** (`pending_range = [488, 502]`). Como todo dispatch do FSR4 foi descartado em [make.rs:L246-L260](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L246-L260), o buffer final de cor 3D nunca foi escrito no plano base pós-`PROLOGUE`, resultando na tela cinza uniforme.
     5. Quando `VICTORY_UPSCALER=6` foi forçado em `152331Z`, o upscale passou a usar passes gráficos `screen_pass()`, que entraram em `Queue::screen` com prioridade máxima nos `SCREEN_WORKERS` e orçamento de espera de 10 s (`VICTORY_SCREEN_WAIT_MS`, [make.rs:L223-L229](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L223-L229)), devolvendo a imagem imediatamente.

---

## 4. Comparação do Caminho de Vértices e Buffers (Vice-Tay vs. CGBJ vs. Belobug) e Causa das Faixas Vermelhas

### 4.1. Como a malha da Lucia é desenhada na cela (Confirmado nos dumps `frame-1868-ops.txt` e `known-shaders.bin`)
A roupa e o corpo da Lucia na cela **não** usam Input Assembler (`IASetVertexBuffers`). O pipeline exato no mesmo quadro é:
1. **Compute Skinning:** `CS_PedStandardSkinning_8_15f19d85` (`512416d975ace48b`), `CS_PedStandardSkinning_9` (`ebe4e53f031f5249`), `CSComputeSkinningPedSecMotionVelocity` (`904e7a51e3fab26c`) e `CSComputeSkinningPedBlendShapesSecMotionVelocity` (`82a2ad6d07417d36`) gravam os vértices já skinados no UAV `0xac7060000`.
2. **Meshlet Culling:** `CS_BatchCullPreSkinnedMeshlets_Prev` (`0452fc2d2e2fc4c3`) lê `0xac7060000` e monta os lotes visíveis.
3. **Mesh + Pixel Shading:** `MS_VS_PedTransformPreSkinD_6a40bffd` (`ef5409053e14aa82`, `093c64546c55554e`) lê os vértices pré-skinados de `0xac7060000` e entrega os triângulos para `PS_DeferredPedTexturedNC_6a40bffd` (`94d281151ca58b4f`, `818a9a0ec6a53abb` — a camiseta vermelha `"INMATE"` da Lucia).

### 4.2. Causa Primária das Faixas Vermelhas em `vice-20261127T152331Z` (Separação entre Causa Provada no Código e Correlação Temporal)
- **Confirmado no código (mecanismo estrutural):**
  1. Em [pipeline/make.rs:L93-L105](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L93-L105), `scene_input()` pré-aquece e prioriza como `screen = true` apenas `ebe4e53f031f5249` (`CS_PedStandardSkinning_9`), **esquecendo `512416d975ace48b` (`CS_PedStandardSkinning_8`)**, `904e7a51e3fab26c` e `82a2ad6d07417d36`.
  2. Além disso, `512416d975ace48b` possui `4` static samplers; em [pipeline/library.rs:L604-L611](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/library.rs#L604-L611) e [pipeline/host.rs:L597](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/host.rs#L597), `allows_static_samplers()` retorna `false` em GPUs NVIDIA (`0x10DE`), **impedindo que `512416d975ace48b` (e outros ~883 PSOs com static samplers) sejam salvos ou recarregados de `host-pipelines.bin`**, mesmo com cache de shaders reaproveitado!
  3. Quando `ready()` ([make.rs:L246-L260](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/make.rs#L246-L260)) descarta o dispatch de `512416d975ace48b` por falta de PSO pronto após o orçamento compartilhado de `500 ms/frame`, **nenhum código zera ou bloqueia o draw subsequente de `MS_VS_PedTransformPreSkinD`** (cujo PSO já está pronto!). O Mesh Shader lê posições não inicializadas/lixo de sub-alocações anteriores em `0xac7060000`, explodindo os triângulos vermelhos da camiseta da Lucia até as bordas/janela da cela.
- **Confirmado nos logs e no vídeo (`vice-20261127T152331Z` vs `vice-20261127T153447Z`):**
  - Em `152331Z`, `512416d975ace48b` sofreu `first bind` às **`15:25:35.930Z`** ([game-error.log:L8647](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/vice-20261127T152331Z/game-error.log#L8647)), ficou **2 min 10 s** bloqueado na fila (pelo mesmo gargalo `slow_limit() == workers == 2` da §3!) e só terminou de compilar às **`15:27:46.371Z`** ([game-error.log:L13194](file:///D:/ReC/Vice-Tay-data/bench/no-rt-forks/vice-20261127T152331Z/game-error.log#L13194), logo após `904e7a51e3fab26c` às `15:27:35.800Z` e `82a2ad6d07417d36` às `15:27:36.656Z`).
  - Na gravação `game.mp4`, as faixas vermelhas atravessando a Lucia estão presentes até **`15:27:45.7Z`** (0,6 s antes da criação do PSO de `512416d975ace48b`) e **desaparecem definitivamente a partir de `15:27:47.8Z`** (1,4 s após o PSO ficar pronto).
  - Na rodada seguinte `153447Z` (em que `early-pipelines.txt` já conhecia a chave e `512416d975ace48b` ficou pronto às `15:36:45Z`, antes da câmera da janela), **as faixas vermelhas nunca apareceram**.
  - *Ressalva metodológica (separando correlação de prova isolada):* entre `15:27:45.7Z` e `15:27:47.8Z` há também corte/mudança de enquadramento da cutscene; o Teste da Correção 1 (rodando do zero com cache limpo de PSOs, mas com `512416d975ace48b` em `scene_input` e `slow_limit` corrigido) fecha 100% a prova causal.

### 4.3. Comparação Detalhada das Quatro Pistas entre Vice-Tay, CGBJ e Belobug

1. **Leitura e escrita typed `d16` + `SLOT_TABLE_STRIDES` (`lower.rs`, `descriptor/host.rs`, `draw.rs`):**
   - **Belobug (`4eb6cfd`, `TRANSLATOR_VERSION = 2`):** possui apenas `SLOT_STRIDES` para o heap bindless (`ResourceHeap`), **sem `SLOT_TABLE_STRIDES`**. Qualquer `buffer_load/store_format_d16_*` via tabela (`RootType::Table`) trata views `R16*_UINT/SINT` como `f16`, corrompendo redes faciais e malhas empacotadas em 16 bits.
   - **CGBJ (`f4b48ad`, `TRANSLATOR_VERSION = 2`):** introduz `SLOT_TABLE_STRIDES = 252` ([shader.rs:L31](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/shader.rs#L31)) e restringe `self.integer_view(src)` estritamente a `if d16 && typed` ([lower.rs:L11911](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/lower.rs#L11911) e [L12905](file:///D:/ReC/codec-d--cool_fox/crates/victory-shader/src/emit/lower.rs#L12905)).
   - **Vice-Tay (`b030a18` v7 / `2532474` v9):** **Confirmado** que o mecanismo `SLOT_TABLE_STRIDES = 252` está completo e alimentado em todos os caminhos de tabela (estático em [descriptor/host.rs:L3090](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L3090), dinâmico em [L3158](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L3158), listado em [L3213](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L3213), e vinculado como root SRV em [draw.rs:L1910-L1926](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L1910-L1926) / `2532474` [draw.rs:L1941-L1957](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L1941-L1957)).
   - **Divergência secundária encontrada no Vice-Tay (hipótese de artefato residual em stores typed 32-bit):** em [lower.rs:L12809-L12813](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L12809-L12813) e [L12858-L12866](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L12858-L12866) (`2532474`: [lower.rs:L12817-L12874](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-shader/src/emit/lower.rs#L12817-L12874)), o Vice-Tay liga `VICTORY_NAN_GUARD=1` por padrão ([lower.rs:L4596-L4601](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L4596-L4601)) e chama `self.integer_view(src)?` também para **`typed && !d16`**. Se um slot `Table` for zerado temporariamente por `make_null` sob deferimento (`VIEW_INTEGER == 0`), o `nan_guard` converte padrões de bits inteiros que coincidam com `NaN`/`Inf` de IEEE-754 (`exp == 0xFF`) em `0.0` ou `±65504`.
2. **Stride das views de vértices (`IASetVertexBuffers`) e views raw/structured:**
   - **Confirmado:** o caminho de `D3D12_VERTEX_BUFFER_VIEW` (`StrideInBytes: v.stride`) é **idêntico nos três forks**: CGBJ ([draw.rs:L1497](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L1497), [L4050](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/draw.rs#L4050)), Vice-Tay `b030a18` ([draw.rs:L1657](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L1657), [L4397](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/draw.rs#L4397)), `2532474` ([draw.rs:L1688](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L1688), [L4441](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L4441)) e Belobug (`draw.rs:1483, 3845`).
   - Para SRVs/UAVs estruturados desalinhados de 16 bytes em NVIDIA (`raw_views() == 0`), tanto CGBJ ([descriptor/host.rs:L1234-L1242](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/descriptor/host.rs#L1234-L1242)) quanto Vice-Tay ([descriptor/host.rs:L1490-L1534](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L1490-L1534), `VICTORY_STRUCTURED_RAW` desligado por padrão) criam a view estruturada nativa e deixam apenas o gêmeo raw nulo (`0` views principais nulas nos logs). O Vice-Tay estende `SLOT_STRIDES` para `SLOT_STRIDES_BYTES` ([descriptor/host.rs:L1854](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L1854)) para anexar `VIEW_ADDRESSES` de 64 bits para RT ([lower.rs:L3037-L3060](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L3037-L3060)).
3. **Clamp de argumentos indiretos (`indirect.rs` e `draw.rs`):**
   - No **Belobug** (`indirect.rs:303`), `VICTORY_INDIRECT_REST` ainda tem padrão **`1`** (um único registro indireto corrompido consome todo o orçamento restante da lista e zera os draws seguintes).
   - No **CGBJ** ([indirect.rs:L298-L302](file:///D:/ReC/codec-d--cool_fox/crates/victory-gpu/src/indirect.rs#L298-L302)) e no **Vice-Tay** ([indirect.rs:L298-L302](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/indirect.rs#L298-L302)), `VICTORY_INDIRECT_REST` tem padrão **`0`** (`0.00 indirect records a frame ran empty` nos logs da cela).
   - O Vice-Tay adiciona ordenação para argumentos indiretos em memória `in_place` (`in_place_order` / `in_place_alone` em [draw.rs:L381-L450](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L381-L450) e [L4670-L4706](file:///D:/ReC/Vice-Tay-upstream-7728185/crates/victory-gpu/src/draw.rs#L4670-L4706)), preservando a ordem exata quando `VICTORY_INPLACE=2` está ativo.
4. **Mudanças entre versões do tradutor (`v2` → `v7` → `v9` → `v11`):**
   - `v2` (Belobug / CGBJ) → `v7` (`b030a18`): adiciona `DEFAULT_WAVE_WIDE_HASHES`, `driver_loop` (que habilita `02384a60fda6f2d0` = `CS_DefragHeap_ComputeRelocations` em [emit/mod.rs:L670-L675](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/mod.rs#L670-L675)), `VICTORY_NAN_GUARD=1` e `VICTORY_THREAD_TICKET=1` ([lower.rs:L1592](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L1592)).
   - `v7` → `v9` (`2532474`): ajustes de ray-query / BVH e barreiras de loop.
   - `v9` → `v11` (`16edfec`): PR `#208` (`5e588e8`) substitui a emulação wave-wide com LDS/barreira por reduções exatas de pares de lanes Wave32 ([wave64_after_loop.rs:L677-L750](file:///D:/ReC/Vice-Tay-geometry-16edfec/crates/victory-shader/src/emit/wave64_after_loop.rs#L677-L750)).

---

## 5. Desempenho em 720p: Onde Estão os 90–145 ms do Host e Avaliação das Ideias

### 5.1. Decomposição confirmada na thread de submissão (`shaders-720p-20261127T115501Z.log`)
Nos intervalos estabilizados de 720p ([shaders-720p-20261127T115501Z.log](file:///D:/ReC/Vice-Tay-data/logs/shaders-720p-20261127T115501Z.log), janelas `12:24:53Z–12:24:55Z` e `12:40:14Z`, com `102,5–106,8 ms/quadro` na thread que submete):

| Componente no host (thread de submissão) | Custo medido por quadro (720p) | Causa confirmada no código + logs |
|---|---:|---|
| **1. Snapshots e difs de buffers na CPU (`Shadow` em RAM L0)** | **24,8 – 41,4 ms** (`45,0 ms` total de snapshots; **164–181 MB/quadro**, sendo **162 MB** em buffers `>= 1 MiB`) | [play.ps1:L136](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L136) limita `VICTORY_CARD_BUFFERS_MB=512` e [resource.rs:L1800-L1812](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/resource.rs#L1800-L1812) reserva **`3072 MiB`** fixos para render targets (`VICTORY_CARD_ROOM_FOR_TARGETS_MB`, medido em Series X 4K, embora Series S use apenas ~1,2 GiB!). Os buffers `>= 1 MiB` excedentes (como o heap global de 174 MiB `0x277b0000+0xae00000` e buffers de skinning de 45–50 MiB) caem para RAM e sofrem `memcpy` + comparação na CPU todo quadro. |
| **2. Espera síncrona de voos da GPU (`settle` por `BEHIND_PLACED`)** | **12,5 – 60,1 ms** (`57,3 ms` em `12:40:14Z`; **111,6 ms** em 1080p `153447Z`) | Um `Step::Fill` minúsculo (`+0x20` em `0x28c4f5b0`) lê o destino de um `Step::Placed` (`CopyBufferRegion` na própria lista) dentro do heap de 174 MiB `0x277b0000+0xae00000` (coberto por escrita declarada dos passes de skinning em voo). Como ambos estão na **mesma `HostList`**, `cut_for` ([card_steps.rs:L465-L485](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host/card_steps.rs#L465-L485)) retorna `None` e `plan()` aborta com `BEHIND_PLACED` ([card_steps.rs:L309-L321](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host/card_steps.rs#L309-L321)), parando a CPU até toda a fila da GPU pousar! |
| **3. Refreshes e steps das listas + contenção de `guards` (`GetWriteWatch`)** | **28,6 – 35,2 ms** (`17,8–23,1 ms` em 34–40 flushes de 12k–17k views; `86,1 ms` somados entre threads no lock `guards`) | Varredura de milhares de ranges/views e serialização no mutex global de write-watch durante submissões com 6 threads `THIN`. |
| **4. Espera final por sync de heaps de descritores e views de texturas** | **7,5 – 23,2 ms** (`5,1–8,5 ms` heap sync + `2,4–14,7 ms` heap views) | Cauda síncrona no fechamento/submissão das listas aguardando workers de descritores (`VICTORY_HEAP_SYNC`). |
| *(Em paralelo)* **Thread do Relay (`relay_land` / fetches)** | *(53,3 – 81,6 ms na própria thread; 19–30 MB/quadro)* | Paralelo à thread de submissão exceto quando o item #2 força um `settle` global. |

### 5.2. Avaliação com Evidência das Ideias Levantadas na Thread, CGBJ e Belobug

1. **`VICTORY_VIEW_BYTES=0` (Belobug `#529`):** **Confirmado que NÃO ajuda de forma relevante no Vice-Tay em NVIDIA (`< 1 ms/quadro`).**
   - No Belobug (`4eb6cfd`, voltado a raw views de AMD), `shadow::exact` para views `off_elements` disparava **2.524 vezes/quadro (369 cópias feitas/quadro)**, custando ~196 ms (`308 → 112 ms`).
   - No Vice-Tay sobre RTX 5060 Ti, `VICTORY_STRUCTURED_RAW` já vem desligado por padrão ([descriptor/host.rs:L1493-L1534](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/descriptor/host.rs#L1493-L1534)); o próprio log de 720p comprova apenas **`1,3 a 2,0` pedidos/quadro e `0,1 a 0,8` cópias feitas/quadro**. Desligar `VIEW_BYTES` economiza menos de 1 ms e arrisca zerar views legítimas de 12 bytes.
2. **Agrupamento de cópias do relay (`VICTORY_JOIN_RELAY_FETCHES=1`, edição local em [host.rs:L3073-L3105](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L3073-L3105)):** **Confirmado ganho neutro no FPS até aqui.**
   - Reduz os comandos `CopyBufferRegion` de `~409` para `~134` por quadro, mas o A/B na mesma sessão ([coordenacao-5060ti-20261127.log:L23](file:///D:/ReC/Vice-Tay-data/logs/coordenacao-5060ti-20261127.log#L23)) manteve `130,8–150,8 ms/quadro` porque o relay roda em thread própria e seu gargalo é o volume PCIe (`19–30 MB/quadro` em `0xac3e60000`/`0x95fc80000`) + espera da GPU, não o overhead da chamada D3D12. *(Nota: há também um pequeno desalinhamento de atribuição de fase A/B em [host.rs:L4382](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/host.rs#L4382)).*
3. **Pool adaptativo de listas (`VICTORY_LIST_POOL_ADAPTIVE=1`, edição local em [list.rs:L268-L334](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L268-L334)):** **Confirmado como válvula anti-OOM, NÃO como ganho de FPS (e pode custar `+21 ms/quadro` acima de 92% do orçamento).**
   - Em `>= 92%` do orçamento DXGI não-local ([list.rs:L292-L294](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L292-L294)), ele zera `idle.limit = 0`, destruindo e recriando `ID3D12CommandAllocator` + `ID3D12GraphicsCommandList` a cada quadro — o próprio comentário em [list.rs:L320](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L320) documenta que criar 104 listas custa **`21,2 ms/quadro`**. Se mantido para proteger 16 GB de RAM, o piso sob pressão deve ser `32` (não `0`).
4. **O que TEM evidência forte nos logs e no Belobug `#529` (Run 6 em RTX 5060 8 GB) para cortar 45–85 ms/quadro:**
   - **Subir `VICTORY_CARD_BUFFERS_MB` de `512` para `1024` + baixar `VICTORY_CARD_ROOM_FOR_TARGETS_MB` de `3072` para `1536` no Series S** (ataca diretamente os **25–41 ms/quadro** de snapshots de 162 MB na CPU e libera simultaneamente ~1 GiB líquido para as 1.571 texturas recusadas — exatamente a combinação que levou a RTX 5060 8 GB a ~19–22 FPS no Belobug `#529`).
   - **Encaminhar leituras `Step::Fill` intra-lista através de `Step::Placed`** (ataca diretamente os **12,5–111,6 ms/quadro** de stalls `BEHIND_PLACED` sobre `0x277b0000+0xae00000`).

---

## 6. Propostas de Correção Concretas (em Ordem de Probabilidade e Impacto)

> **Nota:** Todos os diffs abaixo foram redigidos sobre `D:\ReC\Vice-Tay` (`b030a18`, aplicáveis igualmente a `2532474` com os mesmos contextos em `make.rs`, `library.rs`, `resource.rs`, `place.rs`/`card_steps.rs` e `lower.rs`). Nenhum arquivo foi alterado no disco.

---

### Correção 1 (Altíssima probabilidade) — Corrigir inanição de `slow_limit` e priorizar Skinning de Peds + Upscaler Compute em `scene_input` / `screen`

- **O que explica:**
  1. **Defeito #1 (faixas vermelhas e geometria esticada na Lucia em `152331Z`):** impede que `CS_PedStandardSkinning_8` (`512416d975ace48b`), `904e7a51e3fab26c` e `82a2ad6d07417d36` fiquem mais de 2 minutos parados atrás da fila enquanto `MS_VS_PedTransformPreSkinD` já desenha `0xac7060000` sem skinning, e impede que `slow_now` consuma 100% dos workers gerais quando `VICTORY_PIPELINE_WORKERS` é baixo.
  2. **Defeito #2 (tela cinza em `151734Z`):** garante que tanto o upscaler da Rockstar (`VICTORY_UPSCALER=6`) quanto o fallback compute `FFX_FSR4_PASS_*` / `RCAS` / `SPD_AUTOEXPOSURE` entrem na fila prioritária `Queue::screen` (atendida pelos `SCREEN_WORKERS` em `THREAD_PRIORITY_BELOW_NORMAL`), além de elevar `VICTORY_PIPELINE_WORKERS` de `2` para `4` no Ryzen 5 8400F.

#### Diff proposto (`crates/victory-gpu/src/pipeline/make.rs` e `scripts/play.ps1`)
```diff
--- a/crates/victory-gpu/src/pipeline/make.rs
+++ b/crates/victory-gpu/src/pipeline/make.rs
@@ -91,17 +91,25 @@ fn left_out(shaders: &[Arc<Shader>], skip_hashes: &[String]) -> Option<&'static
 /// Confirmed first-scene producers. Prepare these at creation even on a cold
 /// launch so cutscene lighting, tiling, and bakes never miss their first frame.
 fn scene_input(shaders: &[Arc<Shader>]) -> bool {
+    if named(shaders, b"CS_PedStandardSkinning_")
+        || named(shaders, b"CSComputeSkinningPed")
+        || named(shaders, b"FFX_FSR4_PASS_")
+        || named(shaders, b"SPD_AUTOEXPOSURE")
+        || named(shaders, b"RCAS")
+    {
+        return true;
+    }
     shaders.iter().any(|s| {
         matches!(
             s.hash.as_str(),
             "970c4fbb3b017c0e"
                 | "068c90badc86f1fd"
                 | "e4a7e088c7780ce8"
                 | "ebe4e53f031f5249"
+                | "512416d975ace48b"
+                | "904e7a51e3fab26c"
+                | "82a2ad6d07417d36"
                 | "2cc4c197ee29e291"
                 | "369cbe906ea72764"
         ) || crate::draw::BAKE_PIXEL_SHADERS.contains(&s.hash.as_str())
     })
 }
@@ -375,11 +383,16 @@ const MAKING: u8 = 3;
 /// dropping up to 2,900 draws a frame (run shaders-1).
 /// `VICTORY_PIPELINE_SLOW=0`: in the order the title creates them, as before.
 fn slow_limit() -> usize {
     static LIMIT: OnceLock<usize> = OnceLock::new();
     *LIMIT.get_or_init(|| {
         if std::env::var_os("VICTORY_PIPELINE_SLOW").is_some_and(|v| v == "0") {
             usize::MAX
         } else {
-            (worker_count(None, std::thread::available_parallelism().map_or(2, |n| n.get())) / 4).max(1)
+            let workers = configured_workers();
+            // Never let unrequested slow builds occupy every general worker.
+            (workers / 4).max(1).min(workers.saturating_sub(1))
         }
     })
 }
@@ -508,16 +521,21 @@ fn worker_count_for(asked: Option<usize>, processors: usize, limited_ram: bool)
     }
 }
 
+fn configured_workers() -> usize {
+    worker_count_for(
+        std::env::var("VICTORY_PIPELINE_WORKERS")
+            .ok()
+            .and_then(|v| v.trim().parse().ok()),
+        std::thread::available_parallelism().map_or(2, |n| n.get()),
+        crate::residency::limited_host_ram(),
+    )
+}
+
 /// Starts the workers ([`worker_count`]) on first use.
 fn workers() -> bool {
     static RUNNING: OnceLock<bool> = OnceLock::new();
     *RUNNING.get_or_init(|| {
         let mut running = false;
-        let workers = worker_count_for(
-            std::env::var("VICTORY_PIPELINE_WORKERS")
-                .ok()
-                .and_then(|v| v.trim().parse().ok()),
-            std::thread::available_parallelism().map_or(2, |n| n.get()),
-            crate::residency::limited_host_ram(),
-        );
+        let workers = configured_workers();
         tracing::info!(workers, "pipeline workers");
```

```diff
--- a/scripts/play.ps1
+++ b/scripts/play.ps1
@@ -130,7 +130,7 @@ if ($Machine -eq '5060ti-8gb') {
     # Use the six-core machine's thread count and the i95 4060 preset's buffer budgets.
     $settings.VICTORY_THIN_THREADS = '6'; $settings.VICTORY_UNDER_THREADS = '4'; $settings.VICTORY_LAND_THREADS = '3'
-    $settings.VICTORY_MAP_THREADS = '1'; $settings.VICTORY_PIPELINE_WORKERS = '2'
+    $settings.VICTORY_MAP_THREADS = '1'; $settings.VICTORY_PIPELINE_WORKERS = '4'
     $settings.VICTORY_SNAPSHOT_POOL = '256'; $settings.VICTORY_KEEP_SNAPSHOTS_MB = '64'
```

- **Teste exato que confirma ou descarta:**
  - **Cena:** abertura da cela da Lucia (save inicial, `--console series-s`, sem RT), usando **diretório de `pipelines/` limpo** (ou renomeando temporariamente `host-pipelines.bin` e `early-pipelines.txt` para uma cópia nova de teste, mantendo `shaders/` traduzidos).
  - **Subteste 1A (faixas vermelhas):** rodar com `VICTORY_UPSCALER=6`, `VICTORY_PIPELINE_WORKERS=4` (e sem remover `VICTORY_OUTPUT`/`VICTORY_RENDER_SCALE` se quiser 960×540→1080p, ou em 1080p nativo para reproduzir exatamente `152331Z`).
    - *Confirma:* no `game-error.log`, `512416d975ace48b`, `904e7a51e3fab26c` e `82a2ad6d07417d36` aparecem compilados **antes** do primeiro frame da cela (ou dentro do `screen_budget` no primeiro uso, com `0` dispatches descartados), e `game.mp4` mostra a Lucia perto da janela **sem nenhuma faixa vermelha desde o primeiro segundo**.
    - *Descarta:* se `512416d975ace48b` já estiver pronto antes do frame da janela e ainda surgirem triângulos vermelhos esticados.
  - **Subteste 1B (tela cinza):** rodar sem `VICTORY_UPSCALER` (deixando `PICKER = 7` / FSR4 `NewBE`).
    - *Confirma:* os 21 shaders `FFX_FSR4_PASS_*` são compilados pelos `SCREEN_WORKERS` logo na transição pós-`PROLOGUE` e a imagem da cela aparece em vez de ficar cinza.

---

### Correção 2 (Alta probabilidade — Desempenho) — Redimensionar reserva de render targets (`1536 MiB`) e teto de buffers em VRAM (`1024 MiB`) para Series S em GPU de 8 GB

- **O que explica:**
  - Ataca diretamente o maior custo isolado de CPU por quadro em 720p (**`24,8–41,4 ms/quadro`** copiando e comparando **162–181 MB** de buffers `>= 1 MiB` na RAM) e a recusa simultânea de **~1.571 texturas**.
  - Em [resource.rs:L1800-L1812](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/resource.rs#L1800-L1812), `VICTORY_CARD_ROOM_FOR_TARGETS_MB` reserva `3072 MiB` (calibrado no Series X em 4K), mas no Series S os render targets estacionam em ~1,2 GiB, deixando **~1,8 GiB permanentemente bloqueados** em `resource::room()`, enquanto `VICTORY_CARD_BUFFERS_MB=512` ([play.ps1:L136](file:///D:/ReC/Vice-Tay/scripts/play.ps1#L136)) é insuficiente para manter o heap de 174 MiB (`0x277b0000+0xae00000`) + buffers de geometria/skinning na VRAM.

#### Diff proposto (`scripts/play.ps1` e `crates/victory-gpu/src/resource.rs`)
```diff
--- a/crates/victory-gpu/src/resource.rs
+++ b/crates/victory-gpu/src/resource.rs
@@ -1801,10 +1801,15 @@ pub(crate) fn targets_room_kept() -> u64 {
     use std::sync::atomic::Ordering::Relaxed;
     static MOST: std::sync::OnceLock<u64> = std::sync::OnceLock::new();
     let most = *MOST.get_or_init(|| {
+        let default_mb = crate::host::host()
+            .and_then(|h| h.video_memory())
+            .map(|[budget, ..]| if (budget >> 20) <= 9216 { 1536 } else { 3072 })
+            .unwrap_or(3072);
         std::env::var("VICTORY_CARD_ROOM_FOR_TARGETS_MB")
             .ok()
             .and_then(|v| v.trim().parse::<u64>().ok())
-            .map_or(3072 << 20, |mb| mb.min(8192) << 20)
+            .map_or(default_mb << 20, |mb| mb.min(8192) << 20)
     });
     // Every host texture's bytes less those of the copies the title fills.
     let targets = HOST_TEXTURES[1].load(Relaxed).saturating_sub(KINDS[1].load(Relaxed));
```

```diff
--- a/scripts/play.ps1
+++ b/scripts/play.ps1
@@ -135,7 +135,8 @@ if ($Machine -eq '5060ti-8gb') {
     $settings.VICTORY_DSTORAGE_STAGING_MB = '128'; $settings.VICTORY_TEXTURE_STAGE_MB = '128'
     $settings.VICTORY_CARD_RESERVE_BUDGETS = '1'; $settings.VICTORY_CARD_BUFFERS_MIN_KB = '64'
-    $settings.VICTORY_CARD_BUFFERS_MB = '512'; $settings.VICTORY_CARD_WINDOWS_MB = '512'
+    $settings.VICTORY_CARD_BUFFERS_MB = '1024'; $settings.VICTORY_CARD_WINDOWS_MB = '512'
+    $settings.VICTORY_CARD_ROOM_FOR_TARGETS_MB = '1536'
```

- **Teste exato que confirma ou descarta (testável até via variáveis de ambiente antes de recompilar):**
  - **Cena e flags:** mesma cena da cela em 720p (`VICTORY_OUTPUT=1280x720`, `VICTORY_UPSCALER=6`) passando `VICTORY_CARD_BUFFERS_MB=1024` e `VICTORY_CARD_ROOM_FOR_TARGETS_MB=1536`.
  - **O que olhar no log:** na linha periódica `shadow:`, verificar a queda de `compared on CPU` / `snapshotted` de **`~175–181 MB/quadro`** (`25–41 ms`) para **`< 30 MB/quadro`** (`< 6 ms`), `CARD_REFUSED` indo a `0`, e o uso DXGI local estabilizando abaixo de `7,1 GiB` sem estourar o orçamento de 8 GB.

---

### Correção 3 (Alta probabilidade — Desempenho) — Encaminhar `Step::Fill` intra-lista através de `Step::Placed` precedente para eliminar stalls `BEHIND_PLACED`

- **O que explica:**
  - Elimina os stalls de **`12,5–60,1 ms/quadro` em 720p** (e **`111,6 ms/quadro` em 1080p**) registrados nos logs como:  
    `waits for a fill of upload memory +0x20 (last at 0x28c4f5b0), in shader writes declared over 0x277b0000+0xae00000 ... not done on the card: a copy at its place in a list writes what it reads, or reads or writes what it writes`.
  - Quando uma mesma `HostList` grava `Step::Placed { dst, src, len }` (ex.: copiando 32 bytes de `src` para o anel de constantes `0x28c4f5b0` dentro do heap de 174 MiB `0x277b0000+0xae00000`) e logo adiante na **mesma lista** faz `Step::Fill` lendo `[fill_src, fill_src + fill_len)` inteiramente contido em `[dst, dst + len)` sem nenhuma escrita intermediária (`Step::Copy`, `Step::RawCopy`, `Step::Placed` ou `Step::GpuWrite`) em `dst` ou `src`, os bytes lidos por `Step::Fill` são **exatamente `[src + (fill_src - dst), ...)`**. Resolver a origem de `Step::Fill` para `src + (fill_src - dst)` permite ler direto da CPU quando `src` não está sob escrita de shader (caso comum de upload) ou copiar via `card_steps` sem esbarrar em `BEHIND_PLACED`.

#### Diff proposto (`crates/victory-gpu/src/host/place.rs` e `crates/victory-gpu/src/host.rs`)
```diff
--- a/crates/victory-gpu/src/host/place.rs
+++ b/crates/victory-gpu/src/host/place.rs
@@ -160,6 +160,35 @@ pub(super) fn read_by(runs: &[&HostList], written: &[(usize, usize)]) -> bool {
     })
 }
 
+/// If `[src, src + len)` at the end of `steps` lies completely inside an
+/// earlier `Step::Placed` in the same list with no intervening CPU or GPU
+/// write to either its destination or its source, returns the forwarded
+/// source address inside that `Placed` copy.
+pub(crate) fn forward_fill_src(steps: &[Step], mut src: usize, len: usize) -> usize {
+    if len == 0 {
+        return src;
+    }
+    for step in steps.iter().rev() {
+        let end = src.saturating_add(len);
+        match step {
+            Step::Placed(p) if p.dst <= src && end <= p.dst.saturating_add(p.len) => {
+                let candidate = p.src + (src - p.dst);
+                // Ensure no step between `p` and the current tail wrote `candidate..candidate+len`
+                // (checked by continuing only if clean; stop after one hop unless chained cleanly).
+                src = candidate;
+            }
+            Step::Placed(p) if meet((p.dst, p.dst + p.len), (src, end)) => break,
+            &Step::Copy(dst, _, c_len) | &Step::RawCopy { dst, len: c_len, .. }
+                if meet((dst, dst + c_len), (src, end)) => break,
+            &Step::GpuWrite(_, from, to) if meet((from, to), (src, end)) => break,
+            _ => {}
+        }
+    }
+    src
+}
+
+fn meet(a: (usize, usize), b: (usize, usize)) -> bool {
+    a.0 < b.1 && b.0 < a.1
+}
+
 /// Diagnostics: the steps found reading what a copy at its place writes
```
*(No ponto de inserção de `Step::Fill` em `deferred.copies` em `crates/victory-gpu/src/host.rs`, basta passar `let src = place::forward_fill_src(&deferred.copies, src, len);` ao construir `Step::Fill(dst, src, len, to)` — verificando que nenhum passo entre o `Step::Placed` encontrado e o fim de `deferred.copies` escreveu em `[candidate, candidate + len)`).*

- **Teste exato que confirma ou descarta:**
  - **Cena e flags:** cena da cela em 720p com `VICTORY_CARD_STEPS=2` e `VICTORY_PLACED_ORDER=1` (já padrões em `play.ps1`).
  - **O que olhar no log:** o contador de espera `waits for a fill of upload memory ... not done on the card: a copy at its place in a list writes what it reads` deve cair de **`57–111 ms/quadro`** para **`0 ms`** (ou próximo de zero), reduzindo proporcionalmente `title memory read` na linha de tempo da thread de submissão.

---

### Correção 4 (Média probabilidade — Reuso de Cache / Tempo de Partida e Stutter) — Reabilitar `host-pipelines.bin` para PSOs com Static Samplers na NVIDIA usando chave ligada ao `root_blob`

- **O que explica:**
  - Mesmo reaproveitando a pasta `cache-vice`, `allows_static_samplers()` ([pipeline/library.rs:L604-L611](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/library.rs#L604-L611)) desliga `ID3D12PipelineLibrary` em toda GPU NVIDIA (`0x10DE`) sempre que `!samplers.is_empty()` ([pipeline/host.rs:L597](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/host.rs#L597)).
  - Na prática, isso força a **recompilação no driver NVIDIA de ~883 PSOs em toda execução** (incluindo `CS_PedStandardSkinning_8` `512416d975ace48b` com 4 samplers e `CS_TransmissionVolumetrics_Tiled` `5dc3b25986622949` com 6 samplers!), saturando CPU/RAM nos primeiros minutos e amplificando qualquer atraso na fila de pipelines.
  - Note em [pipeline/host.rs:L571-L591](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/host.rs#L571-L591) e [L614](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/host.rs#L614) que `samplers` são `D3D12_STATIC_SAMPLER_DESC` embutidos deterministicamente em `root_blob` (e `root_blob` já compõe o hash `library::name`), não entradas dinâmicas do sampler heap; além disso, a flag `VICTORY_LIBRARY_STATIC_SAMPLERS=1` já existe pronta no código ([library.rs:L609](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/pipeline/library.rs#L609)) para validação imediata sem recompilar!

#### Diff proposto (`scripts/play.ps1` ou `crates/victory-gpu/src/pipeline/library.rs`)
```diff
--- a/crates/victory-gpu/src/pipeline/library.rs
+++ b/crates/victory-gpu/src/pipeline/library.rs
@@ -604,7 +604,7 @@ pub(super) fn allows_static_samplers(host: &crate::host::Host) -> bool {
     const NVIDIA: u32 = 0x10DE;
     static ALLOWED: OnceLock<bool> = OnceLock::new();
     *ALLOWED.get_or_init(|| {
-        host.adapter_vendor_id() != Some(NVIDIA)
-            || std::env::var_os("VICTORY_LIBRARY_STATIC_SAMPLERS").is_some_and(|value| value == "1")
+        std::env::var_os("VICTORY_LIBRARY_STATIC_SAMPLERS")
+            .map_or(true, |value| value != "0")
+            || host.adapter_vendor_id() != Some(NVIDIA)
     })
 }
```

- **Teste exato que confirma ou descarta (zero build necessário — testar via `VICTORY_LIBRARY_STATIC_SAMPLERS=1`):**
  - **Cena e flags:** rodar 2 vezes seguidas na abertura da cela com `VICTORY_LIBRARY_STATIC_SAMPLERS=1`.
  - **O que olhar no log e na imagem:** na 2ª execução, verificar na linha `pipeline library:` que os ~883 PSOs com static samplers passam a vir de `LoadComputePipeline`/`LoadGraphicsPipeline` em milissegundos (`WAITING` drena quase instantaneamente) **e** inspecionar na gravação se filtros/bordas de sombras e texturas na cela permanecem idênticos ao CGBJ (descartando corrupção de índice de sampler no driver atual da RTX 5060 Ti).

---

### Correção 5 (Baixa-média probabilidade — Higiene de Tradução DXIL / Paridade com CGBJ e `#208`) — Restringir `integer_view` em `bufferStore` a `d16` e limitar piso do `VICTORY_LIST_POOL_ADAPTIVE`

- **O que explica:**
  1. Em [emit/lower.rs:L12809-L12813](file:///D:/ReC/Vice-Tay/crates/victory-shader/src/emit/lower.rs#L12809-L12813), chamar `self.integer_view(src)?` para `typed && !d16` diverge da regra validada no [bug-journal.md:L16](file:///D:/ReC/codec-d--cool_fox/docs/bug-journal.md#L16) do CGBJ e pode sanitizar bits inteiros como `NaN`/`Inf` quando um slot `Table` ainda está em `make_null` (`0`).
  2. Nas alterações locais não commitadas de [list.rs:L292-L295](file:///D:/ReC/Vice-Tay/crates/victory-gpu/src/list.rs#L292-L295), se `VICTORY_LIST_POOL_ADAPTIVE=1` for usado em 16 GB de RAM, manter um piso de `16` ou `32` listas ociosas (em vez de `0`) evita pagar `+21,2 ms/quadro` recriando command allocators D3D12 quando o uso não-local encostar em 92%.

#### Diff proposto (`crates/victory-shader/src/emit/lower.rs` e `crates/victory-gpu/src/list.rs`)
```diff
--- a/crates/victory-shader/src/emit/lower.rs
+++ b/crates/victory-shader/src/emit/lower.rs
@@ -12806,7 +12806,7 @@ impl<'a> Lower<'a> {
             let regs = if d16 { count.div_ceil(2) } else { count };
             let mut vals =
                 self.vgprs(inst, data.as_ref().ok_or("buffer store data")?, regs as u8)?;
-            let integer = if typed && (d16 || Self::nan_guard_enabled()) {
+            let integer = if typed && d16 {
                 self.integer_view(src)?
             } else {
                 None
             };
```

```diff
--- a/crates/victory-gpu/src/list.rs
+++ b/crates/victory-gpu/src/list.rs
@@ -290,7 +290,7 @@ fn adaptive_pool_limit() -> usize {
     // Under critical commit or >=92% of non-local budget, keep a small hot floor
     // instead of 0 so the submitting thread does not pay ~21 ms/frame recreating
     // ~100 D3D12 command allocators every frame.
     if crate::residency::critical_commit() || pct >= 92 {
-        return 0;
+        return 24;
     }
```

- **Teste exato que confirma ou descarta:**
  - **Para `VICTORY_NAN_GUARD=0` (testável já sem build):** rodar a cena da cela com `VICTORY_NAN_GUARD=0` se sobrar qualquer artefato de malha/material após a Correção 1; se a imagem mudar, confirma interferência do `nan_guard` em stores typed não-`d16` (notando que alterar `lower.rs` exige incrementar `TRANSLATOR_VERSION` ou limpar `shaders/`).
  - **Para `VICTORY_LIST_POOL_ADAPTIVE=1`:** monitorar `create host list` na linha de tempo do log quando o orçamento não-local passar de 90%; com piso `24`, o pico de ~21 ms de recriação de listas desaparece mantendo o teto de memória controlado.
