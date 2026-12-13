# Sant-VI · Frente 02 · Checkpoint de Entrega

- **Status**: **Concluída (engenharia offline) — Encaminhada para auditoria da coordenação**
- **Data**: `2026-12-13`
- **Área de trabalho**: `S:/Sant-VI-dev/engenharia/02-pso`
- **Branch**: `sant/02-base`
- **HEAD**: `61a3278f05c58593989ca51dc06f119d8e2204ea`
- **Tree**: `16eddd9c00ee37fffe43e24751266e121fa492ae`
- **Base de entrada (`sant/01-base` / `01-cpu-r2`)**: `ed6e32966383067ad6b8753065082a1a40dc76cf` (`e4fc81593fdb9236e58c235c6fd9900c891f9195`) — intocada (`284/284` SHA-256 verificados)
- **Controle imutável (`baseline-0175fa2`)**: `0175fa27aa00da84991a54cf769c4db64be707a0` (`db53b8fe28f923718b2b059567ffb86a0123dddf`) — intocado (`01-cpu` `330/330` verificados)
- **Binário release**: `bin/61a3278/vodka.exe` — SHA-256 `63e91b344f50def46adef45b2fe3687090ac70d244739efa54e2e19742e50d04` (`VODKA_BUILD_ID=sant-02-61a3278f05c58593989ca51dc06f119d8e2204ea`)

## Commits Entregues (sobre `ed6e329`)

1. `c4f33e6acfa157337e885f1d2c84e0be17bd94e4` — `pipeline/created: stream catalog reads, intern graphics streams, and share stored shaders` (**ON por padrão**)
2. `3338bf8911c881169ba5714a39f49bd47d69ed00` — `pipeline/make: contain worker panics, boost waited-on makers, and add opt-in first-bind trace` (`make_with` + `boost_maker` **ON**, kill-switch `LARP_S02_BOOST_MAKER=0`; `LARP_PSO_BIND_TRACE_US` **OFF**)
3. `61a3278f05c58593989ca51dc06f119d8e2204ea` — `pipeline/make: add opt-in expected-delay pre-world warm-blob queue (LARP_S02_PREWARM)` (**OFF por padrão**)

## Resumo de Evidências

- **Benchmark real release AB/BA (`s32_catalog`, 10 pares + 3 A/A + 3 pares de memória OS)**:
  - `S32 SELECT` (18 chamadas): `14.739,29 -> 5.744,02 ms` (**2,57×**, `-61,03%`, ruído A/A `< 0,3%`).
  - Tempo total `s32_catalog`: `17.857,99 -> 7.754,75 ms` (**2,30×**, `-56,58%`).
  - Peak Working Set: `506,83 -> 325,85 MiB` (**-180,98 MiB**, `-35,71%`).
  - Peak Commit: `554,92 -> 400,38 MiB` (**-154,54 MiB**, `-27,85%`).
  - Saída `selected-*.txt`: **21/21 SHA-256 idênticos**.
- **Replay cronológico offline causal (validação 3.2 + sensibilidade + treino 3.1)**:
  - `FRONTIER 640`: `0/45` acertos de criação e `0/98` de espera na validação 3.2 (após saturar os shapes `rts=1` da 3.1), com `+27,8 s` de hold quente e `640` PSOs extras em RAM na cadeia B1.
  - `LARP_S02_PREWARM=preworld` (`PW-6w` simulado): reduz união bloqueada na cadeia B1 de `21,86 s` para `16,22 s` (`35,0% vs 12,5%`), pico `9.280 -> 3.642 ms`, `0,0 s` hold de menu, `0` RAM extra, `0,0 s` interferência em mundo, e `0,0%` regressão sob clique rápido em `30 s`.
- **Suíte automatizada (`checks.ps1`)**: 28 logs verificados em `verify.py` (`0` falhas; 408 Frente 02 + 8 `blobs` + 1.116 regressão R2 herdada + `pins` + `2× catalog` + `4× mesh`).
- **Rollback (`evidence/rollback.json`)**: provado exato até `ed6e329` e até `0175fa2` e de volta a `61a3278`.
- **Manifesto de integridade**: `SHA256SUMS.txt` gerado e validado por `manifest.py --check`.

## Próximo Passo

- Aguardar auditoria da coordenação na thread `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070`. **Não abrir a Frente 03.**
