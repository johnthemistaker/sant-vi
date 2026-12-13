# Sant-VI · Frente 02 R2 · Relatório Técnico — Base Enxuta, Correções de Auditoria e Bancada D3D12 Offline

- **Área isolada R2**: `S:/Sant-VI-dev/engenharia/02-pso-r2`
- **Branch / HEAD**: `sant/02-base-r2` · `56af84187a818d7c148da0d73bf6ad839ad669a9` (tree `b54a4eaa94cf799139cfedc96d911a052ee872e0`)
- **Base aprovada de entrada (`01-cpu-r2`)**: `ed6e32966383067ad6b8753065082a1a40dc76cf` (`e4fc81593fdb9236e58c235c6fd9900c891f9195`) — **284/284 arquivos intocados**
- **Registro da pesquisa R1 (`02-pso`)**: `61a3278f05c58593989ca51dc06f119d8e2204ea` (`16eddd9c00ee37fffe43e24751266e121fa492ae`, `SHA256SUMS.txt` `4b74ea76...`) — **255/255 arquivos intocados**
- **Controle imutável (`baseline-0175fa2`)**: `0175fa27aa00da84991a54cf769c4db64be707a0` (`db53b8fe28f923718b2b059567ffb86a0123dddf`) e `01-cpu` (**330/330 arquivos intocados**); `e45eed7` e `16f9076` verificados ausentes na ancestralidade
- **Binário release (`bin/56af841/vodka.exe`)**: SHA-256 `5dcfdff79d6b051320a5bee5bba2dc90147b099369aa7fa78711bf92ec4bd7f6` (`VODKA_BUILD_ID=sant-02-r2-56af84187a818d7c148da0d73bf6ad839ad669a9`)
- **Nenhum ganho de FPS em partida foi medido nesta frente.** Todos os números abaixo distinguem estritamente entre (a) medições reais de CPU/RAM em release no catálogo, (b) bancada D3D12 real offline sobre receitas históricas exatas (diagnóstico treinado no histórico, não rota inédita) e (c) simulação cronológica offline.

---

## 1. Resolução Ponto a Ponto do Parecer da Coordenação (`02-pso/PARECER-COORDENACAO.md`)

| Achado | Ação em R2 | Verificação |
|---|---|---|
| **Base enxuta + Commit 1 (`c4f33e6`)** | Integrado como Commit 1 (`f7ef65a`) com árvore idêntica a `c4f33e6` (`e7d8195aee9dc3205551769d46fe49dcbd454713`); **única otimização ativa por padrão** (junto à contenção de panic `make_with`). | 10/10 vitórias em AB/BA release + 42/42 hashes `selected-*.txt` (com renomeação prévia anti-reuso). |
| **Achado #1 (corrida de `boost_maker`, default OFF, `here=false`, ramo `bind_trace`)** | (1) `LARP_S02_BOOST_MAKER` passado a **opt-in OFF por padrão**; (2) `Making::drop` e `finish_making_in` sincronizam liberação de `maker`, leitura/limpeza de `WORKER_BOOSTED` e restauração de prioridade **sob o mesmo `PRIORITY_LOCKS[idx]`**, removendo `after_made` sem lock; (3) falha parcial Win32 (`eco_ok \|\| prio_ok`) sempre agenda restauração; (4) auditoria factual de `here=false` reescrita sem alegar inversão comprovada; (5) ramo `if let Some(trace) = &p.bind_trace` em `draw.rs:3899` documentado explicitamente (sem alegar "custo zero"). | 4 novos testes determinísticos (`s02_boost_maker_*`), incluindo corrida com `raise()` suspenso por `Condvar`, falha parcial e reatribuição — 8/8 combinações verdes. |
| **Achado #2 (prazos, conclusão, overrun em voo, RAM transitória)** | `replay_r2.py` usa `simulate_workers_strict`: só conta como pronto antes do mundo trabalhos com `end <= budget`; trabalhos admitidos com `start < budget < end` são contabilizados separadamente como `in_flight`, com `overrun_wall_ms` e `overrun_cpu_ms` reais (jamais `0,0 s` fixo). `prewarm.rs` e este relatório documentam que `Create` em andamento não é preemptada e que `0 PSOs retidos` não equivale a zero RAM de pico do compilador do driver (`~400–600 MiB/worker`). `LARP_S02_PREWARM` permanece **OFF por padrão**. | `evidence/replay_r2.json` reporta `in_flight_at_world_max`, `in_world_overrun_wall_max_ms`, `in_world_overrun_cpu_sum_ms` e `transient_prewarm_workers`. |
| **Achado #3 (delta vs C1, calibração 3.1 vs 3.2, proveniência com hashes, cache privado vs compartilhado)** | (1) Reporta ambos os deltas: vs histórico bruto (`24,96 s` / `17,91 s`) e **diferencial primário vs Controle C1 simulado (`21,86 s` / `17,39 s`)**, mantendo explícito `11/11` e `9/9` pausas `>500 ms`; (2) separa **Calibração Prospectiva 3.1** (`pso-52.csv` + `catalog_31.tsv`, zero dados de 3.2) de **Calibração Retrospectiva 3.2** (explicitamente marcada retrospectiva); (3) fixa SHA-256, tamanho, mtime e origem de todas as entradas — inclusive `created-pipelines.bin`, `created-shaders.bin`, `drawn-pipelines.txt` e `quad-pipelines.txt` lidos somente leitura da instalação viva em `C:` — em `evidence/input_provenance.json` com snapshots congelados em `data/`; (4) distingue explicitamente cache privado por perfil (protocolo 3.2 real) de cadeia simulada de cache compartilhado (Modos B1/B2). | `evidence/input_provenance.json`, `evidence/replay_r2.json`. |
| **Achado #4 (exclusividade `FRONTIER`/`PREWARM`, equivalência Rust×Replay, leitura + seleção única 640)** | (1) `resident.rs` torna `PREWARM` e `FRONTIER` **mutuamente exclusivos** via `effective_frontier_cap` (`FRONTIER=0` quando `PREWARM>0`; baseline intocado quando `PREWARM=0`); (2) replay mede explicitamente todas as políticas (`C0`, `C1`, `PW_EXCL_4w`, `PW_EXCL_6w` e `BOTH`); (3) teste real `s02_catalog_startup_and_prewarm_equiv` exporta as 640 chaves ordenadas + escores + `cull`/`bake` em `offline-plan` e `seed32`, confirmando **640/640 exatos em ordem, escore inteiro e float, com `cull=0` e `bake=0`**; (4) benchmark mede separadamente leitura inicial e seleção única `640`. | `s02_prewarm_and_frontier_are_mutually_exclusive`, `evidence/rust-prewarm-*.tsv`, `evidence/catalog-abba-summary.json`, `evidence/startup-breakdown-summary.json`. |

---

## 2. Commits Enxutos em `sant/02-base-r2` (sobre `ed6e329`)

1. **`f7ef65a50bcac1b1906c44ec24ac2935c93cf848`** (tree `e7d8195a...` = `c4f33e6^{tree}`) — `pipeline/created: stream catalog reads, intern graphics streams, and share stored shaders` (**ativo por padrão**).
2. **`5d9572103d8403d590f2743ef93a7011eb8fa2d5`** — `pipeline/make: contain worker panics and add opt-in synchronized boost and bind trace` (**`make_with` ativo por padrão**; `LARP_S02_BOOST_MAKER` **OFF por padrão** com posse/restauração sincronizada sob `PRIORITY_LOCKS`; `LARP_PSO_BIND_TRACE_US` **OFF por padrão**, com 1 ramo `Option::is_some()` em `draw.rs:3899`).
3. **`56af84187a818d7c148da0d73bf6ad839ad669a9`** — `pipeline/make: add opt-in exclusive pre-world warm-blob queue (LARP_S02_PREWARM)` (**opt-in OFF por padrão**, mutuamente exclusivo com `FRONTIER`, todas as 3 flags em `manifest::RUNTIME_ONLY`).

**Perfil padrão efetivo do binário `sant/02-base-r2` (sem variáveis extras)**: apenas **Commit 1 (`created.rs`) + contenção de panic `make_with`**. `boost_maker`, `bind_trace` e `prewarm` ficam todos desligados por padrão.

---

## 3. Benchmark Real em Release — AB/BA Separado (`ed6e329` vs `56af841`)

Executado em `Idle`, afinidade `5`, `--test-threads=1`, 1 warmup + 3 pares A/A + 10 pares alternados AB/BA com `psapi.dll!GetProcessMemoryInfo` em todas as execuções (`evidence/catalog-abba.csv`, `evidence/catalog-abba-summary.json`):

| Métrica | Controle `ed6e329` Mediana [IQR] | Candidata R2 `56af841` Mediana [IQR] | Delta / Speedup | Vitórias | Ruído A/A |
|---|---:|---:|---:|---:|---:|
| **Seleção única 640 (`select_0_640_ms`)** | `822,73 ms` [`2,75`] | **`319,26 ms`** [`1,19`] | **`-503,48 ms` (`-61,20%`, `2,58×`)** | **10/10** | `-0,4% .. +1,2%` |
| **Leitura + indexação (`wall - select_sum`)** | `3.096,02 ms` [`69,09`] | **`1.796,34 ms`** [`875,34`] | **`-1.299,68 ms` (`-41,98%`, `1,72×`)** | **10/10** | `-4,3% .. +45,5%` |
| Soma 18× `S32 SELECT` (`select_sum_ms`) | `14.772,88 ms` [`59,97`] | **`5.743,64 ms`** [`10,60`] | **`-9.029,24 ms` (`-61,12%`, `2,57×`)** | **10/10** | `-0,1% .. +0,4%` |
| Tempo total `s32_catalog` (`wall_ms`) | `17.845,11 ms` [`141,49`] | **`7.553,52 ms`** [`869,91`] | **`-10.291,59 ms` (`-57,67%`, `2,36×`)** | **10/10** | `-0,4% .. +7,5%` |
| **Peak Working Set** (`psapi`) | `506,94 MiB` [`0,12`] | **`325,92 MiB`** [`0,12`] | **`-181,02 MiB` (`-35,71%`)** | **10/10** | — |
| **Peak Commit** (`psapi`) | `555,04 MiB` [`0,10`] | **`400,10 MiB`** [`0,34`] | **`-154,94 MiB` (`-27,92%`)** | **10/10** | — |

### Breakdown isolado de inicialização única na Candidata R2 (`10` execuções por catálogo — `evidence/startup-breakdown-summary.json`)

| Catálogo Real | `rows` / `containers` | `read` Mediana | `keys` Mediana | `frontier(640)` Mediana | `prewarm(640)` Mediana | Peak WS Mediana | `cull` / `bake` no top-640 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `offline-plan` (arquivo congelado S:) | `88.579` / `19.050` | **`169,4 ms`** | `532,2 ms` | **`322,4 ms`** | **`320,9 ms`** | `326,41 MiB` | **`0` / `0`** |
| `seed32` (snapshot C: → S:) | `88.588` / `19.060` | **`168,8 ms`** | `529,6 ms` | **`321,0 ms`** | **`321,7 ms`** | `326,81 MiB` | **`0` / `0`** |

- **Equivalência Rust × Replay Python (`evidence/replay_r2.json`)**:
  - `offline-plan`: **640/640** chaves idênticas na mesma ordem, **640/640** escores inteiros idênticos, **640/640** concordância float vs inteiro, `cull=0`, `bake=0`.
  - `seed32`: **640/640** chaves idênticas na mesma ordem, **640/640** escores inteiros idênticos, **640/640** concordância float vs inteiro, `cull=0`, `bake=0`.

---

## 4. Replay Cronológico Corrigido (Simulação Offline — Não Equivale a Driver/FPS)

### 4.1 Calibrações separadas
- **Calibração Prospectiva 3.1 (out-of-sample, zero dados de 3.2 — `pso-52.csv` + `catalog_31.tsv`)**: buckets `<10K: 234,4 ms (n=15)`, `10–20K: 590,9 ms (n=23)`, `20–30K: 840,5 ms (n=3)`, `30–40K: 1.247,0 ms (n=3)`, `>=40K: 2.254,7 ms (extrapolação linear 3.1, n=0)`.
- **Calibração Retrospectiva 3.2 (R1+B, marcada explicitamente como retrospectiva)**: `<10K: 134,1 ms (n=2)`, `10–20K: 500,1 ms (n=6)`, `20–30K: 1.332,4 ms (n=3)`, `30–40K: 1.783,4 ms (n=8)`, `>=40K: 3.384,8 ms (n=2)`.

### 4.2 Resultados sob simulação estrita de prazos e overrun (`evidence/replay_r2.json`)

> **Distinção de escopo de cache**: o protocolo 3.2 real executou cada perfil com estado de cache próprio; os Modos **B1** (`B->UI1->UI2->UIW->U->I`) e **B2** (`R1->R2`) simulam uma **cadeia de cache compartilhado** entre sessões sucessivas, enquanto o Modo **A** simula **início frio isolado** por sessão.

| Calibração / Modo | Política | União | vs C1 Simulado | vs Bruto Hist. | `>500 ms` | Máx. | Hold Extra | PSOs Retidos | Em Voo (Overrun Wall / CPU) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Retro 3.2** · B1 (cadeia comp.) | `C0 (FRONTIER=0)` | `21,86 s` | `0,00 s (0,0%)` | `12,4%` | `11/11` | `9.280 ms` | `0,0 s` | `0` | `0` (`0 ms / 0 ms`) |
| **Retro 3.2** · B1 (cadeia comp.) | `C1 (FRONTIER=640)` | `21,86 s` | base C1 | `12,4%` | `11/11` | `9.280 ms` | `+30,9 s` | `640` | `0` (`0 ms / 0 ms`) |
| **Retro 3.2** · B1 (cadeia comp.) | `PW_EXCL_6w` (exclusivo) | `16,22 s` | **`-5,64 s (-25,8%)`** | `35,0%` | **`11/11`** | `3.642 ms` | `0,0 s` | `0` (6w temp.) | **`6` (`274,3 ms / 918,6 ms`)** |
| **Retro 3.2** · B1 (cadeia comp.) | `BOTH` (`FRONTIER+PW`) | `16,22 s` | `-5,64 s (-25,8%)` | `35,0%` | `11/11` | `3.642 ms` | **`+30,9 s`** | **`640`** | `6` (`274,3 ms / 918,6 ms`) |
| **Retro 3.2** · B2 (cadeia comp.) | `C1 (FRONTIER=640)` | `17,39 s` | base C1 | `2,9%` | `9/9` | `7.212 ms` | `+2,2 s` | `67` | `0` (`0 ms / 0 ms`) |
| **Retro 3.2** · B2 (cadeia comp.) | `PW_EXCL_6w` (exclusivo) | `14,29 s` | **`-3,10 s (-17,8%)`** | `20,2%` | **`9/9`** | `4.114 ms` | `0,0 s` | `0` (6w temp.) | **`6` (`2.696,9 ms / 14.579,7 ms`)** |
| **Prosp 3.1** · B1 (cadeia comp.) | `PW_EXCL_6w` (exclusivo) | `12,71 s` | **`-9,14 s (-41,8%)`** | `49,1%` | `10/11` | `1.803 ms` | `0,0 s` | `0` (6w temp.) | **`6` (`1.154,8 ms / 4.764,5 ms`)** |
| **Prosp 3.1** · B2 (cadeia comp.) | `PW_EXCL_6w` (exclusivo) | `14,29 s` | **`-3,10 s (-17,8%)`** | `20,2%` | `9/9` | `4.114 ms` | `0,0 s` | `0` (6w temp.) | **`6` (`1.871,8 ms / 5.713,9 ms`)** |
| **Prosp 3.1** · A (frio isolado) | `PW_EXCL_6w` (exclusivo) | `30,64 s` | `-12,24 s (-28,6%)` | `28,6%` | `19/20` | `4.114 ms` | `0,0 s` | `0` (6w temp.) | **`6` (`1.871,8 ms / 58.119,8 ms`)** |

**Interpretação honesta**: (1) `BOTH` reproduz exatamente o ganho de `PW_EXCL` pagando todo o custo de hold/RAM de `C1`, justificando a exclusividade em `resident.rs`; (2) mesmo com a simulação corrigida, `PW_EXCL_6w` deixa **até 6 trabalhos em voo** ultrapassando o corte de entrada no mundo (`274 ms` a `2.697 ms` de wall overrun, `0,9 s` a `14,6 s` de CPU em voo) e não reduz o número de pausas `>500 ms` (`11/11` B1, `9/9` B2 sob calibração 3.2), além de ocupar memória transitória do compilador do driver durante o menu; por isso **`LARP_S02_PREWARM` permanece estritamente opt-in (OFF por padrão)**.

### 4.3 Auditoria factual de `here=false` nos logs 3.2
- `S3 wait ... here=false` ocorreu em **8/8 sessões** (`R1`: 16 casos / 14 `>50 ms` / máx `2.161,7 ms`; `R2`: 15/9/`1.295,0 ms`; `B`: 12/11/`1.748,3 ms`; `UI1`: 7/5/`1.034,1 ms`; `UI2`: 7/3/`360,8 ms`; `UIW`: 13/5/`244,9 ms`; `U`: 11/5/`105,6 ms`; `I`: 10/7/`478,3 ms`).
- **Limitação explícita**: `here=false` significa apenas que a thread de desenho não compilou localmente o PSO; os logs não identificam qual thread compilou nem comprovam inversão de prioridade do agendador do SO. Por isso `LARP_S02_BOOST_MAKER` foi corrigido (corrida eliminada e testada deterministicamente) e **mantido opt-in (OFF por padrão)**.

---

## 5. Bancada Diagnóstica Offline de `investigacao-30/resident-34.s3` (Janela Autorizada até 10h08)

> **Escopo e advertência**: `resident-34.s3` contém receitas históricas exatas; esta bancada é **diagnóstico treinado no histórico**, não validação em rota inédita. Executada às `08:43` (1h25 antes das `10:08`), com fila livre, em cache descartável no `S:` (`temp/bench-34-cache`), usando harness externo `bench-34/` (fora de `02-pso-r2/src`), sem stubs, sem jogo, sem saves e sem escrita em `C:`.

### 5.1 Validação de seleção base/quad de `resident-34.s3` (`evidence/resident34-selection.json`)
- SHA-256 `fb08a7b7b63eda9a10d1193304c0973cf07de074127facf154bdaab6b4a1d610`, header BLAKE3 `d4f444b21f696c737c2ff00d2b71658e98dcbc6725bd351124d1ea7e751cb378` íntegro.
- **`3.960` entradas** (`3.631` base + `329` quad; `3.637` chaves únicas, **`3.637/3.637` presentes com todos os contêineres em `seed32`**), sendo **`+34` adições exatas** sobre o controle `resident.s3` (`3.926` entradas): **`19` base + `15` quad**, `0` remoções.
- Cobertura histórica: **`57/57` linhas** e **`34/34` pares `(base, quad)` únicos** de `slow-psos.csv`, incluindo **`4/4` chaves críticas**.

### 5.2 Aquecimento D3D12 real offline na RTX 5060 Ti (driver 621.40) via rota real `larp-gpu` (`evidence/bench34-summary.json`)
Executado sobre o subconjunto delta exato (`34` entradas adicionadas → `resident::dispatch` emitiu **`matched=34, missing=0, graphics=30, quad=15`** = **45 PSOs reais**, em `311 ms`) com `LARP_SHADER_REPLACE` (177 arquivos verificados), `device::create` (27 static samplers), `HostPipeline::new`, `blobs` e `warm-manifest` em cache descartável no `S:`:

| Passada (cache descartável S:) | Wall Total | `wait_ms` / `save_ms` | Peak WS / Commit | `S3 create >=20ms` | `ready=true` | `rejected` | Blobs / Manifest |
|---|---:|---:|---:|---:|---:|---:|---|
| **Pass 1 (Frio)** | `18.881 ms` | `15.894` / `2.846 ms` | `459,46` / `503,90 MiB` | `44` (44 cold, `47,79 s` soma) | **44/44** | **`0`** | `46` blobs (`4,18 MiB`), `45` entradas no manifest |
| **Pass 2 (Quente)** | **`2.825 ms`** | `1.784` / `941 ms` | `318,17` / `387,38 MiB` | `10` (0 cold, 10 cached; 35 `<20 ms`) | **10/10** | **`0`** | `manifest` carregado (`45` entradas, `mode=On`) |

- **Medição real D3D12 nas 4 chaves críticas (Pass 1 frio → Pass 2 reload de blob quente em novo processo)**:
  - `6d148da2`: `3.692,2 ms` (`cold=2.870,8`) → **`43,04 ms`** (`cached=26,64`, `rejected=0`, `ready=true`) — **85,8×**
  - `008852d0`: `2.862,6 ms` (`cold=2.456,0`) → **`66,15 ms`** (`cached=47,36`, `rejected=0`, `ready=true`) — **43,3×**
  - `81f046d3`: `3.609,0 ms` (`cold=3.085,2`) → **`74,46 ms`** (`cached=57,67`, `rejected=0`, `ready=true`) — **48,5×**
  - `b07acae5`: `2.194,1 ms` (`cold=1.996,5`) → **`89,88 ms`** (`cached=74,77`, `rejected=0`, `ready=true`) — **24,4×**
  - Soma das 4 chaves críticas: **`12.357,9 ms` → `273,5 ms`** (**45,2×**, `0` rejeições de blob). Observa-se que o custo real de reload de blob dessas 4 chaves grandes é `43–90 ms` (acima da aproximação otimista de `30 ms`, reforçando a relevância da análise de sensibilidade de `65 ms`).

---

## 6. Limitações e Pendências (Sem Abrir Frente 03)

1. **Nenhum FPS ou frametime de partida real foi medido nesta frente.**
2. **Base recomendada para promoção provisória**: `sant/02-base-r2` (`56af841`) com padrão enxuto (**Commit 1 `created.rs` + `make_with` ativos**; `LARP_S02_BOOST_MAKER`, `LARP_PSO_BIND_TRACE_US` e `LARP_S02_PREWARM` **todos desligados por padrão**).
3. **Validação em partida real na Frente 06**:
   - Medir `sant/02-base-r2` padrão vs `ed6e329` e `0175fa2` em boot frio/quente e deslocamento urbano.
   - Se desejado testar ablações isoladas: `LARP_S32_FRONTIER=0`, `LARP_S02_BOOST_MAKER=1`, `LARP_S02_PREWARM=preworld` (já exclusivo com `FRONTIER`) e `LARP_PSO_BIND_TRACE_US=20000` (antes de avaliar `PREBIND`).
   - Avaliar o plano histórico `resident-34.s3` apenas como referência/semente diagnóstica, nunca como prova de generalização em rota inédita.
4. **Proveniência dos arquivos `seed32`**: `created-pipelines.bin`, `created-shaders.bin`, `drawn-pipelines.txt` e `quad-pipelines.txt` foram lidos somente leitura da instalação ativa em `C:`; seus SHA-256 exatos e timestamps estão congelados em `evidence/input_provenance.json`.
