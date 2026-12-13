# Análise do estado: Vice-Tay na RTX 5060 Ti (27/11/2026)

Auditoria somente leitura, feita entre 12:40 e 12:56 (horário de Brasília). Os horários seguem o fuso de Brasília (UTC−3), com o UTC entre parênteses quando ajuda a cruzar com os logs. Os números saíram dos logs, do git, dos hashes e dos dep-info do cargo, não da thread. Os FPS foram recalculados com [`scripts/vt_bench_metrics.py`](scripts/vt_bench_metrics.py).

**Condições durante a auditoria.** Às 12:40, o agente antigo (Codex, thread *gta-6*) rodava o A/B `SKIP_PIPELINES` com o jogo aberto. Fiquei só na leitura e adiei a leitura dos logs grandes até o fim da rodada. Às 12:46, ele abriu outra rodada, `cold-pipelines`, que foi interrompida às 12:48 por coordenação. Às 12:53 não havia `victory*`, `cargo` nem `rustc` rodando. Não abri o jogo, não compilei, não alterei código nem os arquivos `FACTS.md`, `ATTEMPTS.md` e `NEXT.md`. Só criei este relatório e o script.

---

## 0. Resumo

- **Onde estamos.** A melhor rodada confirmada continua sendo a `shaders-720p-20261127T115501Z`, com a build local `2D72C6`, saída de 720p e render interno de 640×360, sem RT. Parada na janela, ela fez **9,4 FPS de mediana por 25 minutos** com a fila de pipelines zerada. Na mesma sessão, o recuo para o fundo da cela fez **6,9 FPS** (5–40 s depois do `S`). **A meta intermediária de 10 FPS ainda não foi atingida em nenhuma cena.** Em todas as rodadas, preparar o quadro na CPU (*preparing*) custa de 75 a 110 ms, o que sozinho limita o jogo a uns 9–13 FPS.
- **Por que parece que regredimos.** A queda de desempenho medida veio quase toda do **método, não do renderizador**. As rodadas de 2,3–2,7 FPS com RT foram medidas com **mais de 860 pipelines compilando em 100 % das amostras**. As rodadas sem RT de 1,45–2,65 FPS também estavam compilando (fila de 290 a 730), com **4× mais pixels internos** (1280×720 contra 640×360) e em outra build (upstream `2532474`, tradutor v9, cache novo). Com o cache aquecido e a fila zerada, a mesma build upstream fez **4,7–5,75 FPS no recuo a 1280×720**. Isso dá 68–83 % do FPS local com 4× os pixels.
- **Faixas vermelhas e tela cinza.** Os dois só aparecem **enquanto a fila de pipelines está alta**. Com o mesmo binário (`424B69`), as mesmas flags e o cache aquecido, as rodadas `153447Z` (controle) e `154012Z` (skip) mostram a cela limpa. O controle ficou cinza ou lavado de 180 a 212 s, enquanto ainda compilava, e limpou quando a fila zerou. **Não há evidência de defeito de geometria no tradutor, nem de que o shader `5dc3b25986622949` cause as faixas.**
- **Primeiro teste a rodar:** a mesma build upstream `424B69`, sem RT, **nas mesmas configurações da melhor rodada** (saída de 1280×720, `RENDER_SCALE` de 0,5 e upscaler 6), com cache aquecido e medindo só com a fila zerada. Em seguida, a build local `2D72C6` no mesmo protocolo, alternando a ordem (ABBA). Detalhes na seção 6.

---

## 1. Estado real de cada build

### 1.1 Checkouts (git, lido com `--no-optional-locks`)

| Checkout | HEAD | Relação com `origin/main` (`16edfec`, buscado às 12:46) | Alterações locais | Tradutor (`TRANSLATOR_VERSION`) |
|---|---|---|---|---|
| `D:\ReC\Vice-Tay` (principal) | `b030a18`, branch `local/rtx5060ti-8gb` | 0 à frente, **52 atrás** (eram 49 em relação a `c44e2ce`). `b030a18` fica **40 commits atrás de `2532474`** | 11 arquivos rastreados alterados (+476/−123), mais `ATTEMPTS.md`, `FACTS.md` e `NEXT.md` não rastreados. O hash do diff é `b0be5645…`. Há uma cópia exportada em `patches/vice-local-20261127-124242.patch` (SHA-256 `c7da4085…`, criada às 12:42 pelo agente antigo) | **7** |
| `D:\ReC\Vice-Tay-upstream-7728185` (worktree) | **`2532474`** (HEAD destacado; o nome da pasta engana) | 0 à frente, 9 atrás de `c44e2ce` e mais atrás de `16edfec` | Nenhuma | **9** |
| `D:\ReC\Vice-Tay-cela-20261127-124242` (worktree, criada às 12:42) | `f666ee6` em `local/cela-20261127-124242` ("Preserva o estado local antes dos ensaios da cela", 12:47) | `b030a18` mais o mesmo patch local, agora commitado | `ATTEMPTS.md`, `FACTS.md` e `NEXT.md` modificados por outro agente | 7 |
| `D:\ReC\Vice-Tay-geometry-16edfec` (worktree, criada às 12:47 pelo agente antigo) | `16edfec` (HEAD destacado) | Igual a `origin/main` | Nenhuma. **Sem build** (a compilação na fila foi cancelada, e `victory-vice-16edfec.exe` não existe) | **11** |
| `D:\ReC\codec-d--cool_fox` (CGBJ) | `f4b48ad` em `main` | Igual ao seu `origin/main` | Nenhuma | Sem constante equivalente; o cache é próprio |

**O que os patches locais do Vice-Tay fazem** (resumo do `git diff b030a18`):

| Arquivo | O que muda | Opt-in? |
|---|---|---|
| `crates/victory-gpu/src/ambient.rs` | Usa a segunda view da textura de profundidade no resolve da luz indireta, já que a primeira pode cair no plano de stencil. Também traz um diagnóstico `VICTORY_AMBIENT_HIGH` para A/B na mesma sessão | A correção é padrão, o A/B é opt-in |
| `crates/victory-gpu/src/shadow.rs` | Lock de leitura e escrita na consulta das janelas de memória, com teto do pool de snapshots sob pressão de RAM (32 MiB) | Padrão |
| `crates/victory-gpu/src/host.rs` | Agrupa readbacks contíguos (`VICTORY_JOIN_RELAY_FETCHES`), com contadores e testes | Opt-in |
| `crates/victory-gpu/src/list.rs` | Pool adaptativo de listas ociosas (`VICTORY_LIST_POOL_ADAPTIVE`) | Opt-in |
| `crates/victory-gpu/src/draw.rs` | 26 linhas alteradas. Não detalhei, porque é escopo do agente de código | Não verificado |
| `crates/victory-hle/.../gameinput.rs`, `dualsense.rs` | Entrada (controle e teclas programadas) | Não verificado |
| `scripts/play.ps1` | Perfil `-Machine 5060ti-8gb`: Series S, `OUTPUT=1920x1080`, `UPSCALER=6`, `RENDER_SCALE=0.5` (960×540 internos), threads 6/4/3/1, `PIPELINE_WORKERS=2`, `CARD_BUFFERS_MB=512`, `CARD_WINDOWS_MB=512`, `DSTORAGE_IO=direct`, `INPLACE=2`, `WINDOW_KB=256`, `UI_PLANE=0`, `AMBIENT_AIR=1`, sem painel | Esse perfil **só existe no script local** |
| `scripts/measure-frames.ps1`, `README.md`, `AGENTS.md` | Ferramentas e documentação | — |

### 1.2 Binários que de fato rodaram

Os hashes foram comparados entre `bench\`, os `target\` e `C:\Users\joaop\AppData\Local\Vice-Tay\build`. A origem das builds de `C:\…\Vice-Tay\build` foi confirmada pelos arquivos `victory.d`, que listam `D:\ReC\Vice-Tay-upstream-7728185\…`.

| Binário (SHA-256, 12 primeiros) | Fonte | Perfil cargo | Tradutor e cache usados | Launcher e flags | Usado nas rodadas |
|---|---|---|---|---|---|
| `F4012A…` `victory-before-window-lock.exe` (07:37) | Local `b030a18` + patches iniciais | `diag` (release com `diagnostics`) | v7, `C:\…\Vice-Tay\cache` (SSD) | `play.ps1 -Machine 5060ti-8gb` | Provavelmente as de 07:26–07:46 (o SHA não fica no log) |
| `BD996D…` (07:56) | Local, com lock das janelas | `diag` | v7, `C:\…\cache` | Idem; `GPU_UPLOAD`/`CARD_WINDOWS_MB=0`, `WINDOWS_BAR_MB=512` em parte | `renderer-window-lock-1080p`, `gpu-upload-512*` |
| `5DFC00…` (08:10) | Local, com teto de snapshots | `diag` | v7, `C:\…\cache` | `LAND_THREADS` 3 e 4 | `gpu-upload-512-pool*`, `shaders-a` |
| **`2D72C6…`** (08:49) | Local, com alias de profundidade no ambient | `diag` | v7, `C:\…\cache` | `play.ps1 5060ti-8gb` com `-More VICTORY_OUTPUT=1280x720`, resultando em **640×360 internos**; `VICTORY_CAPTURE` liga (cerca de 1 PNG por segundo) | `shaders-b` (1080p) e **`shaders-720p` (melhor rodada)** |
| `2BBDBA…` (não preservado em `bench\`) | Local, com relay join | `diag` | v7 | 720p | `relay-join` |
| `32A5F1…` (09:51) | Local, com A/B de relay | `diag` | v7 | 720p | `relay-ab` |
| `3702D2…` `Vice-Tay\target\diag\victory.exe` (10:08) | Local, estado atual | `diag` | v7, `C:\…\cache` | 720p; RT via `-RayTracing` | `cela-ambient-ab`, `cela-rt`, `cela-rt-trace` |
| `3E436A…` `upstream-7728185\target\diag\victory.exe` (10:39) | Upstream `7728185` | `diag` | v9, `C:\…\cache-7728185` | — | Só os scans de 10:40 (logs vazios) |
| `5120E4…` `victory-2532474.exe` (10:48) | Upstream `2532474` | `diag` | **v9**, `C:\…\cache-7728185` e cópias no **D:** (`bench\rt-light-ab\…\cache-rt|hybrid`) | `run-upstream-7728185.ps1` → **`play.ps1` local** `-Machine 5060ti-8gb -RayTracing` + `OUTPUT=1280x720`, `CAPTURE`+`CAPTURE_WORLD`, `KEYS_FILE`, `CARD_WINDOWS_MB=0`, `WINDOWS_BAR_MB=512`, `PIPELINE_BOOK=1`, `AMBIENT_AIR=0`; híbrido: `AMBIENT_RT=0.75,2` | `upstream-2532474-*` (RT e híbrido) |
| `424B69…` `no-rt-forks\victory-vice-tay.exe` (12:09) | Upstream `2532474` | **release** | v9, `bench\no-rt-forks\cache-vice` no **D:**, copiado de `C:\…\cache-7728185`, que tinha o `warm --used` da rodada **RT híbrida** (`warm-done.txt` às 11:06) | `run-fork.ps1 -Fork vice` → `play.ps1 5060ti-8gb`, **removendo `OUTPUT`, `RENDER_SCALE` e `UPSCALER`**: saída de 1920×1080 e **1280×720 internos**; `WINDOW_MAX=1280x720` só limita a janela; `-ViceTitleUpscaler` → `UPSCALER=6`; sem `CAPTURE` (grava a janela por GDI e ffmpeg); `VICTORY_KEYS` por tempo (Enter aos 23 s e 58 s, `S` aos 240 s ou 300 s) | `vice-20261127T151734Z`, `152331Z`, `153447Z`, `154012Z` e `154616Z` |
| `8AFC21…` `bench\cgbj-f4b48ad\build\release\victory.exe` | CGBJ `f4b48ad` | release | Próprio; `no-rt-forks\cache-cgbj` (25.756 shaders traduzidos, 229 recusados, **0 pipelines conhecidos no início**) | `run-fork.ps1 -Fork cgbj` com os padrões do `Play-VIctory.cmd` (`AMBIENT=0.8`, `AMBIENT_AIR=1.5`, `RELAY=2`, …); sem RT | `cgbj-20261127T151147Z` |

**Jogo.** `D:\ReC\gta-6\GTA6.Xbox.v1.0.2.1` (`game_scarlett_master.exe` de 120.181.760 bytes, SHA-256 `E95020B2FA4A721D…`). O `D:\ReC\early_xmas` **não existe mais**. `VICTORY_GAME_DIR` não está definida no ambiente do usuário nem da máquina. Os launchers a passam explicitamente, e `D:\ReC\Vice-Tay\victory.toml` aponta `game_dir` para essa pasta. Não remedi os ~208 GiB para não varrer o D:.

---

## 2. Linha do tempo dos resultados (recalculados dos logs)

Legenda:

- **Fila** é o número de pipelines `being made` nas amostras da janela.
- **%comp** é a fração das amostras com fila acima de 10.
- **p10** é o percentil 10 de FPS.
- **ms p95\*** é o p95 das médias de 5 s, não o tempo por quadro.
- **tw** é o FPS ponderado pelo tempo (1000 ÷ média dos ms).
- **Desfecho** só registra o que aparece no log. Os códigos de saída das rodadas `no-rt-forks` e `rt-light-ab` **não ficam em disco**.

Na coluna **Thread × log**, ✔ marca o que confere e ✘ o que não confere.

| Hora local (UTC) | Rodada (log) | Build | RT | Saída / interno | Cena e duração em 3D | FPS mediano | p10 / ms p95\* | Fila (%comp) | Desfecho | Thread × log |
|---|---|---|---|---|---|---|---|---|---|---|
| 07:26 (10:26) | `baseline-720p-runtime` | Local (SHA ausente) | off | 1280×720 / ? | Carga, 263 s | 3,3 | 0,54 / 2320 | 845–1137 (100 %) | **Crash `0xc0000005` em `nvwgf2umx.dll+0x324ad3`** (driver) às 07:36 | Não usada como medida |
| 07:39 (10:39) | `optimized-1080p-nvme` | Local | off | 1920×1080 | 268 s | 2,3 | 0,4 / 4247 | 638–1036 (100 %) | Sem erro fatal | — |
| 07:46 (10:46) | `tuned-1080p-256k` | Local | off | 1920×1080 | 54 s | 1,3 | — | 989–1228 (100 %) | Curta, sem erro fatal | — |
| 07:58 (10:58) | `renderer-window-lock-1080p` | BD996D | off | 1080p, escala 0,5 | Janela, 376 s; estável só nos últimos 75 s | 2,9 no total; **5,8 estável** | 5,5 / 182 | 0–550 (79 %) | Sem erro fatal | ✔ "5,8 FPS" (12 amostras, 11:05:16–11:06:19Z) |
| 08:09 (11:09) | `gpu-upload-512-retry` | BD996D | off | 1080p | 255 s | 3,8 no total | 0,4 / 7679 | 19–368 (100 %) | Sem erro fatal | ✔ "8,35": o log dá 8,4 (19 amostras), mas **com 21–128 compilando** |
| 08:16 (11:16) | `gpu-upload-512-pool` | 5DFC00, LAND 3 | off | 1080p | 228 s; o usuário andou (sem carimbo de input) | 2,9 no total; 5,6 depois de 11:20:21Z | 1,56 / 656 | 0–7 (0 %) | Sem erro fatal | ✔ 5,6 |
| 08:22 (11:22) | `gpu-upload-512-pool-land4` | 5DFC00, LAND 4 | off | 1080p | **725 s (12 min)** | **6,3** | 2,5 / 791 | 0 (0 %) | **`DEVICE_HUNG` (0x887A0006) e device removed às 08:36:40** | ✔ 6,7 nos 3 min finais |
| 08:41 (11:41) | `shaders-a` | 5DFC00 | off | 1080p | 367 s | 5,8 | 1,41 / 1014 | 0–39 (2 %) | Sem erro fatal | — |
| 08:50 (11:50) | `shaders-b` | 2D72C6 | off | 1080p / **960×540** | 181 s | 5,7 estável (21 amostras); 8,1 nos primeiros 43 s após a carga | 0,7 / 1857 | 0–404 (32 % no total) | Sem erro fatal | ✔ 8,1 (8 amostras). A mediana estável da rodada é 5,7 |
| **08:55 (11:55)** | **`shaders-720p`** (melhor) | **2D72C6** | off | **1280×720 / 640×360** | **45,5 min em 3D.** Janela parada por 25 min; recuo às 09:24:54 | **Janela 9,4** (p10 8,8; tw 9,31). **Recuo 5–40 s: 6,9.** Fundo 5–65 s: 7,2. Fundo dali em diante: ~5,8 | Janela 8,8 / 118 | 0–7 (0 %) | Sem erro fatal; o log vai até 09:42 | ✔ 8,9; ✔ "~9 parado"; ✔ recuo 7,2 (10 amostras). **A thread omitiu que, a partir de 09:31, ~2.500 de ~3.850 draws por quadro (65–72 %) foram descartados sem pipeline**, com a fila em 0. O "fundo ~5,8" vale para uma cena incompleta |
| 09:44 (12:44) | `relay-join` | 2BBDBA | off | 720p / 640×360 | 252 s | 5,3 | 0,9 / 1742 | 0 | Sem erro fatal | ✘ "recuo 6,25": o log dá **5,7** (9 amostras, 12:48:32–12:49:24Z) |
| 09:51 (12:51) | `relay-ab` | 32A5F1 | off | 720p / 640×360 | 475 s, A/B na sessão | 5,9 | 1,18 / 2207 | 0 | Sem erro fatal | ✔ "sem ganho demonstrado" |
| 10:08 (13:08) | `cela-ambient-ab` | 3702D2 | off | 720p / 640×360 | 344 s, fundo, ambient 0,8/1,2 | 6,2 | 0,7 / 1852 | 0 | Sem erro fatal | ✔ sem ganho |
| 10:22 (13:22) | `cela-rt` | 3702D2 | **on** | 720p | Não chegou ao 3D | — | — | — | **Crash `0xc0000005`, escrita em 0, RVA do jogo `+0x23cf683`** | ✔ |
| 10:25 (13:25) | `cela-rt-trace` | 3702D2 | on | 720p | 205 s, **tela preta** | 3,1 | 0,85 / 1738 | 1758–1999 (100 %) | Sem erro fatal | ✔ (não é medida de jogo) |
| 10:48 (13:48) | `upstream-2532474-hybrid` | 5120E4 | on | 720p | Não chegou ao 3D; **cache frio (0 pipelines conhecidos)** | — | — | — | Crash no mesmo RVA `+0x23cf683` | ✔ |
| 10:57 (13:57) | `warm --used` (2 workers) | 5120E4 | on | — | 1.363 pipelines em 544 s (segundo o FACTS; o log fica no topo) | — | — | — | — | Não remedido |
| 11:06 (14:06) | `upstream-2532474-hybrid` | 5120E4 | on | 720p / 640×360 | 216 s | 2,3 (7 amostras depois do `S`) | 2,06 / 541 | **863–978 (100 %)** | Sem erro fatal | ✔ número, **inválido como desempenho** |
| 11:28 (14:28) | `upstream-2532474-rt` (A/B) | 5120E4 | on | 720p / 640×360 | 5–40 s após o recuo | 2,7 | — | **1052–1120 (100 %)** | Sem erro fatal | ✔ número, inválido |
| 11:34 (14:34) | `upstream-2532474-hybrid` (A/B) | 5120E4 | on | 720p / 640×360 | 5–40 s após o recuo | 2,55 | 0,97 / 1284 | **1049–1154 (100 %)** | Sem erro fatal | ✔ número, inválido |
| 12:11 (15:11) | `cgbj-20261127T151147Z` | 8AFC21 | off | 1920×1080 / ? | Janela 60 s e recuo 35 s | Janela 2,2; recuo **1,6** | 1,4 / 715 | 266–1179 (100 %) | Sem erro fatal | ✔ número, inválido |
| 12:17 (15:17) | `vice-20261127T151734Z` | 424B69 | off | 1920×1080 / **1280×720** | Recuo | **1,45**. **Tela cinza** de 247 s até o fim (folha `trajeto-02.jpg`) | 1,0 / 1027 | 462–732 (100 %) | Sem erro fatal | ✔ |
| 12:23 (15:23) | `vice-20261127T152331Z` | 424B69, `UPSCALER=6` | off | 1080p / 1280×720 | Recuo | **2,65**. **Faixas vermelhas** (folha `recuo-01.jpg`) | 2,15 / 504 | 294–600 (100 %); 15 % dos draws descartados | Sem erro fatal | ✔ |
| 12:34 (15:34) | `vice-20261127T153447Z` (**controle**) | 424B69, `UPSCALER=6` | off | 1080p / 1280×720 | Janela e recuo | Janela 3,7 (inválida, fila 17–190); **recuo 4,7** | 1,4 / 1488 | Recuo 0–10 (0 %) | Sem erro fatal. **Sem faixas.** Cinza ou lavada de 180 a 212 s, enquanto compilava | ✔ |
| 12:40 (15:40) | `vice-20261127T154012Z` (**skip** `5dc3b25986622949`) | 424B69, `UPSCALER=6` | off | 1080p / 1280×720 | Janela e recuo, 212 s | **Janela 6,3; recuo 5,75**; 5,5 no total | 3,4 / 318 (recuo) | 0–1 (0 %) | Sem erro fatal. **Sem faixas** | Reportado pelo agente às 12:45 |
| 12:46 (15:46) | `vice-20261127T154616Z` (`cold-pipelines`) | 424B69 | off | — | **Interrompida às 12:48:20**, antes do 3D | — | — | — | `Game exit: -1` (na thread) | Sem métrica |

Rodadas sem métrica: `gpu-upload-512-20261127T110619Z` (abortada em 32 s) e os lançamentos de 11:27 (`…142738Z` e `…142742Z`, com logs vazios).

**O que a thread afirmou e o log não confirma, ou confirma só em parte**

1. "Recuo 6,25 FPS" no `relay-join`: o log dá 5,7.
2. "O upscale do jogo devolveu a imagem" (tela cinza causada pela saída nativa): **não está isolado**. A rodada cinza (`151734Z`) também tinha a fila mais alta (462–732), e o controle com `UPSCALER=6` ficou cinza enquanto compilava. FACTS.md registra a atribuição como fato.
3. "Faixas de geometria esticada" como defeito do caminho de vértices ou do tradutor: **contradito** pelo controle `153447Z`, com o mesmo binário, as mesmas flags e o cache aquecido, sem faixas. O NEXT.md atual ("escolha uma variável de dados de vértices…") parte dessa premissa.
4. "Encerramento normal" nas rodadas `no-rt-forks` e `rt-light-ab`: o log não mostra erro fatal, mas o código de saída não é gravado. O próprio `ATTEMPTS.md` diz que o orquestrador matou processos que demoraram mais de 15 s para fechar.
5. "~9 FPS": ✔, mas **só no enquadramento da janela** (o mais leve). No recuo da mesma sessão foram 6,9–7,2.
6. 8,1 FPS (1080p) e 8,35 FPS (`GPU_UPLOAD`): números corretos, mas em janelas curtas logo após a carga ou com a fila compilando. As medianas estáveis dessas builds a 1080p ficaram em 5,7–6,3.

---

## 3. Por que regredimos

### 3.1 O que mudou entre a melhor rodada e as seguintes

| | Melhor (`shaders-720p`) | RT A/B (`rt-light-ab`) | Sem RT, frio (`152331Z`) | Sem RT, aquecido (`153447Z` / `154012Z`) |
|---|---|---|---|---|
| Build | Local `b030a18` + patches, `diag`, **tradutor v7** | Upstream `2532474`, `diag`, **v9** | Upstream `2532474`, **release**, v9 | Igual |
| Saída / render interno | 1280×720 / **640×360** | 1280×720 / 640×360 | 1920×1080 / **1280×720 (4× pixels)** | Igual |
| RT | off | **on** (construtor BVH ativo) | off | off |
| Cache | `C:\…\Vice-Tay\cache` (SSD), aquecido por horas de rodadas | Cópia no **D:** de `cache-7728185` | Cópia no D: (aquecida para RT 720p) | Cópias no D:, aquecidas por duas rodadas anteriores |
| Fila na janela medida | **0** | **1049–1154** | **347–368** | 0–10 / 0–1 |
| Draws descartados sem pipeline | 5–6 % | ~7 % | 15 % | 5 % |
| Janela de medida | Janela parada, 25 min | 5–40 s após o recuo (6–7 amostras) | Idem | Idem |
| Captura | PNG a ~1/s (`VICTORY_CAPTURE`) | PNG | Gravação da janela (GDI e ffmpeg) | Idem |
| FPS mediano | **9,4** janela / **6,9** recuo | 2,7 / 2,55 | 2,65 | **4,7 / 5,75** (recuo) |

### 3.2 Hipóteses com evidência

1. **Medição com pipelines compilando (forte).** Todas as medidas "regredidas" tinham 100 % das amostras com fila acima de 260 e chegaram a 1.300. Quando a mesma build upstream foi medida com a fila em 0 (controle e skip), o recuo subiu de 1,45–2,65 para 4,7–5,75 FPS sem mudar nada no código. A causa da fila alta é estrutural: binário e tradutor novos (v7 → v9) não reaproveitam o cache local; RT e não RT usam conjuntos de pipelines diferentes; o cache foi copiado aquecido para outra configuração (RT a 720p); e as rodadas duram só ~5 min.
2. **Os artefatos visuais acompanham a fila (forte).** Faixas (`152331Z`) e tela cinza (`151734Z`, e o controle de 180 a 212 s) só aparecem com a fila alta e somem quando ela zera, com o mesmo binário e as mesmas flags. Nessas fases, 15 % dos draws são descartados contra 5 % no regime estável.
3. **Resolução interna 4× maior nas rodadas sem RT (moderada).** O `run-fork.ps1` remove `VICTORY_OUTPUT`, `VICTORY_RENDER_SCALE` e `VICTORY_UPSCALER` do perfil, e o log confirma o resolve em 1280×720. Na build local, a mesma janela logo após a carga deu 8,1 FPS a 960×540 e 8,9 a 640×360, cerca de 10 %. Como o *preparing* da CPU (~90 ms) domina, o efeito deve ser bem menor que 4×, mas ele existe e entra na comparação.
4. **Cena e janela de medida diferentes (forte).** O número de referência (9,4) é da janela, o enquadramento mais leve, com ~4.400 draws por quadro. As rodadas novas medem 5–40 s após o recuo, com ~5.500–5.900 draws. Na mesma sessão local, o recuo fez 6,9. **A base comparável é 6,9, não 9,4.**
5. **Com tudo isso, o upstream não parece mais lento (moderada).** A 1280×720 e com a fila em 0, o upstream `424B69` fez 4,7–5,75 no recuo, contra 6,9 da local a 640×360. Ainda não existe comparação na mesma resolução. É o primeiro teste da seção 6.

### 3.3 Hipóteses sem evidência ou contraditas

- **`5dc3b25986622949` (`CS_TransmissionVolumetrics_Tiled`) causa as faixas.** O controle sem o skip também ficou limpo. Contradita.
- **O skip melhora o FPS (5,75 contra 4,7).** **Confundida pela ordem.** O controle ainda compilou 17–190 pipelines na janela, e o skip rodou depois, aproveitando o cache de shaders do driver NVIDIA (DXCache, global, no C:), que as cópias de cache do VIctory não isolam. Sem efeito demonstrado.
- **Defeito do tradutor v9 no caminho de vértices ou descritores.** Contradito pelo controle. Também não há recusas de tabelas dinâmicas (FACTS).
- **O RT custa X FPS.** Nenhuma rodada com RT chegou à fila zerada, então o custo próprio do RT continua desconhecido.
- **Diferença entre `diag` e `release`, cache no D: contra o C:, captura PNG contra gravação da janela.** São fatores reais e não controlados entre as rodadas. Nenhum foi medido isoladamente.

### 3.4 Pista para o agente de código, com evidência no log

Mesmo com a fila em 0, as duas builds descartam ~5–6 % dos draws "without a host pipeline" (por exemplo, 293 de 5.899 às 15:39:58Z no controle). O log local registra 29 avisos `a pipeline creation method that is not implemented: the title goes without this pipeline`. Na melhor rodada, a partir de 09:31 (12:31Z, logo depois de um pico de 440 ms de *preparing*), o descarte saltou para 2.500–2.800 draws por quadro (65–72 %) e ficou assim até o fim. A partir dali, o FPS e a imagem do fundo valem para uma cena incompleta.

---

## 4. O que ficou pendente

- **A/B `VICTORY_SKIP_PIPELINES=5dc3b25986622949`: tem resultado em disco.** Estado em `bench\no-rt-forks\wave32-probe-20261127T153410Z\{control,skip}`. Resultados em `bench\no-rt-forks\vice-20261127T153447Z` (controle) e `vice-20261127T154012Z` (skip): `summary.json`, `frame-intervals.csv`, folhas `recuo-*.jpg` e `trajeto-*.jpg`, e `game.mp4`. O resultado: **as duas cenas visíveis, sem faixas persistentes em nenhuma**. O FPS não é comparável (ordem e fila; ver 3.3). O agente antigo concluiu o mesmo e manteve o shader no perfil.
- **Rodada `cold-pipelines` (`vice-20261127T154616Z`)**, para checar se o defeito volta com pipelines frios: **interrompida às 12:48**, antes do 3D, com `Game exit: -1`. É exatamente o teste que confirmaria a hipótese 2 da seção 3.2.
- **Subagentes da thread antiga**, abertos entre 12:29 e 12:31 (15:29–15:31Z). Segundo as notificações da thread, "Auditar condições e evidências do benchmark da cela" terminou às 12:38 e "Revisar regressões gráficas do Vice-Tay na cela" às 12:47. O terceiro, que comparava o caminho de vértices e descritores com o CGBJ, mandou o achado do `5dc3b…` às 12:33, e não vi notificação de conclusão. **Os relatórios ficaram nas threads delegadas do T3, não no disco.** Os rastros em disco são as edições do agente antigo às 12:43 em `bench\no-rt-forks\review-fork.py` e `bench\rt-light-ab\record-window.py` (passou a gravar `game.frames.csv` com os carimbos dos quadros), o `patches\vice-local-20261127-124242.patch` e as worktrees `Vice-Tay-cela-…` e `Vice-Tay-geometry-16edfec`.
- **Upstream novo.** `origin/main` agora é `16edfec`. Entre `2532474` e `16edfec` está o #208 ("Pair the shader lanes used for water, shadows and sky"), que muda a tradução do próprio `5dc3b25986622949` e sobe o tradutor para **v11**. Exige cache novo. Não foi compilado.
- **Registro central.** `logs\coordenacao-5060ti-20261127.log` não tem entradas entre 11:34 (14:34Z) e 12:47 (15:47Z). As rodadas sem RT e o A/B do skip ficaram documentadas só nas pastas de rodada e no FACTS/ATTEMPTS. A última entrada (12:47) é de outro agente, o coordenador.

---

## 5. Erros de método que invalidam comparações

1. **Medir com pipelines compilando.** Invalida todas as rodadas com RT, as três primeiras sem RT e o `gpu-upload-512-retry`. A regra deveria ser: fila ≤ 10 em ≥ 90 % das amostras, senão descarta.
2. **Misturar cache, tradutor e configuração.** Tradutor v7 (local) contra v9 (upstream), e o v11 vem por aí. Um `cache-7728185` foi usado pela build `2532474`, e a pasta se chama 7728185 mas está em 2532474. O cache aquecido para RT a 720p foi copiado para rodadas sem RT a 1080p. Os caches de rodada ficam no D:, mas o cache de shaders do driver NVIDIA é global e não é copiado nem isolado. Por isso a ordem das rodadas altera o resultado.
3. **Resolução diferente entre "antes" e "depois".** 640×360 contra 1280×720 internos, porque o `run-fork.ps1` tira `OUTPUT`, `RENDER_SCALE` e `UPSCALER` do perfil.
4. **Cena diferente.** Janela parada (referência) contra 5–40 s após o recuo (rodadas novas).
5. **Janelas curtas demais.** 6–7 amostras de 5 s por condição. O p10 vai de 0,3 a 2,4 e o p95 é de médias de 5 s. Uma mediana de 6 valores não separa diferenças de ~20 %.
6. **Âncora estimada.** O recuo é disparado por tempo (`GameInputCreate` + 240 s), não pelo estado do jogo. Ele acontece com ou sem fila zerada, e o `summary.json` marca `estimated_from_game_input_creation`.
7. **Perfis cargo diferentes.** `diag` (local e RT) contra `release` (sem RT e CGBJ).
8. **Launcher local aplicado ao binário upstream.** `play.ps1 -Machine 5060ti-8gb` só existe no script local, e as flags que o upstream não conhece são ignoradas em silêncio. O CGBJ recebeu outros padrões (`AMBIENT_AIR=1.5`, sem `LAND_THREADS` etc.).
9. **Captura diferente.** PNG a ~1 quadro por segundo nas rodadas locais e com RT; gravação GDI e ffmpeg da janela nas rodadas sem RT. As duas custam CPU, de formas diferentes.
10. **Draws descartados não entram na validade.** A cena "fundo" da melhor rodada roda com 65–72 % dos draws descartados, o que infla o FPS.
11. **Desfecho não registrado.** O código de saída não fica em disco, e "encerrou normalmente" não dá para verificar.
12. **Ferramentas de medida editadas durante a sessão.** `review-fork.py` e `record-window.py` foram alterados às 12:43, com a rodada skip em andamento. Essa rodada usou a versão antiga do gravador e a nova do revisor.
13. **Comparações entre sessões sem repetição nem alternância.** Uma rodada por braço e sempre na mesma ordem.

---

## 6. Protocolo de teste padrão (proposta)

### 6.1 Condições fixas

- **Build.** Registrar o SHA-256 do executável, o commit e o perfil cargo. Para FPS, usar **release**; `diag` fica só para diagnóstico.
- **Perfil de referência.** RT desligado, Series S, saída de **1280×720**, `RENDER_SCALE=0.5` e `UPSCALER=6` (o perfil da melhor rodada). Pelo perfil local isso equivale a `play.ps1 -Machine 5060ti-8gb` com `-More @{VICTORY_OUTPUT='1280x720'}`. **Nunca remover `OUTPUT`, `RENDER_SCALE` nem `UPSCALER` só de um dos braços.** RT é uma trilha separada, com a mesma regra.
- **Captura.** A mesma nos dois braços. Recomendo a gravação da janela sem `VICTORY_CAPTURE` e com `game.frames.csv` (versão nova do `record-window.py`).
- **Cache.** Um diretório por combinação de SHA, tradutor, RT e resolução, de preferência no **C:**. Nunca copiar cache entre versões do tradutor. Antes de medir, fazer uma rodada de aquecimento descartada, com `VICTORY_PIPELINE_BOOK=1` e o mesmo roteiro (ou `victory warm --used` com o mesmo binário).
- **Save.** Cópia nova de `D:\ReC\Vice-Tay-data\data\7952987A\saves` a cada rodada.
- **Ordem.** Alternar ABBA, com pelo menos duas rodadas por braço. O cache de shaders do driver NVIDIA é global, então a ordem sozinha muda o FPS.
- **Antes de começar.** Conferir que o D: está acessível, que nenhum `victory*` ou `cargo` está rodando e que só um agente usa a GPU.

### 6.2 Cena, percurso e quando medir

1. Abertura: Enter aos 23 s e aos 58 s (como no `run-fork.ps1`).
2. **Só começar a contar** depois da entrada no 3D (primeira amostra com ≥ 500 draws por quadro) **e** depois de 3 amostras seguidas com fila ≤ 10. Use o driver com `VICTORY_KEYS_FILE`; não use tempo fixo. Se a fila não zerar em 5 min, a rodada é de aquecimento: descartar.
3. **Fase janela**: 60 s parada no enquadramento inicial (fase `janela` = −65:−5 s em relação à âncora).
4. **Âncora**: `S` por 2,5 s (recuo). Gravar o horário em `recuo-utc.txt`.
5. **Fase fundo**: 60 s parada no fundo (fase `fundo` = 5:65 s).
6. **Fase andando**: 120 s em laço fixo de ida e volta (`W` 2 s, pausa 0,5 s, `S` 2 s, pausa 0,5 s), na fase `andando` = 70:190 s.
7. Para a meta final, a mesma abertura seguida de 20 min do laço de caminhada, e depois do trajeto que o jogo liberar fora da cela.
8. Gravar o código de saída em `exit.txt`, por exemplo com `"Game exit: $($process.ExitCode)" | Set-Content exit.txt` no `run-fork.ps1`.

### 6.3 Métricas e critérios de validade

Por fase:

- FPS: mediana, p10 e ponderado pelo tempo;
- ms: mediana e p95 das médias de 5 s;
- fila de pipelines (mínimo, mediana, máximo e % de amostras compilando);
- draws por quadro e **% descartados sem pipeline**;
- *preparing* e *copying back* (ms);
- memória privada máxima, RAM livre mínima e VRAM usada máxima (`memory.csv`);
- desfecho: crash, `DEVICE_HUNG` ou código de saída.

Uma fase **vale** só se tiver:

- ≥ 6 amostras (≥ 12 na fase andando);
- fila ≤ 10 em ≥ 90 % das amostras;
- descarte ≤ 10 %;
- a mesma saída e o mesmo resolve interno nos braços comparados;
- o vídeo revisado, sem tela cinza nem faixas.

Diferenças menores que a variação entre repetições do mesmo braço contam como "sem efeito".

Para p95 por quadro de verdade, é preciso um registro por quadro (PresentMon ou similar). O log do VIctory só dá médias de 5 s.

### 6.4 Script

[`D:\ReC\Vice-Tay-data\scripts\vt_bench_metrics.py`](scripts/vt_bench_metrics.py) só lê arquivos e usa apenas a biblioteca padrão do Python. Ele aceita um log (`logs\*.log`) ou uma pasta de rodada (`bench\…\vice-*`, onde lê `game-error.log`, `timing.json`, `profile.json`, `build.csv`, `memory.csv`, `recuo-utc.txt` e `exit.txt`). Para cada fase, ele calcula as métricas acima e marca `ok = sim/NAO` pelos critérios de 6.3. Também detecta a entrada no 3D e o início do regime estável. Quando recebe várias rodadas, lista as diferenças que invalidam a comparação: SHA, saída, resolve interno, RT, cache e flags `VICTORY_*` relevantes.

```powershell
# uma rodada do protocolo (âncora em recuo-utc.txt ou timing.json)
python -I D:\ReC\Vice-Tay-data\scripts\vt_bench_metrics.py D:\ReC\Vice-Tay-data\bench\no-rt-forks\vice-20261127T154012Z

# comparar braços e salvar tudo
python -I D:\ReC\Vice-Tay-data\scripts\vt_bench_metrics.py <rodada-A1> <rodada-B1> <rodada-B2> <rodada-A2> `
  --json C:\temp\ab.json --csv C:\temp\ab.csv

# log antigo com âncora manual e fases próprias
python -I D:\ReC\Vice-Tay-data\scripts\vt_bench_metrics.py D:\ReC\Vice-Tay-data\logs\shaders-720p-20261127T115501Z.log `
  --anchor 2026-11-27T12:24:54Z --phase janela=-1500:0 --phase recuo=5:40
```

Grave o `--json` e o `--csv` no C: (SSD), não no D:. O script leu os 20 logs de `logs\` (~170 MB) em ~11 s.

---

## 7. Primeiro teste recomendado

**"Mesma configuração, cache quente": `424B69` (upstream `2532474`, release, RT desligado) contra `2D72C6` (local), os dois a 1280×720 com escala 0,5 e upscaler 6, no protocolo 6.2, em ordem ABBA.**

- Responde à pergunta "regredimos?" com tudo igual, menos a build.
- Use os caches de cada build, aquecidos para essa mesma resolução. O de `424B69` pode partir de uma cópia de `wave32-probe-20261127T153410Z\control\cache-vice` mais uma rodada de aquecimento a 720p. O de `2D72C6` é `C:\Users\joaop\AppData\Local\Vice-Tay\cache`.
- Critério: cada fase precisa valer pelos critérios de 6.3. Se o upstream ficar ≥ 6,9 FPS no recuo, a regressão era só de método, e o próximo passo vira subir a `16edfec` (tradutor v11, com cache novo). Se ficar abaixo da local por mais que a variação entre repetições, aí há uma regressão real a investigar entre `b030a18+patches` e `2532474`.
- Em seguida, repita a rodada `cold-pipelines` que foi interrompida. Ela confirma ou derruba a hipótese de que as faixas e a tela cinza vêm da fila. Se confirmar, o NEXT.md atual (isolar dados de vértices) deixa de ser a próxima micro-tarefa.
