# Sant-VI · Frente 02 R2 · Checkpoint de Entrega

- **Status**: **Revisão R2 concluída (engenharia offline + bancada D3D12 diagnóstica na janela autorizada antes das 10h08) — Encaminhada para auditoria da coordenação**
- **Data / Hora**: `2026-12-13` (concluído antes das `09:00`, janela até `10:08`)
- **Área isolada R2**: `S:/Sant-VI-dev/engenharia/02-pso-r2`
- **Branch / HEAD**: `sant/02-base-r2` · `56af84187a818d7c148da0d73bf6ad839ad669a9`
- **Tree**: `b54a4eaa94cf799139cfedc96d911a052ee872e0`
- **Base aprovada de entrada (`01-cpu-r2`)**: `ed6e32966383067ad6b8753065082a1a40dc76cf` (`e4fc81593fdb9236e58c235c6fd9900c891f9195`) — **284/284 arquivos intocados**
- **Pesquisa R1 preservada (`02-pso`)**: `61a3278f05c58593989ca51dc06f119d8e2204ea` (`16eddd9c00ee37fffe43e24751266e121fa492ae`, `SHA256SUMS.txt` `4b74ea76...`) — **255/255 arquivos intocados**
- **Controle imutável (`baseline-0175fa2`)**: `0175fa27aa00da84991a54cf769c4db64be707a0` (`db53b8fe28f923718b2b059567ffb86a0123dddf`) e `01-cpu` (**330/330 arquivos intocados**)
- **Binário release**: `bin/56af841/vodka.exe` — SHA-256 `5dcfdff79d6b051320a5bee5bba2dc90147b099369aa7fa78711bf92ec4bd7f6` (`VODKA_BUILD_ID=sant-02-r2-56af84187a818d7c148da0d73bf6ad839ad669a9`)

## Commits Enxutos (sobre `ed6e329`)

1. `f7ef65a50bcac1b1906c44ec24ac2935c93cf848` (tree exata de `c4f33e6`) — `pipeline/created`: streaming + interning + `StoredShader::Shared` (**ON por padrão**)
2. `5d9572103d8403d590f2743ef93a7011eb8fa2d5` — `pipeline/make`: `make_with` (**ON por padrão**) + `boost_maker` sincronizado sob `PRIORITY_LOCKS` (**OFF por padrão**, 4 testes determinísticos) + `BindTrace` (**OFF por padrão**)
3. `56af84187a818d7c148da0d73bf6ad839ad669a9` — `pipeline/make`: `LARP_S02_PREWARM` (**OFF por padrão**, mutuamente exclusivo com `FRONTIER`, equivalência 640/640 validada)

## Evidências Principais

- **Benchmark real release AB/BA (`ed6e329` vs `56af841`, 10/10 vitórias em todas as métricas)**:
  - Seleção única `640`: `822,73 -> 319,26 ms` (**-61,20%**, `2,58×`).
  - Leitura + indexação (`wall - select_sum`): `3.096,02 -> 1.796,34 ms` (**-41,98%**, `1,72×`).
  - Soma 18× `S32 SELECT`: `14.772,88 -> 5.743,64 ms` (**-61,12%**, `2,57×`).
  - Peak WS: `506,94 -> 325,92 MiB` (**-181,02 MiB**, `-35,71%`); Peak Commit: `555,04 -> 400,10 MiB` (**-154,94 MiB**, `-27,92%`).
  - Breakdown isolado R2 (10 corridas cada): `read=168,8–169,4 ms`, `keys=529,6–532,2 ms`, `frontier(640)=321,0–322,4 ms`, `prewarm(640)=320,9–321,7 ms`, `cull=0`, `bake=0`.
- **Equivalência Rust × Replay**: **640/640** exatos em ordem, escore inteiro e float em `offline-plan` e `seed32` (`cull=0`, `bake=0`).
- **Replay corrigido (simulação offline, não driver/FPS)**:
  - Overrun real em voo contabilizado (`6` trabalhos, `274,3 ms` B1 / `2.696,9 ms` B2 sob Retro 3.2; `1.154,8 ms` B1 / `1.871,8 ms` B2 sob Prosp 3.1).
  - Diferencial vs C1 simulado (`21,86 s` B1 / `17,39 s` B2): `PW_EXCL_6w` = `-5,64 s (-25,8%)` B1 e `-3,10 s (-17,8%)` B2 sob Retro 3.2 (`11/11` e `9/9` pausas `>500 ms` mantidas); `-9,14 s (-41,8%)` B1 e `-3,10 s (-17,8%)` B2 sob Prosp 3.1.
- **Bancada D3D12 diagnóstica offline de `investigacao-30/resident-34.s3` (histórico exato, cache descartável S:)**:
  - Seleção: `3.960` entradas (`+34` sobre baseline: `19` base + `15` quad), `3.637/3.637` contêineres presentes, `57/57` `slow-psos.csv` (`4/4` críticas).
  - D3D12 real RTX 5060 Ti (delta de 34 entradas = 45 PSOs: 30 base + 15 quad): Pass 1 frio `18.881 ms` (`44/44` `>=20ms` `ready=true`, `0` rejeições, `46` blobs / `4,18 MiB`, 4 críticas `12.357,9 ms`) → Pass 2 quente `2.825 ms` (`0` cold compiles, `0` rejeições, manifest `45` entradas, 4 críticas `273,5 ms` = **45,2×**).
- **Suíte + Rollback + Manifesto**: `30/30` logs verificados (`0` falhas, 42/42 `selected-*.txt` com renomeação anti-reuso), rollback provado até `ed6e329` e `0175fa2` (`evidence/rollback.json`), `SHA256SUMS.txt` validado por `manifest.py --check`.

## Próximo Passo
- Aguardar auditoria da coordenação em `93c6d775-013c-4ce8-a2f0-e1ec0d6f5070`. **Frente 03 não aberta.**
