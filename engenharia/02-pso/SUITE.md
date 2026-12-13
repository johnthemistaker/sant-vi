# Sant-VI · Frente 02 · Suíte de Verificação, Replay e Benchmark (`02-pso`)

Esta suíte cobre integralmente a engenharia offline da **Frente 02 — Pipelines e estabilidade dos frametimes** na área isolada `S:/Sant-VI-dev/engenharia/02-pso`, preservando intactos os controles `01-cpu-r2`, `01-cpu` e `baseline-0175fa2`, mantendo `C:` estritamente somente leitura e sem abrir jogo, Vereda ou workloads de GPU.

## 1. Ambiente e Regras de Execução

- **Ambiente verificado (`logs/tools.log`)**: AMD Ryzen 5 8400F (6C/12T), 32 GiB RAM, RTX 5060 Ti 8 GB, driver de referência 621.40, `rustc 1.98.1`, `Python 3.12.10`, `git 2.55.0`.
- **Isolamento de recursos (`env.ps1`)**:
  - Prioridade `Idle` e afinidade de CPU `5` (2 núcleos lógicos);
  - `CARGO_BUILD_JOBS=1`, `RAYON_NUM_THREADS=1`, `NUM_JOBS=1`;
  - `CARGO_TARGET_DIR=S:/Sant-VI-dev/engenharia/02-pso/target`, `TMP=TEMP=S:/Sant-VI-dev/engenharia/02-pso/temp`;
  - `LARP_NVPROFILE_READONLY=1`, `VODKA_BUILD_ID=sant-02-<HEAD>`;
  - Verificação obrigatória de fila compartilhada (`Assert-FreeQueue` em `C:/ReC-relatorios/_work/orq`) antes de cada etapa.

## 2. Comandos Reprodutíveis

```powershell
# Reexecutar toda a verificação sem recompilar (testes + AB/BA + replay + rollback + manifesto):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso\run.ps1

# Recompilar do zero (runner de testes release + vodka.exe) e verificar tudo:
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso\run.ps1 -Rebuild

# Executar apenas a matriz de testes (Frente 02 + regressão R2 herdada + catálogos/mesh/pins):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso\checks.ps1

# Executar apenas o benchmark AB/BA de catálogo (ed6e329 vs sant/02-base):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso\bench_catalog.ps1

# Verificar integridade completa, controles intocados e prova de rollback:
python -B S:\Sant-VI-dev\engenharia\02-pso\verify.py

# Validar todos os SHA-256 da entrega:
python -B S:\Sant-VI-dev\engenharia\02-pso\manifest.py --check
```

## 3. Matriz de Testes Executados (`checks.ps1`)

| Grupo | Combinações | Testes / Execução | Resultado | Evidência |
|---|---:|---:|---|---|
| Frente 02 Pipeline (`s02_`, `pipeline::created::`, `pipeline::manifest::`, `pipeline::make::*`, `pipeline::host::`) | 8 (`BOOST_MAKER=1/0 × PREWARM=0/preworld × BIND_TRACE=0/20000`) | 51 por combinação | **408/408 ok** | `logs/checks-f02-*.log` |
| `pipeline::blobs::` (inalterado, passada única) | 1 | 8 | **8/8 ok** | `logs/checks-blobs.log` |
| Regressão funcional herdada R2 (`s01_`, `s31_`, `s32_`, `descriptor::`, `list::thin::`, `heapfeed::`, `host::`, `watch::`, `heaps::`, `overlay::`, `tablefill::`) | 12 (`SLOT_BITS=0/1 × VIEW_STRIPES=0/1/fold64 × FEED=0/1`) | 93 por combinação | **1.116/1.116 ok** | `logs/checks-r2-*.log` |
| `s32_pin_replay` (`--ignored`) | 1 | 1 | **1/1 ok** | `logs/checks-pins.log` |
| `s32_catalog` padrão (`--ignored`) + igualdade SHA-256 dos 21 `selected-*.txt` | 1 | 1 + 21 hashes | **1/1 ok + 21/21 exatos** | `logs/checks-catalog-default.log` |
| `s32_catalog` com flags F02 ativas (`BOOST=0`, `PREWARM=preworld`, `TRACE=20000`) | 1 | 1 + 21 hashes | **1/1 ok + 21/21 exatos** | `logs/checks-catalog-f02flags.log` |
| `s32_mesh_host_path` (`--ignored`, `UMAD=0/1 × ISSUE=0/1`) | 4 | 1 por combinação | **4/4 ok** | `logs/checks-mesh-*.log` |

### Novos testes unitários da Frente 02 (cobertura de falhas, concorrência e invariantes)

1. `pipeline::created::replay_tests::*` e `stream_tests::*` (Commit 1, portados/adaptados do Vodka 0.7.0): leitura em streaming (`1 MiB BufReader`), registros que cruzam fronteiras de buffer, truncamento/corrupção em header/length/body/subobject, erro de leitura descartando parciais, ordenação determinística de batches paralelos e deduplicação de `Rc<Stream>`/`Weak<GraphicsState>`.
2. `pipeline::make::tests::s02_make_with_panic_publishes_terminal_none_and_wakes_waiter` (Commit 2): contenção de panic em tradução/compilação, publicação de `None` terminal sem deadlock de threads aguardando e reset de estado thread-local.
3. `pipeline::make::tests::s02_boost_maker_raises_active_worker_once_and_ignores_finished_or_reassigned` (Commit 2): elevação única de prioridade do worker ativo sob espera, idempotência sob múltiplos waiters e imunidade a corridas quando o worker já finalizou ou mudou de PSO.
4. `pipeline::host::tests::s02_bind_trace_disabled_by_default_and_classifies_concurrent_first` (Commit 2): `LARP_PSO_BIND_TRACE_US` desligado por padrão (zero overhead) e classificação determinística de primeiro bind concorrente.
5. `pipeline::make::prewarm::tests::s02_prewarm_default_off_and_clamped` (Commit 3): `LARP_S02_PREWARM` desligado por padrão, parsing seguro e teto `MAX_CAP=1024`.
6. `pipeline::make::prewarm::tests::s02_prewarm_expected_delay_ranking_and_guards` (Commit 3): ranking causal `(known * total_bytes^2) / total`, independência de ordem de entrada, exclusão de programas duplicados / não-`mesh+pixel` / shapes frios (`known < 10`), e guarda de admissão (`!world_active` e headroom `>= 4 GiB`).
7. `pipeline::make::tests::s02_prewarm_queue_accounting_promotion_and_cancellation` (Commit 3): isolamento de `WAITING`, não rebaixamento de `TIER_DRAWN`, promoção de `PREWARM_QUEUED -> REQUESTED`, cancelamento imediato na entrada do mundo (`clear_prewarm`) e saída limpa de burst workers.
8. `pipeline::manifest::tests::s02_runtime_only_vars_do_not_affect_blob_identity` (Commit 3): invariância de identidade de blobs/warm-manifest sob `LARP_PSO_BIND_TRACE_US`, `LARP_S02_BOOST_MAKER` e `LARP_S02_PREWARM`.

## 4. Scripts de Auditoria e Replay Cronológico Offline

- `scripts/audit_32.py`, `audit_32_deep.py`, `audit_stalls_exact.py`, `audit_full_pso_anatomy.py`, `catalog_anatomy.py`: auditoria completa dos 57 registros de `slow-psos.csv`, das 4 chaves recorrentes, das 20 pausas `>500 ms` e da anatomia do catálogo `created-pipelines.bin` (88.588 registros / 19.060 contêineres extraídos em `data/catalog_seed_88588.tsv`, mais 88.579 / 19.050 da base 3.1 em `data/catalog_31.tsv`).
- `scripts/replay_sim.py`, `scripts/eval_alternatives.py`, `scripts/eval_preworld_chain.py`, `scripts/sensitivity.py`: replay estritamente cronológico (informação causal anterior a cada decisão, treino 3.1 separado da validação 3.2, sem vazamento de chaves futuras, modos A independente e B encadeado, com análise de sensibilidade para custo de blob `30/65 ms`, tempo de compilação `1.0x/1.5x` e janela de clique rápido `30 s`).
- `bench_catalog.ps1` + `scripts/measure_peak_mem.ps1` + `scripts/summarize_catalog_bench.py`: benchmark real AB/BA + A/A em release (`s32_catalog` + `GetProcessMemoryInfo`).

## 5. Verificação de Integridade e Rollback (`verify.py`)

- Confirma controles intocados: `baseline-0175fa2` (todos os hashes de `BASELINE.json`), `01-cpu` (330 arquivos de `SHA256SUMS.txt`), `01-cpu-r2` (284 arquivos de `SHA256SUMS.txt` e HEAD `ed6e329`).
- Confirma ausência de `e45eed7` e `16f9076` na ancestralidade de `sant/02-base`.
- Confirma 177 arquivos de `shader-replace` e `resident.s3` idênticos a `baseline-0175fa2/controle-01.zip`.
- Confirma `VODKA_BUILD_ID=sant-02-61a3278f05c58593989ca51dc06f119d8e2204ea` embutido em `vodka.exe` e ausência de tokens de laboratório (`LARP_S01_FEED`, `LARP_S01_SLOT_BITS`, `fold64`, `S01R2 gap`, `S01 graphics gap`).
- Prova rollback reversível em índice Git privado (`evidence/rollback.json`): `HEAD (61a3278) -> 3338bf8 -> c4f33e6 -> ed6e329 (árvore exata e4fc8159...) -> 2a56c7d -> 0175fa2 (árvore exata db53b8fe...) -> HEAD (árvore exata 16eddd9c...)`.
