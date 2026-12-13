# Sant-VI · Frente 02 R2 · Suíte de Verificação, Replay, Benchmark e Bancada (`02-pso-r2`)

Esta suíte valida integralmente a **revisão R2 da Frente 02** em `S:/Sant-VI-dev/engenharia/02-pso-r2`, preservando intocados `02-pso` (`61a3278`, 255 arquivos), `01-cpu-r2` (`ed6e329`, 284 arquivos), `01-cpu` (`16f9076`, 330 arquivos), `baseline-0175fa2` (`0175fa2`) e `auditoria-02`. Nenhum arquivo foi gravado em `C:` ou `D:`, nenhum jogo ou save foi aberto e nenhum perfil foi alterado.

## 1. Comandos Reprodutíveis

```powershell
# Reexecutar toda a verificação R2 sem recompilar:
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso-r2\run.ps1

# Recompilar do zero (runner release + vodka.exe) e verificar tudo:
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso-r2\run.ps1 -Rebuild

# Matriz de 30 logs de testes (Frente 02 R2 + regressão R2 + renomeação anti-reuso + equivalência):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso-r2\checks.ps1

# Benchmark AB/BA separado (leitura + seleção única 640 + s32_catalog + GetProcessMemoryInfo + 10x single-startup):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso-r2\bench_catalog.ps1

# Replay corrigido (overrun real, calibração prospectiva 3.1 vs retrospectiva 3.2, 4 políticas, equivalência 640/640):
python -B S:\Sant-VI-dev\engenharia\02-pso-r2\scripts\replay_r2.py

# Bancada D3D12 offline descartável das 34 receitas históricas adicionadas por investigacao-30/resident-34.s3 (somente janela autorizada):
powershell -NoProfile -ExecutionPolicy Bypass -File S:\Sant-VI-dev\engenharia\02-pso-r2\scripts\run_bench34.ps1 -TimeoutSec 180

# Verificação completa de controles, rollback privado e 30 logs:
python -B S:\Sant-VI-dev\engenharia\02-pso-r2\verify.py

# Validação de integridade do manifesto SHA-256:
python -B S:\Sant-VI-dev\engenharia\02-pso-r2\manifest.py --check
```

## 2. Matriz de Testes Executados (`checks.ps1` — 30 logs, 0 falhas)

| Grupo | Combinações | Testes / Execução | Resultado | Evidência |
|---|---:|---:|---|---|
| Frente 02 R2 (`s02_`, `pipeline::created::`, `manifest::`, `make::*`, `host::`) | 8 (`BOOST=0/1 × PREWARM=0/preworld × TRACE=0/20000`) | 55 por combinação | **440/440 ok** | `logs/checks-f02-*.log` |
| `pipeline::blobs::` (inalterado, passada única) | 1 | 8 | **8/8 ok** | `logs/checks-blobs.log` |
| Regressão funcional herdada R2 | 12 (`SLOT_BITS=0/1 × VIEW_STRIPES=0/1/fold64 × FEED=0/1`) | 93 por combinação | **1.116/1.116 ok** | `logs/checks-r2-*.log` |
| `s32_pin_replay` (`--ignored`) | 1 | 1 | **1/1 ok** | `logs/checks-pins.log` |
| `s32_catalog` padrão + renomeação prévia `first-selected-*.txt` + `s32_catalog` com flags F02 | 2 | 1 + 21 hashes frescos por passada | **2/2 ok + 42/42 hashes exatos** | `logs/checks-catalog-*.log` |
| `s02_catalog_startup_and_prewarm_equiv` em `offline-plan` (88.579) e `seed32` (88.588) | 2 | 1 por catálogo + exportação TSV | **2/2 ok (640/640 exatos, cull=0, bake=0)** | `logs/checks-startup-*.log`, `evidence/rust-prewarm-*.tsv` |
| `s32_mesh_host_path` (`--ignored`, `UMAD=0/1 × ISSUE=0/1`) | 4 | 1 por combinação | **4/4 ok** | `logs/checks-mesh-*.log` |

### Novos testes determinísticos adicionados em R2 (resolução dos Achados #1 e #4)
1. `s02_boost_maker_default_off_and_explicit_opt_in`: garante `LARP_S02_BOOST_MAKER` desligado por padrão (`None`/`""`/`"0"`/`"off"`/`"invalid"` → `false`; `"1"`/`"on"`/`"true"`/`"yes"` → `true`).
2. `s02_boost_maker_suspended_raise_races_finish_and_restores_before_next_task`: reproduz deterministicamente com barreira `Condvar` a corrida exata apontada pela coordenação (`boost_maker_in` suspenso dentro de `raise()` segurando `PRIORITY_LOCKS[1]` enquanto o worker executa `finish_making_in`), provando que o worker bloqueia até o término de `raise()`, observa `boosted=true`, zera `maker`, limpa `boosted=false` e executa `restore()` antes da próxima tarefa.
3. `s02_boost_maker_partial_api_failure_still_schedules_restore`: garante que falha parcial das APIs Win32 (`eco_ok=true && prio_ok=false` ou vice-versa) ainda agenda restauração completa.
4. `s02_boost_maker_ignores_finished_or_reassigned_maker`: valida idempotência, ignorância pós-término e proteção contra reatribuição de `maker`.
5. `s02_prewarm_and_frontier_are_mutually_exclusive`: comprova que `effective_frontier_cap(frontier, prewarm)` retorna `0` sempre que `prewarm > 0` e preserva `frontier` integralmente quando `prewarm == 0`.
6. `s02_catalog_startup_and_prewarm_equiv` (`#[ignore]`): mede isoladamente `read_us`, `keys_us`, `frontier_640_us`, `prewarm_640_us` e exporta as 640 chaves ordenadas + escore inteiro + contagem `cull`/`bake` em `offline-plan` e `seed32`.

## 3. Verificação de Integridade, Controles e Rollback (`verify.py`)
- Controles verificados intocados: `baseline-0175fa2` (`0175fa2`), `01-cpu` (330/330 arquivos), `01-cpu-r2` (284/284 arquivos, `ed6e329`), `02-pso` (255/255 arquivos, `61a3278`, tree `16eddd9c`, manifesto `4b74ea76...`).
- Commit 1 (`f7ef65a`) verificado com árvore idêntica ao `c4f33e6` aceito pela coordenação (`e7d8195aee9dc3205551769d46fe49dcbd454713`).
- `e45eed7` e `16f9076` verificados ausentes na ancestralidade de `HEAD`.
- Rollback provado em índice Git privado (`evidence/rollback.json`): `56af841 -> 5d95721 -> f7ef65a -> ed6e329 (e4fc8159...) -> 2a56c7d -> 0175fa2 (db53b8fe...) -> 56af841 (b54a4eaa...)`.
- Binário `bin/56af841/vodka.exe`: `VODKA_BUILD_ID=sant-02-r2-56af84187a818d7c148da0d73bf6ad839ad669a9`, zero tokens de laboratório, 177/177 `shader-replace` e `resident.s3` idênticos ao controle `0175fa2`.
