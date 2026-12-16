# Sant-VI Next · Pesquisa profunda de otimização de runtime (pós-VODKA v0.7.5)

15/12/2026. Base auditada: `ced4b07b` (`sant/v075-full`, VODKA v0.7.5 + Onda A). HEAD local `86b28792` (Onda B1 em andamento) consultado só por leitura. Nenhuma compilação, execução, alteração de git ou de `src`. Hardware-alvo: Ryzen 5 8400F (6C/12T Zen 4, um CCD), RTX 5060 Ti 8 GB, 32 GB, 1080p.

**Legenda de evidência.** **[MEDIDO]** = número tirado de log local nosso, com arquivo citado. **[CÓDIGO]** = comportamento lido no código, com arquivo:linha. **[ALEGADO]** = número publicado por outro fork, em outro hardware, não reproduzido aqui. **[HIPÓTESE]** = mecanismo plausível, sem medição. Nenhum ganho de FPS é prometido.

Logs usados (build instalado `bafb5076`/`f72e1d67`, pré-v0.7.5, Series S, DLSS Q 0,667, FG e RR desligados):

- **L1** `C:\Sant-VI-dev\Sant-VI-Next\logs\20261213-225509-746779\play.err`, 33 min, 394 linhas de quadro, 197 amostras de memória.
- **L2** `C:\Sant-VI-dev\Sant-VI-Next\logs\20261213-233840-048209\play.err`, partida curta com cache quente.

---

## 1. Resumo executivo e as 10 maiores oportunidades

### O que os logs mostram

1. **A CPU é o gargalo mesmo com cache quente [MEDIDO, L2].** Na cidade, com 11–12 mil draws por quadro: 43–45 ms por quadro, 11,4–11,8 ms de `preparing` na thread de envio e espera de GPU entre 0,0 e 0,1 ms. Em L1, nos 21 blocos com mais de 6 mil draws, as medianas foram 23,7 FPS, 42,1 ms, 10,5 ms de `preparing` e 0,0 ms de espera.
2. **A compilação de PSO em segundo plano tomou cerca de dois threads durante toda a sessão L1 [MEDIDO, L1].** O primeiro quadro tinha 59.534 pipelines na fila. Entre 01:59 e 02:25 houve de 112 a 121 s de compilação fria de driver por minuto (`cold_us` das linhas `S3 create`). Isso equivale a dois workers in-world 100% ocupados. Ao todo, 7.511 compilações frias com mediana de 219 ms. **Os FPS de L1 estão contaminados.** Em L2 a fila chegou a "0 being made".
3. **Os 8 GB já estouram o orçamento sem FG e sem RR [MEDIDO].** O pior saldo foi −23 MB em L1 e −5 MB em L2, com até 1.040–1.174 MB em memória compartilhada. Na última amostra de L1 havia **595 MB livres presos dentro dos heaps, 442 MB deles nos heaps de texturas de streaming**. Ray tracing ocupava 444–529 MB e as cópias de memória do título 745–765 MB.
4. **Carga quente de PSO: o tempo não está no driver [MEDIDO, L2].** Foram 1.895 criações a partir de blob em cerca de 5 min. A chamada ao driver com blob (`cached_us`) teve mediana de **67 µs** e soma de 13,9 s, contra uma criação total com mediana de 116 ms e soma de 290 s. Cerca de 95% do tempo fica fora do `Create*PipelineState`. Em L1 a parte do driver nas criações quentes teve mediana de 8,5 ms, de um total de 28 ms. `ID3D12PipelineLibrary` não ataca esse custo (ver §5).
5. **O catálogo do lançador anula a política de VRAM da própria Next [CÓDIGO].** `versoes.json` (`sant-vi-next`) impõe `LARP_TEX_BLOCK_MB=64` e `LARP_COMPACT_TEXTURES=0` sobre o `perfil.json` do pacote, que tinha 32 e `pressure`. `jogar-sant-vi-next.ps1:71-76` copia os valores do catálogo por cima. A v0.7.5 também **perdeu** o modo `pressure` e os heaps de geometria de 8 MiB da onda VRAM-S (`bff2f560`/`f72e1d67` têm os dois; `ced4b07b` e HEAD não têm nenhum).

### Top 10 por retorno real no 8400F + 5060 Ti 8 GB

| # | Oportunidade | Tipo | Evidência | Esforço | Risco visual/simulação |
|---|---|---|---|---|---|
| 1 | **Esvaziar a fila de PSO antes de jogar ou medir.** Aquecimento no menu com mais workers e "being made = 0" como regra de medição | Zero código + regra | [MEDIDO] L1: cerca de 2 threads tomados por 30 min | Baixo | Nenhum |
| 2 | **Reaver a folga dos 8 GB sem perda.** Desfazer `TEX_BLOCK_MB=64` e `COMPACT_TEXTURES=0` do catálogo. Reportar o modo `pressure` e os heaps de geometria de 8 MiB que a v0.7.5 perdeu | Zero código + porte | [MEDIDO] margem negativa, 442 MB livres presos em heaps de textura | Baixo/Médio | Nenhum (relocação idêntica em bytes) |
| 3 | **Compactar as BLAS pré-construídas (rehydrate).** Clancy `1e5bc4b` e correções `18ac0d6`, `8a597d7`, `c479420`, `6ff8807` | Porte | [ALEGADO] Clancy: 369 de 462 MB de estruturas sem compactar. [MEDIDO] nosso RT: 444–529 MB | Médio | Nenhum (compactação DXR não muda o percurso) |
| 4 | **Prioridade de residência WDDM em camadas.** Clancy/LarpCity `residency.rs`. Hoje só o alias pool é HIGH | Porte | [CÓDIGO] `poolheap.rs:926-941`. [ALEGADO] LarpCity #4650: 7,7 → 18–20 FPS num caso de spill | Baixo/Médio | Nenhum |
| 5 | **Instrumentar e cortar o custo não-driver da carga quente de PSO** (tradução, descrição, leitura de cache). Portar #6202 e #1945 | Código | [MEDIDO] 95% fora do driver | Médio | Nenhum (identidade preservada) |
| 6 | **Disputa do heap pass entre threads de gravação.** #5664 (reivindicar o quadro antes de `WHOLE_PASS`) e helpers do vodka-rdna pre.4 para rajadas de 64 ou mais views | Código | [CÓDIGO] `draw.rs:6179-6195` bloqueia as irmãs. [ALEGADO] vodka-rdna: travada ao sacar arma | Médio | Exige prova de ordem (#5504) |
| 7 | **Orçamento de threads no 12T.** A/B de `LARP_THIN_THREADS` 4 (nosso) contra 6 (padrão) e de `LARP_RECORD_PRIORITY=1` | Zero código | [CÓDIGO] `thin.rs:1330-1335` (bancada 6C/12T: 6 tradutores > 10). [ALEGADO] Clancy +11% num 4 núcleos | Baixo | Nenhum |
| 8 | **Detile na GPU.** O catálogo força `LARP_GPU_DETILE=0` e manda todo detile para a CPU, o recurso escasso. A/B do padrão (ligado) e de `VODKA_BATCH_DETILE=1` | Zero código | [CÓDIGO] `detile_gpu.rs:273-280` | Baixo | Conferir a imagem (detile deve ser exato em bytes) |
| 9 | **PGO no `SantVi.exe`** e conferência do `target-cpu` efetivo do pacote | Build | [HIPÓTESE]. LTO fat, cgu=1 e mimalloc já existem | Médio | Nenhum |
| 10 | **Portes pontuais do upstream ausentes na v0.7.5.** #6555 (`tight_upload` AVX2), #4448 (soltar a trava de mips antes de ler upload), #6200 (cópias do fed heap enviadas cedo, relevante porque `HEAP_DIRECT` fica desligado), #5573 (alocadores afins à thread), #6364 (reuso de índices de update RT) | Porte | [CÓDIGO] ausência verificada por símbolos novos | Médio | Nenhum |

**Prioridade operacional:** 1 → 2 → 7/8 (A/B sem build) → 4 → 3 → 5 → 6 → 10 → 9.

---

## 2. Ganhos imediatos sem código: catálogo e opções já presentes na v0.7.5

### 2.1 Como o lançador monta o ambiente

`C:\Users\joaop\Projetos\Lancador\jogar-sant-vi-next.ps1:65-89`:

1. Lê `suporte\perfil.json` do pacote e remove os controles de vídeo.
2. Copia para cada chave do perfil o valor de `versoes.json`, ou seja, **o catálogo vence**.
3. Exige que o hash do ambiente final seja igual ao do catálogo.

O catálogo atual aponta para `commit f72e1d67` (pré-v0.7.5) e `sha256 4097A447…`. Ao empacotar a v0.7.5, **perfil e catálogo precisam ser reescritos juntos**.

### 2.2 Variáveis mortas na v0.7.5

Nenhum código `.rs` de `ced4b07b` lê estas variáveis. Elas aparecem só em `scripts/next/perfil.json`, `iniciar.py` e `verify.py`:

| Variável | Onde existia | Efeito na v0.7.5 |
|---|---|---|
| `LARP_S3_COMPUTE`, `LARP_S3_BIND_RUNS`, `LARP_S3_COPY_ORDER`, `LARP_S3_WATCH_SWEEP`, `LARP_S3_FAMILIES`, `LARP_S3_PLAN`, `LARP_S3_COST_EPOCH` | `f72e1d67:crates/larp-gpu/src/pipeline/make/resident.rs` | Nenhum. **O caminho S3 (conjunto residente criado antecipadamente) não existe na v0.7.5.** |
| `LARP_S31_*` (7 variáveis), `LARP_S32_*` (5 variáveis) | Sant-VI 3.1/3.2 | Nenhum |
| `LARP_EVENT_CAP` | `f72e1d67:frame.rs` | Nenhum |
| `LARP_TITLE_PRESENT_RAW` | `f72e1d67:host.rs` | Nenhum |
| `LARP_RT_INDEXED` | `f72e1d67:rt.rs` | Nenhum (o RT indexado da Next não veio na rebase) |
| `LARP_TABLE_PAGES` | `f72e1d67:host/table_page.rs` | Nenhum |
| `LARP_NVPROFILE_READONLY` | Lançador | Só no lançador |

Por que limpar mesmo assim: toda variável `LARP_*` fora de `RUNTIME_ONLY` entra na identidade do manifesto quente (`manifest.rs:181-185` e `identity_now` → `blob_env`, `manifest.rs:705-731`). Elas não atrasam o runtime, mas qualquer mudança nelas troca o arquivo `warm-manifest-v2-<id>.bin`. Os blobs continuam válidos, porque o nome do blob segue a descrição do pipeline. Só o atalho de nomes é refeito numa partida. **Limpe tudo numa única troca**, junto da instalação da v0.7.5, para pagar esse custo uma vez.

### 2.3 Variáveis vivas que divergem do padrão da v0.7.5

| Variável | Catálogo | Pacote | Padrão `ced4b07b` | Leitura | Ação |
|---|---|---|---|---|---|
| `LARP_TEX_BLOCK_MB` | **64** | 32 | auto: **32 MiB** com orçamento < 10 GiB (`texheap.rs:104-117`) | 64 fixo desfaz a escolha automática para 8 GB. Bancada VRAM-S: −16 MiB de pico e −15 MiB de média com 32 | **Remover** (auto = 32) |
| `LARP_COMPACT_TEXTURES` | **0** (Off) | `pressure` | `Worker` (`mips.rs:2771-2779`) | Na v0.7.5 `pressure` **não existe** e cai em `_ => Worker`. `0` desliga toda compactação enquanto 442 MB ficam presos | **A/B: sem a variável (Worker) contra 0.** Reportar `pressure` (§4.3) |
| `LARP_GPU_DETILE` | **0** | 0 | ligado (`enabled_by_default`, `detile_gpu.rs:279`) | Força detile na CPU numa máquina limitada por CPU | **A/B: sem a variável** e depois `VODKA_BATCH_DETILE=1` |
| `LARP_THIN_THREADS` | **4** | 4 | `(lógicos/2).clamp(2,8)` = **6** no 12T (`thin.rs:1307-1335`) | O próprio código cita bancada 6C/12T: 6 tradutores deram 43,0 FPS contra 40,8 com 10 [ALEGADO, bancada VODKA]. 4 nunca foi comparado na v0.7.5 | **A/B 4 contra 6** |
| `LARP_PIPELINE_WORKERS` | **6** | 6 | steady e hold = **8** no 12T com 31 GiB: `memory_cap` limita a 8 com ≤ 32 GiB (`make.rs:2904-2934`), além do limite por RAM livre (`fit_to_free_ram`, 1,5 GiB por worker) | Com valor explícito, `worker_limits` devolve `(6,6)` e corta o burst de menu de 8 para 6. O in-world já é limitado a 2 por `IN_WORLD` | **Remover** e manter `IN_WORLD=2`. Aquecimento no menu com 8 workers |
| `LARP_IN_WORLD_PIPELINE_WORKERS` | 2 | 2 | `(12/6).clamp(1,3)` = 2 | Igual ao padrão | Manter |
| `LARP_LAZY_PIPELINES` | **0** | 0 (pacote antigo); **1** em `ced4b07b:scripts/next/perfil.json` | desligado | Com 0, toda a lista de criações é recompilada (os 59,5 mil de L1). Com 1, só o desenhado, com espera síncrona (`WAIT_PIPELINES=1`) e **nenhum draw pulado** | Manter **1** na v0.7.5, conforme o perfil novo. Ver item 1 |
| `LARP_PRELOAD_NO_DEPTH` | `all` | `all`; `drawn` na v0.7.5 | auto | Com `all`/`drawn`, `LARP_CUT_PSO_PRELOAD` e `LARP_WARM_SIBLINGS` **não fazem nada**: `predictions()` exige `Auto` (`make.rs:1619-1631`) | Não ligar CUT/WARM esperando efeito |
| `LARP_WAIT_PIPELINES`, `LARP_QUAD_VARIANT_WAIT` | 1 | 1 | desligados | Garantem que nenhum draw use PSO substituto. Exigidos pela política | **Manter** |
| `LARP_TURN_LIMIT` | 1 | 1 | — | Corrige vetores de movimento em giros rápidos (`hooks.rs:2617-2625`). É qualidade | Manter |
| `LARP_HEAP_DIRECT`, `LARP_OBJECT_DIRECT` | 0 | 0 | desligados | Ver §5. A VODKA mediu pior com HEAP_DIRECT em 6C/12T. OBJECT_DIRECT custa cerca de 700 MB de VRAM [ALEGADO] | **Manter 0** |
| `LARP_SUBMIT_AHEAD` | 0 | 0 | desligado | Sem medição local | Baixa prioridade |
| `streamBudget` (`--stream-budget 2800`) | 2800 | — | auto < 10 GiB = ⅓ de min(orçamento, físico) ≈ 2,3–2,4 GB | **É alavanca de qualidade:** acima do orçamento da categoria, o título baixa os tetos de nível (`pager.rs:452-454`). [MEDIDO] L1: categorias de 1855/246/200… MB para 832,9/110,4/89,8… MB | **Não reduzir.** Ver §4.3 |

### 2.4 Opções da v0.7.5 que valem um A/B barato

Todas são `RUNTIME_ONLY` e não invalidam blobs nem traduções (`manifest.rs:62-237`), exceto quando indicado.

| Opção | O que faz | Prior para o nosso caso |
|---|---|---|
| `LARP_RECORD_PRIORITY=1` (`larp-hle/modules/placement.rs:702-735`) | Eleva as threads do título durante as fases de gravação, respeitando o teto ABOVE_NORMAL de CPUs ≤ 12T (MiniXS #501). Porte de Clancy `9be9ccf` | Médio. [ALEGADO] Clancy: +11% num CPU-bound de 4 núcleos, 16 rodadas. Aqui o teto +1 limita o efeito |
| `LARP_TEXTURE_AT_CACHE=1` (`resource/texture_at_cache.rs`) | Cache por thread na busca de texturas colocadas | Baixo/médio, risco baixo |
| `LARP_STRIPED_SWEEP=1` (`descriptor/stage.rs:2489-2494`) | Varredura de views guardadas distribuída por faixas e quadros | Baixo/médio. Só para picos |
| `LARP_UPLOAD_TAILS=1` (`staging.rs:150-153`) | Reaproveita caudas de arenas de upload | Baixo (memória, não CPU) |
| `VODKA_SCOPED_BARRIERS=1` (`barriers.rs:404-408`) | Barreiras de escopo menor (Whiskey v0.1.2). A v0.7.4 já tornou padrão a parte `card_copy` (`7e11294`) | GPU. Com a GPU ociosa, ganho improvável. Só se a GPU virar gargalo com FG |
| `VODKA_BATCH_DETILE=1` (`detile_gpu.rs:380-383`) | Agrupa detiles na GPU | Apenas com GPU_DETILE ligado |
| `LARP_TILES_AFTER_COPIES=1` | Sinal de cópias também em unmap ocioso (Clancy `0149d095`) | Correção (B1), não desempenho |

**Ordem do A/B (rota urbana fixa, "being made = 0", FG desligado, ordem alternada, 3 ou mais rodadas por braço):**

1. Catálogo limpo: sem TEX_BLOCK e com o padrão de PIPELINE_WORKERS.
2. Mais `COMPACT_TEXTURES` sem variável.
3. Mais `GPU_DETILE` sem variável.
4. Mais `THIN_THREADS=6`.
5. Mais `RECORD_PRIORITY=1`.

Coletar `ms/frame`, `preparing`, p95/p99, a linha `hostmem` (uso/orçamento, compartilhada, livres nos heaps) e as contagens de compactação.

---

## 3. Ecossistema até 15/12/2026

Fontes: `gh api` em cada repositório, API Gitea de `git.larpcity.xyz`, o mirror local `remotes/larp/main` (`6ab3d31c`, 13/12) e o mirror Clancy `temp\audit-20261215\clancy` (`0d66ded`, v1.9.1). Uma ressalva de método: a VODKA porta o upstream à mão, sem histórico comum (`git merge-base ced4b07b larp/main` vazio). Por isso, a ausência foi verificada pelos **símbolos novos** de cada commit e por referências `#PR` em comentários, não por ancestralidade.

### 3.1 LarpCity (`larpcity/larp`; v1.4-rc.1 de 14/12, 513 mudanças desde a v1.3.1)

Já presentes na v0.7.5 (portados com outros nomes): #3326 send-as-prepared (`host/sendprep.rs`, padrão ativo), #6457 texturas de mip feitas antes do dreno (`texevents.rs:455`), #6453 draws contados por lista (`list.rs:2555`), #4404 (`host.rs:8934`), #2905 (`make.rs:1723`), #5409 (`fillclose.rs:52`), #2697 TLS e shards de 64 do subrender (`subrender.rs:116-216`), #4477 e #5602 fence wait com WaitOnAddress (`apps/larp/src/hooks.rs:17-52,236`), #3635 detile em faixas, #4434, #5399, #4650 (alias pool HIGH), view stripes (`renderopt.rs:51`, padrão ligado) e prioridade demand dos tradutores (`thin.rs:578-607`, padrão).

**Ausentes e relevantes para o nosso gargalo:**

| PR (commit) | Mecanismo | Relevância aqui |
|---|---|---|
| #5664 (`7605b88d`) | Reivindica o quadro com `fetch_max` antes de `WHOLE_PASS`, e as threads irmãs retornam sem bloquear | Alta, com ressalva: a v0.7.5 mantém de propósito a regra #5504 ("publicar só depois das refreshes", `draw.rs:6169-6172`), que o upstream substituiu. Analisar antes (§4.1) |
| #6200 (`7b84ad19`) | Envia as cópias do fed heap cedo, assim que os leitores anteriores terminam | Média. Aplica-se justamente porque mantemos `HEAP_DIRECT=0` |
| #6555 (`fad4e5d2`) | `tight_upload` / `tight_upload_avx2` para leituras de mips ainda não enviados | Média. CPU de streaming |
| #4448 (`13d9b4f1`) | Solta a trava de mips antes de ler memória de upload | Média. Contenção |
| #5573 (`1a0ed804`) | Alocadores de comandos afins à thread (`home`) | Baixa/média |
| #6364 (`245c7f9d`) | Reuso de índices de update RT e omissão de tamanhos sem leitor | Média. RT tem custo de CPU e VRAM. Já apontado em `onda1/IMPACTO.md` |
| #6202 (`6499127f`) | Reaproveita metadados nativos do shader cache e limita a persistência em segundo plano | **Alta para o boot** (§4.2) |
| #1945 (`0427db34`) | Mapeia os catálogos de pipeline em vez de copiá-los | Média para o boot |
| #6458 (`41ad4993`) | Mantém os pipelines de carga do mundo por padrão, até onde o commit permite | Baixa: custa RAM e commit. `LARP_KEEP_WORLD_LOAD` está em `RUNTIME_ONLY` mas **não tem código** |
| #6307 (`8b6dabab`) | Workers de preload NVIDIA em núcleos físicos por tamanho de L3 | Nula no 8400F (um CCD, L3 único) |
| #3285 (`512cfb7a`) | Heaps placed opcionais para render targets commitados | Média para VRAM: requer análise de aliasing |
| #5978 / #5949 | LICM e hoisting de handles no DXIL, opt-in | GPU. Mudam DXIL e a identidade. Não é prioridade |

### 3.2 Clancy 1.9.1 (`ka1qux/clancy-larp`, `0d66ded`)

Leitura direta de `perf_flags.rs`, `hooks.rs`, `residency.rs`, `copyheaps.rs` e `cardmem.rs`:

| Opção | Estado no Clancy | Na v0.7.5 | Veredito |
|---|---|---|---|
| `CLANCY_OPT_FENCE_WAIT` (`+0x4FB0AD0`, spin de 64, depois `WaitOnAddress`) | Padrão ligado (`hooks.rs:17-116`) | **Já existe**: `LARP_OPT_FENCE_WAIT`, timeout de 25 ms (#5602) | Nada a portar |
| `CLANCY_FED_MAPPED` / `CLANCY_BUFOBJ_MAPPED` | Ligados. [ALEGADO, RX 7800 XT] preparing 2,4→1,4 e 1,65→1,22 ms. FED +70 MB e BUFOBJ cerca de 700 MB de VRAM | `LARP_HEAP_DIRECT` / `LARP_OBJECT_DIRECT`, opt-in | **Não ligar** (§5) |
| `CLANCY_OPT_COPY_BATCH` (`small_and_heap_send`) | Ligado | `PreludeSends` + dreno antecipado + sendprep já cobrem | Onda 2, se houver medição |
| `CLANCY_PACK_COPIES` | Ligado só em AMD ou orçamento < 10 GB. O próprio Clancy diz: "on another driver four copies in a heap of 256 KiB take what four committed would" (`cardmem.rs:720-727`) | Ausente | **Sem ganho de VRAM na NVIDIA**, segundo o próprio autor |
| `CLANCY_RESIDENCY_PRIORITY` | Ligado. Quatro camadas: HIGH para RT/DS/FG/heaps de cartão, `0x9000_0000` para UAV e GPU_UPLOAD, NORMAL para texturas de streaming, LOW para upload, readback e staging | Só o alias pool em HIGH (`poolheap.rs:926-941`). Aviso: placed resources não podem receber prioridade (`mips.rs:2671-2674`) | **Portar** (top 4) |
| `CLANCY_HEAP_AHEAD` (1.9.1, opt-in "being measured") | Views de buffer do heap examinadas numa thread própria antes do pass (`draw.rs:2079-2102`) | Ausente | Experimento: põe mais uma thread num CPU de 12T. Só depois da #5664 |
| `CLANCY_DESCRIPTOR_STRIPES` | O padrão mantém 64 travas, modos 1 e 2 com hash para 1024 e 16384 | VIEW_STRIPES ligado | Baixa |
| `CLANCY_COPY_MEMO` | Os comentários se contradizem (`descriptor/host.rs:2946` diz ligado, `:3116` diz desligado) | Ausente | Não priorizar sem medição do autor |
| `CLANCY_TEXTURE_AT_CACHE` | — | `LARP_TEXTURE_AT_CACHE` já portado, opt-in | A/B (§2.4) |
| `CLANCY_OPT_LIST_REUSE` | Ligado | Correspondente ao #4219 não verificado símbolo a símbolo | Verificar na Onda C |
| **RT: compactar as estruturas pré-construídas** (`1e5bc4b` e correções `18ac0d6`, `8a597d7`, `c479420`, `6ff8807`) | Ligado (exceto RX 9000) | **Ausente** (o `rt.rs` só compacta a pedido do título) | **Portar** (top 3) |
| 1.9.1: raios e instâncias inválidos, OMM retido pelo TLAS | — | Coberto em parte por B1/P0 (`AUDIT-DELTA.md`) | Já em B1 |

### 3.3 VODKA e derivados

- **VODKA** (`skuza-oss/vodka`): v0.7.5 de 15/12 05:57 é a última tag. Nada novo depois da nossa base.
- **vodka-rdna** (`VGLALALA`, 1.4.1-pre.3 e pre.4 de 15/12):
  - *Heap-pass helpers*: com 64 ou mais views a refazer, "half the CPU cores, 2–6" threads ajudam. Opção `LARP_HEAP_PASS_HELPERS`. Corrige a travada ao sacar a arma.
  - Change log de 32.768 entradas: **já superado** aqui pelo bitset sem trava (`descriptor/host.rs:96,363`).
  - Prioridade demand dos tradutores: **já padrão** aqui.
  - `LARP_DSTORAGE_YIELD_MS` (decompressão cede aos tradutores): **ideia ausente e barata** para CPU de 12T.
- **Whiskey 0.6.3–0.6.5** (`thelucyyferr/whiskey`, 15/12). Conteúdo de motor:
  - Barreiras de buffer com escopo em `card_constants_at`: já na v0.7.4 (`7e11294`).
  - `READ_RECORD_YIELD = 64`: já na v0.7.4 (`4d323f0`).
  - Proteção contra excesso de threads em ≤ 16T no sendprep: já existe (`sendprep.rs`, `MIN_WEIGHT` 512).
  - Correção do áudio XMA em AMD SMT: Ryzen, relevante para estabilidade, não para FPS.
  - Agility 1.620.2 embutido: já é o nosso.
  - Reversão do `MINIMIZE_MEMORY` em BLAS (+54 MB, regressão): lição útil para §5.
  - **Nenhum mecanismo de CPU novo** em relação à v0.7.5.
- **PIVO 0.1.7** (`Rayunz/PIVO`, 14–15/12): as notas, em russo, tratam de carga de texturas em velocidade, iluminação e desligar o DLSS 5. As duas últimas tocam a qualidade. Não há mecanismo de runtime documentado que se aplique. O repositório não foi lido além das notas.
- **Tequila pre-0.3.0** (`recompdev/tequila`, 15/12):
  - Correção do estado das barreiras na fila async compute: conferir contra a nossa `queues.rs`, que tem fila COMPUTE real.
  - "Changing a runtime-only option no longer invalidates the pipeline cache": a nossa v0.7.5 já tem `RUNTIME_ONLY`.
  - A v0.2.0 já documentava `LARP_KEEP_MIN_FREE_MB=2560` e pipelines retidos (94.442 PSOs em RAM), mirando 12–16 GB.
- **Não encontrados por `gh`** (404): `nerofrizzy/Whiskey`, `cuddlyblanket/larp-frontier`, `Androtim/MiniXS`. LMB e Frontier ficaram cobertos pelos espelhos locais da onda 1C (`onda1c/lmb`, `AUDIT-DELTA.md` 1C LMB). Mandy, Dilih e Beer-by-Foxhound não foram reconsultados. A v0.7.4 já adotou 7 itens do Beer (`30e05ef`).

---

## 4. Roteiro de engenharia · Onda C

### 4.1 CPU e envio (6C/12T)

**Orçamento de threads hoje [CÓDIGO + MEDIDO].** Threads do título com teto ABOVE_NORMAL em ≤ 12T (`placement.rs`, MiniXS #501), mais 4 tradutores (catálogo), 2 workers de PSO in-world, workers de DirectStorage, XMA e a thread de envio. Com a fila de PSO cheia, os 2 workers in-world ficam 100% ocupados (L1).

**C1 · Heap pass sem bloquear as irmãs.** `State::heap_buffers`, `draw.rs:6160-6200`.
- *Hoje:* `HeapPass::begin` faz `lock()` em `WHOLE_PASS` sempre que `completed < stamp`. As threads de gravação do mesmo quadro **esperam o pass inteiro**, que varre cerca de 83 mil slots e 4.100 cópias ("0.1 s at best" quando completo), e depois retornam sem fazer nada.
- *Proposta:* (a) contar o tempo de espera em `WHOLE_PASS` por quadro (contador novo, release); (b) se for relevante, portar #5664 (`claimed.fetch_max` antes da trava, `completed.fetch_max` no fim); (c) helpers do vodka-rdna para rajadas de 64 ou mais views.
- *Invariante a provar:* a regra #5504 diz que nenhuma irmã pode **pular** o pass antes de as refreshes estarem enfileiradas. Com #5664 a irmã pula mais cedo. Mostrar que a irmã não depende de estado do pass (`Picks`, refresh enfileirado na lista vencedora) antes do `ExecuteCommandLists` da vencedora. O comentário em `draw.rs:6168-6169` ("seen a frame late") já admite atraso de um quadro para escritas entre listas.
- *Testes:* `heap_pass_eight_thread_burst_admits_exactly_one_without_blocking_siblings`, mais um teste novo de ordem: irmã gravada antes do fim do pass e lista vencedora submetida depois.
- *Esforço:* 1–2 dias com análise.

**C2 · Preparing de 10–12 ms na thread de envio.**
- Dividir o `preparing` por etapa. Os contadores de `SUBMISSION_US` e `PREPARING` existem, mas `copies` dá 0,1 ms (L1/L2). Portanto, os 10 ms **não são cópias**: são passos adiados (Refresh/Fill/Run), `texture_send`, `small_send`, `heap_send` e `sparse::send`.
- Ferramenta: build `tracy` (`profile.tracy`) numa rota urbana, porque o build `diagnostics` infla o lado CPU segundo o Clancy (`24b947ff`).
- Candidatos depois da medição: #6200, #6555/#4448, #5573.
- *Invariante:* nenhum reordenamento de cópia ou barreira sem os testes de ordem de `sendprep` ("must be zero: order_violations").

**C3 · `LARP_DSTORAGE_YIELD_MS` (ideia do vodka-rdna).** Workers de DirectStorage pausam entre leituras enquanto uma thread do título espera tradução. Leituras atrasam, nunca caem nem mudam de ordem. *Onde:* `larp-hle/modules/dstorage.rs`, função `work` (1040+), com o sinal de "título esperando tradutor" que `thin.rs` já usa para a prioridade demand. *Teste:* leitura atrasada nunca reordenada. *Esforço:* 1 dia. [HIPÓTESE] reduz a disputa por núcleo em 12T.

**C4 · PGO e AVX-512.**
- O release já tem `lto = "fat"`, `codegen-units = 1` e mimalloc v3 (`Cargo.toml [profile.release]`, `apps/larp/src/main.rs:28-39`).
- `env.ps1` usa `-C target-cpu=native` (Zen 4, com AVX-512 liberado ao LLVM), enquanto `build-release.ps1:274` usa `x86-64-v3`. **Conferir qual fez o `SantVi.exe` instalado.**
- Não há nenhum caminho AVX-512 explícito. Só há detecção AVX2 em `xma.rs`, `bcpack.rs` e `safecopy.rs`.
- PGO: `-Cprofile-generate` numa rota urbana fixa, `llvm-profdata merge`, depois `-Cprofile-use`. Os pontos quentes são muito ramificados (tradutor thin, `draw.rs` bind, `shadow` lookup).
- [HIPÓTESE] PGO costuma render um dígito percentual em código Rust ramificado. Sem número para o nosso caso. Custo: um build instrumentado por mudança de código relevante.
- Trocar o alocador é **mito** aqui: já é mimalloc.

### 4.2 Boot e carga quente de PSO

**Dado [MEDIDO, L2]:** 1.895 PSOs com blob; driver com mediana de 67 µs; total com mediana de 116 ms; 276 s de CPU fora do driver contra 13,9 s no driver; 6 workers durante o hold do menu (catálogo `PIPELINE_WORKERS=6`).

**C5 · Medir antes de mexer.** O manifesto quente só pula **aquecimentos** de pipelines cujo blob existe (`manifest.rs:1-5`). Um pipeline criado para uso ainda traduz os shaders (leitura do shader cache), descreve o `HostPipeline` e só então cria com o blob. Adicionar zonas `tracy` e contadores em `pipeline/make.rs` (`Pending::make`) para separar:
1. leitura e deserialização do shader cache;
2. tradução quando o cache erra;
3. root signature;
4. leitura e hash do blob;
5. espera por tradução que outro worker faz (#4434).

Em L2 a mediana de 116 ms indica 1, 2 ou 5. **Não é o driver.**

**C6 · Portar #6202 e #1945** se o item 1 dominar.
- *Invariante:* chave de tradução e identidade de PSO inalteradas, com rejeição de entrada antiga.
- *Testes:* `v072_cache_compat.rs` e acerto na segunda execução.

**C7 · Burst do hold** (zero código): remover `PIPELINE_WORKERS=6` dá 8 workers no menu (`memory_cap` = 8 com 31 GiB; `LARP_PIPELINE_WORKERS=12` explícito também é possível se a RAM livre permitir, 1,5 GiB por worker), com `IN_WORLD=2` em jogo. [HIPÓTESE] De 6 para 8 workers o boot quente encolhe no máximo cerca de 25% no relógio, e de 6 para 12 no máximo cerca de metade, se o trabalho for paralelo e não ficar preso numa trava comum (C5 decide).

**C8 · Pipeline library.** Só depois de C5. Usar biblioteca **somente leitura**, gerada offline por versão de driver, mais blobs avulsos para o que for novo. A biblioteca inteira regravada a cada save foi abandonada pelo upstream (`blobs.rs:10-14`: 5,35 GB, 79 s). Com 67 µs por criação no driver, o teto de ganho é de cerca de 14 s de CPU por boot dividido por 6 a 8 workers.

### 4.3 Os 8 GB com DLSS-G, RR e Reflex 2

**Dado [MEDIDO, L1, FG/RR desligados]:** 6.808 de 6.904 MB no fim, pior saldo −23 MB, compartilhada até 1.040 MB.

Composição na última amostra: geometria 1.232, texturas de streaming 1.077, objetos de textura 1.072, cópias do título 761, RT 444, alias pool 388, fed heap 174, bind 157, fora de pool (driver, DLSS, swapchain, PSOs, descritores) 887. **Livres dentro dos heaps: 595 (442 nos de textura).**

Em `vram-s/VRAM-SERIES-S.md`, com XeFG: até 893 MB acima do orçamento, mediana de excesso 127–264 MB. Com FG ligado o orçamento piora, porque as superfícies e pares de FG ficam fora do pool.

Plano sem perda visual, em ordem:

| Passo | Mecanismo | Onde | Teto teórico |
|---|---|---|---|
| V1 | `TEX_BLOCK_MB` automático (32) | catálogo | Pequeno (bancada: −16 MiB de pico) |
| V2 | Compactação `Worker` (padrão v0.7.5) e porte do modo `pressure` da Sant (`f72e1d67:mips.rs`: acima do alvo, heap com ≤ 50% de ocupação a cada 8 quadros, 8 MiB / 24 vínculos por vez, `try_lock`) | `mips.rs:2730-2806` | ≤ 442 MB (livres presos medidos). Parte fica presa por recursos vivos |
| V3 | Heaps de geometria de 8 MiB com unidades de 1 MiB para < 10 GiB (`bff2f560`, `LARP_GEOMETRY_CHUNK_MB`) | `heaps.rs`, `pieces.rs` | Não medido. Geometria = 1.232 MB |
| V4 | Compactar as BLAS pré-construídas (Clancy `1e5bc4b`…) | `rt.rs` (rehydrate) | [ALEGADO] parte dos 369 MB sem compactar do Clancy. **Só estruturas que o título não atualiza**: na NVIDIA, a compactação durante update pode travar (Xid 109, `rt.rs:4056-4059`) |
| V5 | Pares de FG ociosos descartados sob pressão local (B1 P1, `86b28792`) | `dlssfg.rs` | Já em andamento |
| V6 | Prioridade de residência em camadas: quando estourar, o WDDM despeja texturas frias e upload, não RT, DS ou FG | novo `residency.rs`, só em committed e heaps | Não reduz uso. **Muda o que vai para a PCIe** |
| V7 | `--stream-budget`: **não baixar** (é qualidade). Medir quantas vezes o título baixa tetos de nível por categoria (contador novo em `pager`). Só subir se V1–V4 abrirem folga medida | `pager.rs:434-485` | — |

**Reflex 2 Frame Warp e RR:** custo de VRAM não medido aqui. Medir a diferença da linha "in no pool" com cada recurso ligado e desligado, mesma rota, antes de decidir o pacote padrão.

**Critério de aceite:** zero amostras acima do orçamento em 30 min urbanos com o pacote de vídeo-alvo, compartilhada estável (só upload e staging) e imagens equivalentes.

### 4.4 Ideias originais, a partir de funções da `ced4b07b`

1. **Pausa de compilação por demanda.** Ligar `in_world_worker_cap` (`make.rs:2716-2728`) a um sinal de CPU saturada, o mesmo do `thin` demand. Com a thread de envio ou um tradutor esperado pelo título, os workers de PSO in-world cedem (`yield`, baixam prioridade). A fila não é descartada, só adiada. Com `WAIT_PIPELINES=1`, um PSO pedido por um draw continua síncrono, sem perda visual. *Teste:* pedido de draw nunca adiado.
2. **Medidor de contenção barato.** Um contador global, em release, de tempo bloqueado por trava nomeada (`WHOLE_PASS`, MIPS, FILLING, SUBMIT_LOCK) emitido junto da linha de quadro. Hoje não há como atribuir os cerca de 30 ms fora do `preparing`.
3. **"Pronto para medir" no próprio log.** A linha de quadro já traz "N being made". Fazer o lançador ou o F9 marcar visualmente quando N > 0, para evitar outro L1.
4. **Aquecimento offline guiado.** Um passe headless (`prepare-shaders --pipelines` já existe no ecossistema, ver Tequila) com todos os threads que a RAM permitir depois de cada build que mude a identidade de tradução. Assim a primeira partida já começa com a fila vazia.

---

## 5. Mitos, armadilhas e regressões a evitar

| Afirmação | Realidade | Evidência |
|---|---|---|
| "`LARP_HEAP_DIRECT=1` (ReBAR) reduz o preparing, logo ganha FPS" | A VODKA o tornou opt-in porque **o caminho paralelo `written_sharded` mediu melhor média, 1% low e p95/p99 em 6C/12T limitado por CPU** | `heapfeed/direct.rs:62-65`, commit `2525270b` |
| "`LARP_OBJECT_DIRECT=1` é grátis com ReBAR" | O equivalente no Clancy custa cerca de 700 MB de VRAM. Nossa margem já é negativa | `clancy perf_flags.rs` (`BUFOBJ_MAPPED`), L1 |
| "`ID3D12PipelineLibrary` cortará o boot quente" | O driver gasta mediana de 67 µs por PSO com blob. 95% do tempo está fora dele | L2 (`cached_us` contra `us`) |
| "Trocar mimalloc por jemalloc ou snmalloc" | Já é mimalloc v3 com ajuste de commit | `apps/larp/src/main.rs:28-41` |
| "`CLANCY_PACK_COPIES` economiza VRAM em qualquer placa" | O próprio autor diz que na NVIDIA quatro cópias em 256 KiB ocupam o mesmo que quatro commitadas | `clancy cardmem.rs:720-727` |
| "`CLANCY_OPT_FENCE_WAIT` falta na Next" | Já existe (`LARP_OPT_FENCE_WAIT`, timeout 25 ms) | `apps/larp/src/hooks.rs:17-52` |
| "Ligar `LARP_CUT_PSO_PRELOAD` ou `LARP_WARM_SIBLINGS`" | Não fazem nada com `PRELOAD_NO_DEPTH` = `all` ou `drawn` | `make.rs:1619-1631` |
| "`LARP_COMPACT_TEXTURES=pressure` na v0.7.5" | O valor não existe ali e vira `Worker` | `mips.rs:2771-2779` |
| "As variáveis `LARP_S3_*` ainda fazem o caminho residente" | O código S3 não existe na v0.7.5 | `git grep` em `ced4b07b` |
| "Baixar o `--stream-budget` para caber nos 8 GB" | É perda de qualidade: o título baixa tetos de nível | `pager.rs:452-454` |
| "`MINIMIZE_MEMORY` em BLAS economiza VRAM" | Whiskey reverteu por regressão de +54 MB | notas Whiskey 0.6.3 |
| "Compactar BLAS em update na NVIDIA" | Risco de Xid 109 / CardWait. O flag é retirado de propósito | `rt.rs:4056-4059` |
| "Medir FPS logo após trocar o build" | L1: dois threads compilando por 30 min, 59,5 mil na fila | L1 |
| "Comparar `preparing` entre builds `diagnostics` e release" | O build diagnostics infla o CPU (Clancy `24b947ff`) | `onda1/CLANCY.md` §1.1 |
| "OMM na 5060 Ti" | Fora desta onda: muda DXIL, PSO e memória; precisa de paridade conservadora | `AUDIT-DELTA.md` §3 |
| "Mais tradutores thin = mais FPS" | Bancada 6C/12T: 10 < 6. O ponto ótimo pode ser 4 ou 6; medir | `thin.rs:1328-1335` |
| "#5664 é um porte seguro" | Substitui a regra #5504 que a nossa base mantém de propósito | `draw.rs:6169-6172` |

---

### Limites desta pesquisa

- Os logs vêm do build pré-v0.7.5 (`f72e1d67` / `bafb5076`, com o caminho S3). A distribuição do tempo de carga quente na v0.7.5 pode ser outra: C5 é a primeira tarefa.
- Nenhum binário de outro fork foi executado.
- PIVO, Mandy, Dilih e Beer só foram vistos pelas notas ou por auditorias anteriores.
- `larp-frontier`, `nerofrizzy/Whiskey` e MiniXS deram 404 no GitHub.
- A ausência de commits do upstream foi verificada por símbolos. Um porte renomeado pode ter escapado: os casos duvidosos estão marcados como "não verificado".
