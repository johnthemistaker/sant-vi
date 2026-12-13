# Sant-VI · Frente 02 · Relatório Técnico — Pipelines e Estabilidade dos Frametimes

- **Área isolada**: `S:/Sant-VI-dev/engenharia/02-pso`
- **Branch / HEAD**: `sant/02-base` · `61a3278f05c58593989ca51dc06f119d8e2204ea` (tree `16eddd9c00ee37fffe43e24751266e121fa492ae`)
- **Base cumulativa de entrada (`01-cpu-r2`, `sant/01-base`)**: `ed6e32966383067ad6b8753065082a1a40dc76cf` (tree `e4fc81593fdb9236e58c235c6fd9900c891f9195`) — preservada intacta (284/284 arquivos verificados)
- **Controle imutável (`baseline-0175fa2`)**: `0175fa27aa00da84991a54cf769c4db64be707a0` (tree `db53b8fe28f923718b2b059567ffb86a0123dddf`) — preservado intacto (e `01-cpu` com 330/330 arquivos verificados)
- **Commits proibidos**: `e45eed7` e `16f9076` verificados ausentes na ancestralidade de `HEAD`
- **Binário release (`bin/61a3278/vodka.exe`)**: SHA-256 `63e91b344f50def46adef45b2fe3687090ac70d244739efa54e2e19742e50d04` (`VODKA_BUILD_ID=sant-02-61a3278f05c58593989ca51dc06f119d8e2204ea`)
- **Perfil preservado**: Series X, 1920×1080, DLSS Qualidade K 2/3, 40 FPS, texturas Full, iluminação alta, reflexos médios, RT FP32 indexado, alias por tiles, table pages staged, blocos 64 MiB, Reflex Boost, FG/RR/Frame Warp desligados, 177/177 `shader-replace` e `resident.s3` idênticos ao controle `0175fa2`.

---

## 1. Resumo Executivo e Decisão de Promoção

A Frente 02 realizou (i) auditoria forense completa de `auditoria-32-20261212/slow-psos.csv` e dos logs das 8 sessões de validação 3.2, (ii) replay cronológico offline rigorosamente causal separando treino 3.1 e validação 3.2 com análise de sensibilidade, e (iii) implementação de 3 commits lógicos, independentemente reversíveis, em `crates/larp-gpu`:

| Commit | Escopo | Estado Padrão | Evidência Offline Medida / Simulada | Recomendação |
|---|---|---|---|---|
| **C1** `c4f33e6` | `pipeline/created.rs`: leitura em streaming (`1 MiB BufReader`), hashing em lote paralelo, `Rc<Stream>` + `Weak<GraphicsState>` internado com `OnceCell` para `described()`, `StoredShader::Shared` | **Ativo (padrão)** | **Medido em release AB/BA (10 pares, `s32_catalog`)**: `S32 SELECT` **2,57× mais rápido** (`818,85 -> 319,11 ms`/chamada, `-61,03%`), tempo total **2,30× mais rápido** (`17,86 -> 7,75 s`, `-56,58%`), **-180,98 MiB** de Peak Working Set (`506,83 -> 325,85 MiB`, `-35,71%`) e **-154,54 MiB** de Peak Commit (`-27,85%`), com **21/21 hashes exatos** | **Integrar provisoriamente (padrão ON)** |
| **C2** `3338bf8` | `pipeline/make.rs`, `host.rs`, `draw.rs`, `manifest.rs`: contenção de panic `make_with` (Vodka 0.7.0), anti-inversão de prioridade `boost_maker` (Clancy, rollback `LARP_S02_BOOST_MAKER=0`) e `BindTrace` opt-in (`LARP_PSO_BIND_TRACE_US`) | `make_with` + `boost_maker` **ON**; `BindTrace` **OFF** | Inversão de prioridade comprovada nos logs 3.2 em **6 de 8 sessões** (`R1` `1.912,5 ms`, `I` `478,3 + 453,9 ms`, `UI2` `360,8 ms`, `UIW` `244,9 + 224,3 ms`, `UI1` `76,0 ms`); `BindTrace` com 0 overhead quando desligado; 0 alteração de identidade de blobs | **Integrar provisoriamente (`boost_maker` ON com kill-switch; `BindTrace` OFF)** |
| **C3** `61a3278` | `pipeline/make/prewarm.rs`, `make.rs`, `resident.rs`, `manifest.rs`: fila pré-mundo não bloqueante e warm-blob-only por atraso esperado (`LARP_S02_PREWARM`) | **Opt-in (OFF por padrão)** | **Simulação causal offline** (não equivale a execução real de driver/FPS): no Modo B1 (`B->UI1->UI2->UIW->U->I`), reduz união bloqueada de `21,86 s` (`C1 FRONTIER 640`) para `16,22 s` (`PW-6w`, **35,0% vs 12,5%**), pico de `9.280 -> 3.642 ms`, **0,0 s** de espera no menu, **0 MiB** extra em RAM e **0,0 s** de interferência em mundo; sensibilidade sob clique rápido (`30 s`) dá **0,0% de regressão** | **Manter opt-in (OFF por padrão) até A/B real na Frente 06; recomendar ablação `FRONTIER=0` na Frente 06** |

> **Nota de rigor metodológico**: nenhum número de simulação offline é tratado como ganho comprovado de FPS médio ou tempo de driver. Os ganhos medidos nesta frente referem-se estritamente ao benchmark CPU+RAM real de catálogo (`s32_catalog`, Commit 1) e a provas funcionais/invariantes de código; ganhos de frame time em deslocamento urbano e `LARP_S02_PREWARM` dependem de validação A/B em partida real na Frente 06.

---

## 2. Auditoria Forense de `slow-psos.csv` e dos Controles 3.2

### 2.1 Verificação das chaves, receitas e momento da captura

A inspeção de `auditoria-32-20261212/extra.py`, `parse.py`, `slow-psos.csv` e do catálogo real `created-pipelines.bin` (88.588 registros, 19.060 contêineres de shaders, extraído em `data/catalog_seed_88588.tsv` a partir da cópia somente leitura em `C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines`) responde às perguntas centrais da auditoria:

1. **A comparação de chaves em `extra.py` estava correta** — não houve erro de versão, formato ou prefixo. O script comparou `(base, is_quad)` contra `resident.s3` e `inicial.txt`, ambos usando a chave exata `Listed::key()` de 32 hex.
2. **100% (34/34) das chaves únicas lentas já existiam em `created-pipelines.bin` antes da primeira sessão 3.2.** Todas as 34 são pipelines de mesh (33 `mesh + pixel`, 1 `mesh`-only).
3. **Zero rejeições de blob** (`rejected=0` em todas as 9.726 linhas `S3 create` dos 8 logs de 3.2) e **zero misses de chave já conhecida** (`base_KNOWN = 0`, `quad_EXACT_KNOWN = 0`).
4. **Anatomia das 57 linhas de `slow-psos.csv` e dos 42,88 s de união bloqueada nos blocos primários das 8 sessões**:
   - `base_UNSEEN`: 83 criações sob demanda, soma `32,03 s` — pipelines nunca desenhados na semente 3.1 nem incluídos em `resident.s3`.
   - `quad_BASE_KNOWN`: 17 criações sob demanda, soma `5,26 s` — a variante base **já estava** em `resident.s3` (11 linhas lentas), `inicial.txt` (6) ou `SEED/drawn` (8), mas a máscara quad (`quad=1`) não havia sido vista.
   - `quad_BASE_UNSEEN`: 29 criações sob demanda, soma `6,37 s`.
   - Overhead de CPU para tradução DXIL de pixel quad sob demanda (`us - cold_us - cached_us`): **p90 = 92,4 ms, máx = 104,0 ms**, mesmo com cache do driver quente. Em **10 de 14 pares `base -> quad`**, ambos foram solicitados no **mesmo frame (`d_frames = 0`, `d_wall = 0,1 ms`)**, inviabilizando pré-compilação reativa assíncrona no primeiro uso da base.

### 2.2 Auditoria das quatro chaves recorrentes (episódios de 7,21 s em R1 e 9,28 s em B)

As quatro chaves recorrentes (`6d148da2...`, `008852d0...`, `b07acae5...`, `81f046d3...`) pertencem todas a `graphics_depth`, `rts=6`, `mesh + pixel`, `ts=c9790e9c`, nos shapes ativos de G-buffer `5fa4ae` (`known=203/1288 = 15,8%`) e `f89bea` (`known=195/1313 = 14,9%`), com contêineres muito grandes (**31,7–44,5 KB**, percentis p91–p98+ dos `mesh+pixel` não vistos) e `sibs=2` (nenhum irmão conhecido):

| Controle / Sessão | Estado do Cache | Soma das 4 Criações | Soma das Esperas | **União Crítica (Wall)** | Frame Máx. | Observação |
|---|---|---:|---:|---:|---:|---|
| **R1** (`a1f94ef`) | Driver frio, sem blob app | `8,864 s` | `11,026 s` (5 esperas) | **`7,197 s`** | `7.212 ms` | Sobreposição concorrente de `008852d0` e `b07acae5`; `b07acae5` sofreu inversão de prioridade (`1.912,5 ms` `here=false`) |
| **B** (`0175fa2`) | Driver frio (exe em path distinto → DXCache separado), sem blob app | `9,259 s` | `9,259 s` | **`9,259 s`** | `9.280 ms` | Execução estritamente serial das 4 chaves; união crítica coincide com o frame de 9,28 s |
| **R2 / UI1 / UIW / I** | Driver quente, sem blob app | `18–76 ms` cada | — | `< 0,2 s` | — | Cache do driver elimina quase todo o custo frio |
| **UI2** | Blob app quente (salvo na UI1) | `25–37 ms` no boot | `0 ms` em jogo | **`0,000 s`** | — | Carregado antecipadamente no boot via blob persistido |

### 2.3 Separação dos mecanismos: `FRONTIER 640`, `REFILL`, `PIN_CACHE`, Inversão de Prioridade e 20 pausas `>500 ms`

1. **`FRONTIER 640` teve 0% de acerto na validação 3.2 (0/45 criações sob demanda e 0/98 esperas `S3 wait`) por duas causas cumulativas**:
   - **Seleção saturada**: `frontier.rs:79` exige `g.known * 32 < g.total` (`< 3,125%`), banindo todos os shapes ativos de G-buffer (`14,9%–15,8%` conhecidos) e ordenando por chave hexadecimal. Embora tenha acertado **21/52** na fase anterior 3.1 (`pso-52.csv`, quando esses shapes `rts=1` ainda não haviam sido desenhados), após a 3.1 incorporá-los à semente, `FRONTIER 640` passou a escolher `607/640` pipelines `rts=1` nunca usados em 3.2.
   - **Cronômetro mal posicionado**: `frontier::begin(t)` dispara o limite de `60 s` *antes* da fila obrigatória (`84 s` em R1, `120 s` em B). Assim, em partidas frias **640/640 foram descartados**, enquanto em partidas quentes (`UIW`, `U`, `I`) **640/640 foram compilados e mantidos residentes em RAM**, somando **`+27,8 s`** de hold de boot na cadeia B1 e **640 PSOs extras em RAM** com **0,0% de redução de espera** frente a `FRONTIER=0`.
2. **`REFILL` (`room=56 charged=56 promoted=56 new_objects=0`)**: todas as 34 entradas de alta pontuação de `inicial.txt` fora do plano eram **compute pipelines**, já totalmente cobertos por `LARP_S3_COMPUTE=1` — por isso `new_objects=0` é comportamento esperado e não um bug de gráfico.
3. **`PIN_CACHE`**: vive em `list/thin.rs:259` (cache de pin de recursos COM na gravação de command lists); completamente ortogonal aos PSOs, preservado intacto (hash verificado em `evidence/verified.json`).
4. **Inversão de prioridade comprovada nos logs 3.2**: em **6 das 8 sessões**, threads de desenho bloquearam em `here=false` sem nenhuma thread do título compilando, aguardando workers rodando em `THREAD_PRIORITY_BELOW_NORMAL` + EcoQoS: `R1` `1.912,5 ms` (`b07acae5`), `I` `478,3 + 453,9 ms` (`dd8dc53e`), `UI2` `360,8 ms` (`51f223fe`), `UIW` `244,9 + 224,3 ms` (`4d2dd7d2`), `UI1` `76,0 ms` (`6d148da2`).
5. **20 pausas `>500 ms`**: todas coincidiram temporalmente com `S3 wait` / criação de PSO, mas causalidade não é uniforme — há sobreposição de compilações concorrentes, espera de cache frio do driver, tradução de variante quad e inversão de prioridade de worker em segundo plano. Além disso, em sessões quentes, pausas residuais podem incluir stalls de I/O, driver ou shaders fora do catálogo estático.

---

## 3. Replay Cronológico Offline (Treino 3.1 vs Validação 3.2)

- **Disciplina causal**: para cada sessão `n`, o seletor vê exclusivamente `created-pipelines.bin`, `resident.s3`, `drawn-pipelines.txt`, `quad-pipelines.txt` e o `warm-manifest` acumulados **antes** de `n`. Nenhuma chave futura é usada e nenhuma das 4 chaves recorrentes é codificada no algoritmo.
- **Calibração empírica de tempo frio por tamanho de contêiner** (extraída de R1+B): `<10 KB: 141 ms`, `10–20 KB: 330 ms`, `20–30 KB: 1.198 ms`, `30–40 KB: 1.431 ms`, `40–50 KB: 2.666 ms` (~19× de amplitude), motivando o escore inteiro de atraso esperado `score = (known * total_bytes^2) / total` para `mesh+pixel` em shapes ativos (`known >= 10`), 1 representante por programa.
- **Comparação entre estratégias (simulação offline — `evidence/eval_preworld_chain.json`)**:

| Cenário (Modo B1: `B -> UI1 -> UI2 -> UIW -> U -> I`) | União Bloqueada | Redução | Máx. Pausa | Hold Extra | Blobs Aquecidos | RAM Extra | Interf. em Mundo |
|---|---:|---:|---:|---:|---:|---:|---:|
| `C0: FRONTIER=0` (ablação) | `21,86 / 24,96 s` | `12,5%` | `9.280 ms` | `0,0 s` | `0` | `0` | `0,0 s` |
| `C1: Controle 3.2 FRONTIER=640 (60 s)` | `21,86 / 24,96 s` | `12,5%` | `9.280 ms` | **`+27,8 s`** | `640` | **`640 PSOs`** | `0,0 s` |
| `PW-4w: LARP_S02_PREWARM (4w, pré-mundo)` | `18,23 / 24,96 s` | `27,0%` | `5.658 ms` | `0,0 s` | `645` | `0` | `0,0 s` |
| **`PW-6w: LARP_S02_PREWARM (6w, pré-mundo)`** | **`16,22 / 24,96 s`** | **`35,0%`** | **`3.642 ms`** | **`0,0 s`** | `646` | **`0`** | **`0,0 s`** |
| `FULL-6w` (bloqueante no boot, descartado) | `12,71 / 24,96 s` | `49,1%` | `1.803 ms` | **`+186,7 s`** | `650` | `0` | `0,0 s` |

- **Modo B2 (`R1 -> R2`)**: `C0` e `C1` = `17,39 / 17,91 s` (`2,9%`, `C1` com `+2,2 s` hold e `83` PSOs em RAM) vs `PW-6w` = **`14,29 / 17,91 s` (`20,2%`, máx `4.114 ms`, `0,0 s` hold, `0` RAM)**.
- **Modo A (8 sessões frias independentes)**: `C0` e `C1` = `42,88 / 42,88 s` (`0,0%`) vs `PW-6w` = **`34,08 / 42,88 s` (`20,5%`, máx `4.114 ms`, `0,0 s` hold, `0` RAM)**.
- **Treino 3.1 (`pso-52.csv`, `evidence/sensitivity.json`)**: `C1 FRONTIER 640` acertou `21/52` (antes de saturar esses shapes `rts=1`), enquanto `M1B_PREWARM_640` acertou `2/52` (`-2,90 s` em duas chaves >1,2 s). Isso confirma que `FRONTIER` e `PREWARM` atuam em regimes complementares e que `PREWARM` deve permanecer **opt-in** até ablação real na Frente 06.
- **Análise de sensibilidade (`evidence/sensitivity.json`)**:
  - Blob conservador (`65 ms` vs `30 ms`): praticamente invariante — Modo A `20,1%`, B1 `34,8%`, B2 `20,0%`.
  - Compilação fria `1,5×` mais lenta: Modo A `8,6%`, B1 `27,0%`, B2 `2,9%` (0 regressão).
  - Clique rápido em `30 s` no menu: Modo A `0,0%`, B1 `12,4%`, B2 `2,9%` (**0,0% de regressão**, acumulando blobs silenciosamente entre partidas via `warm-manifest`).

---

## 4. Benchmark Real AB/BA de Catálogo (Commit 1 — `created.rs`)

Medição real em release (`s32_catalog` sobre o catálogo real de 88.579 registros / 19.050 contêineres, 18 chamadas `S32 SELECT` por execução, prioridade `Idle`, afinidade `5`, `--test-threads=1`), comparando **A = controle `ed6e329`** (`01-cpu-r2`, somente leitura) contra **B = candidato `61a3278`** (`sant/02-base`), em 3 pares de calibração A/A + 10 pares alternados AB/BA de tempo + 3 pares AB/BA de memória via `psapi.dll!GetProcessMemoryInfo` (`evidence/catalog-abba.csv`, `evidence/catalog-peak-mem.json`, `evidence/catalog-abba-summary.json`):

| Métrica | Controle A (`ed6e329`) Mediana [IQR] | Candidato B (`61a3278`) Mediana [IQR] | Delta / Speedup | Ruído A/A |
|---|---:|---:|---:|---:|
| Tempo total `s32_catalog` (ms) | `17.857,99` [`425,84`] | `7.754,75` [`1.179,53`] | **`-10.103,24 ms` (`-56,58%`, `2,30×`)** | `-3,47% .. +5,22%` |
| Soma 18× `S32 SELECT` (ms) | `14.739,29` [`51,84`] | `5.744,02` [`14,70`] | **`-8.995,27 ms` (`-61,03%`, `2,57×`)** | **`-0,27% .. +0,30%`** |
| Média por `S32 SELECT` (ms) | `818,85` [`2,88`] | `319,11` [`0,82`] | **`-499,74 ms` (`-61,03%`, `2,57×`)** | — |
| **Peak Working Set** (MiB) | `506,83` [`0,06`] | `325,85` [`0,10`] | **`-180,98 MiB` (`-35,71%`)** | — |
| **Peak Commit** (MiB) | `554,92` [`0,02`] | `400,38` [`0,90`] | **`-154,54 MiB` (`-27,85%`)** | — |
| Igualdade de saída (`selected-*.txt`) | 21/21 | 21/21 | **100% SHA-256 idêntico** | — |

---

## 5. Referências Vodka 0.7.0 / Clancy e Alternativas Descartadas

- **Vodka 0.7.0**: portados `read_records` em streaming + `Rc<Stream>`/`Weak<GraphicsState>` + `StoredShader::Shared` (Commit 1) e contenção de panic `make_with` (Commit 2). `PREBIND` **não** foi portado antes de medir primeiro bind em partida real (seguindo `parecer-32-20261212/PARECER.md` 2B); foi portado `BindTrace` opt-in (`LARP_PSO_BIND_TRACE_US`) primeiro.
- **Clancy**: adaptado `boost_maker` (elevação pontual de worker bloqueando draw + remoção de EcoQoS, restauração em `after_made` e kill-switch `LARP_S02_BOOST_MAKER=0`).
- **Alternativas avaliadas e descartadas**:
  1. *Correção de `REFILL` para `inicial.txt`*: descartada após provar que os 34 candidatos não-plano eram compute já cobertos por `LARP_S3_COMPUTE=1`.
  2. *Pré-aquecimento reativo assíncrono de quad no 1º uso da base*: descartada após provar que 10/14 pares `base -> quad` ocorrem no mesmo frame (`d_frames=0`), além de risco de contenção de tradutores em mundo.
  3. *Compilação bloqueante de 640 shaders pesados no boot (`FULL-6w`)*: descartada por impor `+186 s` de hold no boot frio.
  4. *Fixação manual das 4 chaves recorrentes*: proibida pelo plano e descartada em favor de critério causal geral.

---

## 6. Commits, Flags, Rollback e Integridade

- **Cadeia cumulativa em `sant/02-base`**:
  1. `c4f33e6acfa157337e885f1d2c84e0be17bd94e4` — `pipeline/created: stream catalog reads, intern graphics streams, and share stored shaders`
  2. `3338bf8911c881169ba5714a39f49bd47d69ed00` — `pipeline/make: contain worker panics, boost waited-on makers, and add opt-in first-bind trace`
  3. `61a3278f05c58593989ca51dc06f119d8e2204ea` — `pipeline/make: add opt-in expected-delay pre-world warm-blob queue (LARP_S02_PREWARM)`
- **Flags de controle (todas em `manifest::RUNTIME_ONLY`, zero invalidação de cache/blobs)**:
  - `LARP_S02_BOOST_MAKER=0` — desativa imediatamente o boost de worker sob espera (padrão `1`).
  - `LARP_PSO_BIND_TRACE_US=<us>` — ativa telemetria de primeiro bind (padrão desligado).
  - `LARP_S02_PREWARM=preworld` (ou inteiro `1..1024`) — ativa a fila pré-mundo warm-blob-only (padrão `0`/desligado).
- **Prova de rollback (`evidence/rollback.json`, `patches/*.patch`)**: reversão automática passo a passo em índice Git privado comprovou igualdade exata de árvores de `61a3278 -> ed6e329 (e4fc8159...) -> 0175fa2 (db53b8fe...)` e reaplicação exata até `61a3278 (16eddd9c...)`.
- **Testes automatizados**: `408/408` Frente 02 + `8/8` `blobs` + `1.116/1.116` regressão R2 herdada + `s32_pin_replay` + `2× s32_catalog` (21/21 hashes) + `4× s32_mesh_host_path` = **0 falhas**.

---

## 7. Pendências para Frentes Posteriores (Sem Abrir Frente 03)

1. **Validação A/B em partida real (Frente 06)**:
   - Medir `sant/02-base` padrão (C1+C2) vs `ed6e329` e `0175fa2` em boot frio/quente e deslocamento urbano (tempo de startup, peak RAM, p99/p99.9 e pausas >100/>500 ms com `boost_maker` ON vs `LARP_S02_BOOST_MAKER=0`).
   - Testar ablação `LARP_S32_FRONTIER=0` (para confirmar eliminação do `+27,8 s` de boot quente e 640 PSOs desperdiçados) e ablação `LARP_S02_PREWARM=preworld` (com `FRONTIER=0`) em sessão fria + quente.
   - Coletar telemetria de primeiro bind com `LARP_PSO_BIND_TRACE_US=20000` em uma sessão diagnóstica dedicada para decidir, com evidência real de driver, se `PREBIND` (Vodka 0.7.0) traz benefício ou não na Frente 06/futura rodada.
2. **Flake pré-existente observado em teste não alterado**: `pipeline::blobs::tests::flush_waits_for_writes_on_every_shard` (em `blobs.rs`, fora do diff da Frente 02) apresentou 1 falha transitória de `ERROR_DIR_NOT_EMPTY` (`code 145`) na limpeza de diretório temporário no Windows durante repetição consecutiva; passou em passada isolada (`8/8 ok`). Mantido fora de edição para preservar escopo mínimo da Frente 02.
