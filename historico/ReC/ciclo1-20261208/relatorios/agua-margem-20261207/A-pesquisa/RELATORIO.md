# Relatório — Frente A (Pesquisa Externa e Histórico): Contorno Colorido na Borda da Água

**Data:** 2026-12-07  
**Escopo:** Relatos públicos (`larpcity/larp` e forks), histórico de código do `larp` (`v1.1.0` → `v1.2.2` → `v1.2.3` → `origin/main` + `pr/637`), forks/derivados (`clancy-larp`, `larp-amd`, `smoothlarp`, `CNF-KittyGasm`, `larp-amd-rdna2`) e histórico interno (`C:\ReC-relatorios`, `Sant-VI` 1ª geração e `Sant-VI NG`).  
**Evidência de referência (print do João):** `C:\ReC-relatorios\_work\agua-margem-20261207\evidencias\joao-20261207-044831-borda-agua-FG2x.png` (SHA-256 `A2B25E32…ABBB`).  
**Restrições respeitadas:** Somente leitura fora de `C:\ReC-relatorios\_work\agua-margem-20261207\A-pesquisa\`; nenhum build/teste/execução do jogo; rede exclusivamente anônima (`curl -A "release-inventory"`, `git ls-remote` e clones rasos `--no-checkout` apenas dentro desta subpasta).

---

## 1. Fatos Verificados

### 1.1 Caracterização objetiva do print do João e dos logs locais da v1.2.2

- **Inspeção visual do print** (`C:\ReC-relatorios\_work\agua-margem-20261207\evidencias\joao-20261207-044831-borda-agua-FG2x.png`):
  - Crepúsculo/fim de tarde com céu rosa; baía com ilhotas de mangue, orla distante e arbusto à esquerda acima da mureta de concreto.
  - Aparece uma **faixa fina azul/roxa altamente saturada** exatamente na linha de contato entre a água e as ilhotas/orla, além de **pontos/franjas azul-violetas nas frestas e silhuetas das folhas sobrepostas à água** (inclusive no arbusto junto à mureta à esquerda).
  - A superfície aberta da água, o carro, a mureta e o horizonte/edifícios contra o céu estão limpos.
  - **Detalhe factual do HUD no print:** o título da janela mostra `Americas | larp 30 fps 33.1 ms/frame 4881 draws/frame` e o overlay exibe `30 FPS FG 91 33.1 ms 1% 22` — ou seja, **FG 3x** estava ativo nesse quadro (embora o nome do arquivo diga `FG2x`).
- **Fatos de configuração do log da sessão na mesma instalação** (`C:\Users\joaop\Projetos\CNF-v1.2.2\Larp-teste\logs\play.log` e `play.log.err`, timestamps `07:56:48Z`–`08:04:19Z` = `04:56`–`05:04` BRT):
  - `console Xbox Series S`, `resolution=1920x1080`, `upscaler=dlss`, `upscaler_mode=quality`, `frame_generation=3x` (`generated_each=2`), `preset M` (`play.log.err:43,274,280`).
  - Render confirmado em Quality: `DLSS: feature made render=1280x720 output=1920x1080 perf_quality=2` (`play.log.err:274,376,383,465`).
  - Swapchain `1920x1080 format=28` (`play.log.err:42`); `static samplers: made first, in a fixed order (NVIDIA) samplers=25` (`play.log.err:16`); `host view heaps: hold 1000000 views` e `WARN host view heap: title slots past 606782 read a null slot count=1245184 end=606782` (`play.log.err:34,49`), além de `WARN unordered buffer view: the host would refuse it, left null format=39` (`play.log.err:273`).

---

### 1.2 Pesquisa externa em `larpcity/larp` — Relatos × Critérios

Todos os seis itens obrigatórios (`#1816`, `#1916`, `#1269`, `#1515`, `#1417`, PR `#637`) foram lidos na íntegra com comentários via HTML (`C:\ReC-relatorios\_work\agua-margem-20261207\A-pesquisa\cache\parsed_known.txt`, `parsed_prs.txt`). Também foram vasculhadas issues, PRs e discussões abertas e fechadas do repositório (termos: `water edge`, `shoreline`, `outline`, `halo`, `rim`, `neon`, `rainbow`, `fringe`, `foam`, `waterline`, `blue line`, `silhouette`, `NaN`/`Inf`/`HDR`, `Volumetric full resolution`, `TL_PS_PBR_MATERIAL_STANDARD`). Além da leitura textual, os prints anexados em `#1816`, `#1269`, `#1417`, `#1515` e `#577` foram baixados em `C:\ReC-relatorios\_work\agua-margem-20261207\A-pesquisa\cache\imgs\` e inspecionados visualmente contra o print do João.

**Achados-chave dos relatos (verificados):**

1. **Correção factual sobre `#1916`:** o autor da issue `#1916` é **`JaoVl`** (RTX 5060 8 GB, Windows 11, v1.1.6, DLSS Quality `1280×720 → 1920×1080`, FG off na maior parte da sessão), fechada como duplicata de `#1816` por `MariaHomeless`. O relato de **`ka1qux`** (autor do Clancy, AMD RX 7800 XT, `2560×1440`, FSR 4, FG off) é um **comentário** postado em `#1916` (2026-12-07T05:15:50Z).
2. **Descoberta crítica #1 — Isolamento por `LARP_RECORD` em `#577` (`LunaBirb`, 2026-12-06T07:07:43Z, RTX 5060 8 GB, Win 11, larp `d2a79dd`, `1280×720`):**
   - Os prints close-up de `LunaBirb` (`577_lunabirb_railing.png`, `577_lunabirb_hat.png`) e do OP `raphaelnariga` (`577_op_blue.png`) exibem **o mesmo padrão pixel a pixel** do print do João: franja azul/violeta saturada de 1–3 px em pixels de água adjacentes a objetos/vegetação e na orla distante, com água aberta e silhuetas contra o céu limpas.
   - `LunaBirb` verificou que o artefato **ocorre com DLSS e FSR** e **persiste com `LARP_SHADER_REPLACE=0`** (ou seja, nenhum dos shaders substituídos de `shaders/replace/` é necessário para produzi-lo).
   - Com `LARP_RECORD`, isolou o aparecimento exato no **primeiro draw de tiled lighting**, antes de qualquer pós-processamento ou upscaler:
     - Vertex: `25ebc92075b62822` (`VS_TiledLighting_fdbb4ddc`)
     - Pixel: `1cd9bc634417a981` (`TL_PS_PBR_MATERIAL_STANDARD_42ad1e50`)
     - Alvos: `MRT0 = R16G16B16A16_FLOAT` (cena HDR iluminada) e `MRT1 = R32_UINT` (difuso empacotado 10:10:10).
   - A franja azul já está em `MRT0` logo após esse draw. Os pixels afetados têm classe de material **`0x4100` (água)** ou **`0x500` (árvores na linha distante)**, sempre adjacentes a outra classe (nunca no primeiro plano).
   - Todas as entradas (G-buffer, profundidade, profundidade de água, normais e saídas de `2dc364df`, `940c2635`, `34fb51b8` `CS_ScreenProbes_TemporalResolve_ReflectiveCaustics`) estavam normais nesses pixels; o difuso em `MRT1` estava normal. O erro está no **termo especular, exclusivamente no canal azul** (mediana nos pixels azuis: `R=0.0005, G=0.0001, B=0.140` contra `0.0006, 0.0000, 0.0018` na água vizinha — **~80× alto**), dobrando a cada pixel ao aproximar da borda (`0.068 → 0.128 → 0.255`) e voltando ao normal no pixel de contato imediato.
   - Contagem por paridade `(x mod 2, y mod 2)` em 16 quadros deu distribuição uniforme (`18.5k–20.3k` por classe), descartando viés simples de paridade de quad.
3. **Descoberta crítica #2 — Sensibilidade exata à resolução interna `1280×720` em `#1816` (`cxy12138python`, 2026-12-07T07:57:43Z, v1.2.3 `eb85fe3`, RTX 5060 8 GB, 1080p, Series S, FG off):**
   - Teste A/B/C controlado na mesma câmera (dia, doca olhando mangues na água, `1816_cxy_cmp.png`):
     - `upscaler=off` (escala 2/3 nativa do título = `1280×720`): **presente (roxo/azul)**
     - `DLSS Quality 0.667` preset M (`1280×720`): **presente**
     - `DLSS Quality 0.667` preset K (`1280×720`): **presente** (`128 px` violetas em bordas)
     - `FSR Quality 0.667` (`1280×720`): **presente**
     - `DLSS 0.652` (`1248×704`, mesmo tier `perf_quality=2` e preset `K`): **ausente (`0 px` violetas)**
     - `DLSS 0.696` (`1344×752`): **ausente (`1 px`)**
     - `DLSS Performance 0.5` (`960×544`) e `Ultra Quality 0.77` (`1472×832`): **ausente**
   - Isso explica o comportamento de `#1269` (`sheggyskywalker`): em 1080p Series S, "Native / Upscaler off" ainda renderiza a `1280×720` (escala 2/3 interna do título), igual a DLSS/FSR Quality, enquanto Balanced (`1120×624`) e Performance (`960×544`) fogem de `1280×720`.
4. **Descoberta crítica #3 — Gatilho `Volumetric full resolution` em `#577` (`YaBulochka`, 2026-12-06T12:25:59Z, AMD RX 7600 XT RDNA3, Linux/Wine/GE-Proton 11-17 RADV, `linux-test` v1.1.7, Series S 1080p):**
   - `Volumetric full resolution = on` fez a franja azul/violeta desaparecer completamente; `off` (meia resolução) trouxe o defeito de volta.
   - Remover os 3 replacements de `CS_TransmissionVolumetrics`, aplicar PR `#519` ou PR `#432`, trocar heap 1M/2M ou desligar upscaler não mudou o defeito. *(Ressalva: `raphaelnariga` relatou em `#577` que `Volumetric full resolution = on` não resolveu no caso dele em v1.1.8, mas sua issue misturava texturas pretas/LOD/sombras e ele não confirmou a resolução/cena isolada.)*
5. **Descoberta crítica #4 — Separação rigorosa de defeitos distintos (`#1417`, `#1515`, `#1087`, `#817`/`#925`/`#334`, `#1406`/`#1456`):**
   - **`#1417` e `#1515` NÃO são o mesmo defeito do print do João.** Os prints `1417_op.png` (halo claro/rosado largo em volta de palmeiras, fio elétrico e personagem **contra o céu**, com orla limpa) e `1515_op.png` (halo verde-claro largo em volta das copas das árvores, torre e pássaros **contra o céu**, com orla limpa, que some e volta espontaneamente) mostram um halo de silhueta contra o céu, distinto da franja saturada azul/roxa/RGB restrita à água/orla.
   - **`#1087` / PR `#1039`** (objetos/vidros/máquina de chicletes brilhando arco-íris/roxo/verde no Linux RADV) foi causado especificamente por `LARP_NO_LIVE_QUADS=all` quebrando derivadas em `discard` sob RADV; corrigido em `v1.1.11-amd` (`7fa542a`).
   - **`#334`, `#817`, `#925`, `#1360` (parte água)** são **ladrilhos/mosaico quadrados escuros sobre a superfície da água** (bug de alocação/LDS em `CS_TransmissionVolumetrics_GenerateTiles` `1aa247ed3653b616` e `TV_Tiled_LocalLights` `6f225b641c5b0708`), não o contorno colorido de margem.
   - **`#2011`** (`AN-SPEA`, v1.2.2 `3a4c0c7`, RTX 3060 Ti, 1080p, noite): franjas coloridas (vermelho/verde) na borda da água à noite que **não somem com DLSS off, RT off, FG off, `water_reflection_ssr` off, nem `water_reflection_res_x` em 256 ou 2048** — descarta RT e SSR de água como causa única da família de franjas noturnas de orla.

#### Tabela 1 — Relatos públicos × Critérios de classificação

| Relato (URL) | Estado | Mesmo defeito do print? | Posição | Cor | Hora do dia | Dep. de FG | Upscaler / Modo / Render | GPU / Stack | Versão do larp |
|---|---|---|---|---|---|---|---|---|---|
| **Print do João** (`evidencias/joao-20261207-044831-borda-agua-FG2x.png`) | Referência | **Referência** | Linha de contato água–margem/ilhotas + folhas sobrepostas à água; água aberta e céu limpos | Azul/roxo saturado | Crepúsculo (céu rosa) | Não isolado (HUD mostra FG 3x: `30 FPS FG 91`) | DLSS Quality (`1280×720 → 1920×1080`, preset M) | RTX 5060 Ti 8 GB, Win 11, drv 621.40 | v1.2.2 (`3a4c0c7`) |
| **#1816 (OP `eregnn`)** (`https://github.com/larpcity/larp/issues/1816`) | Aberta | **Sim (variante noturna multicolorida)** | Orla (mangues sobre água) e estruturas do cais; água aberta limpa (`1816_op.png`) | Roxo/magenta/azul/vermelho nas árvores; verde/magenta no cais | Noite (após crepúsculo; dia normal segundo OP) | Não testado pelo OP (FG 2x via MFG Unlocker) | DLSS Ultra Quality (`1920×1080`, Series S) | RTX 3070 8 GB, Win 11, drv 621.47 | v1.2.0 (`05e5f00`) |
| **#1816 (com. `cxy12138python`)** (`https://github.com/larpcity/larp/issues/1816`) | Aberta | **Sim (idêntico)** | Vegetação e linha d'água das ilhas (`1816_cxy_cmp.png`) | Azul/violeta saturado | Dia (doca inicial) | **Independente (FG off)** | **Somente `1280×720`**: DLSS Q (M/K), FSR Q, upscaler off (2/3). **Limpo** em `1248×704`, `1344×752`, `960×544`, `1472×832` | RTX 5060 8 GB, Win 11, drv 621.01 | **v1.2.3 (`eb85fe3`)** |
| **#1916 (OP `JaoVl`)** (`https://github.com/larpcity/larp/issues/1916`) | Fechada (dup. `#1816`) | **Sim** | Linha d'água (rio encontra margem/vegetação) e objetos na orla; água limpa | Azul brilhante | Noite | **Independente** (FG off na maior parte da sessão) | DLSS Quality (`1280×720 → 1920×1080`, preset M), Series S | RTX 5060 8 GB, Win 11, drv 621.10 | v1.1.6 |
| **#1916 (com. `ka1qux`)** (`https://github.com/larpcity/larp/issues/1916`) | (em `#1916`) | **Sim (parcial / estendido em AMD)** | Contato corpo/água (pescoço), linha no rosto, linha RGB na orla à noite; estrias na água em FSR Perf | Azul-claro (pescoço), verde (rosto), RGB (orla à noite) | Dia (canal) e Noite (orla) | **Independente (FG off)** | `2560×1440`, FSR 4 (4.1.2) **Native** (pescoço/orla) e **Performance** (some pescoço, cria estrias azuis na água); varia quadro a quadro | AMD RX 7800 XT 16 GB, Win 11 | Não informada (Clancy/larp) |
| **#1269 (`sheggyskywalker`)** (`https://github.com/larpcity/larp/issues/1269`) | Fechada (`NOT_PLANNED`) | **Sim (idêntico)** | Orla e silhueta do personagem/jet ski **somente sobre a água**; contra céu/terra limpo (`1269_op.png`) | Azul saturado | Dia | **Independente** (FG on e off idênticos) | Presente em DLSS Q (`1280×720`), FSR Q (`1280×720`) e "Native/off" (`1280×720` em 1080p Series S); **some** em DLSS Balanced (`1120×624`) e Performance (`960×544`) | RTX 5060 8 GB, Win 11, drv 621.14 | v1.1.11 (`0ef11a7`) e v1.1.12 |
| **#577 (OP `raphaelnariga`)** (`https://github.com/larpcity/larp/issues/577`) | Fechada (`NOT_PLANNED`) | **Sim (idêntico na parte do contorno; issue mistura outros bugs)** | Raízes de mangue, vegetação e borda da água no canal (`577_op_blue.png`) | Azul/roxo saturado | Dia e crepúsculo/noite | Não isolado (FG não listado) | DLSS Quality (`1280×720 → 1920×1080`), Series S; OP relatou sumir em v1.1.10 (não controlado) | RTX 3060 Laptop 6 GB, Win 11, drv 616.87 | v1.1.6 (reteste v1.1.8/1.1.10) |
| **#577 (com. `LunaBirb`)** (`https://github.com/larpcity/larp/issues/577`) | (em `#577`) | **Sim (prova técnica direta)** | Pixels de água (`0x4100`) e árvores distantes (`0x500`) junto a guarda-corpo, chapéu e orla (`577_lunabirb_*.png`) | Azul saturado (especular canal B ~80× em `MRT0`) | Crepúsculo e noite (dia limpo na cena dele) | Não dependente (antes do pós/upscaler) | DLSS e FSR (`1280×720`), e **com `LARP_SHADER_REPLACE=0`** | RTX 5060 8 GB, Win 11 | `d2a79dd` (~v1.1.6/1.1.7) |
| **#577 (com. `YaBulochka`)** (`https://github.com/larpcity/larp/issues/577`) | (em `#577`) | **Sim (mesmo defeito em AMD/Linux)** | Folhagem, plantas e guarda-corpos **somente com água ao fundo**; chão/céu/interior limpos | Azul/violeta salpicado | Não restrito | Não listado | FSR 4.1.1/4.1.2 e upscaler off (1080p Series S). **Some com `Volumetric full resolution = on`**; persiste sem os 3 replacements de água | AMD RX 7600 XT (RDNA3), Linux/Proton RADV | `linux-test` (v1.1.7) |
| **#2011 (`AN-SPEA`)** (`https://github.com/larpcity/larp/issues/2011`) | Fechada (`COMPLETED`, "already known") | **Sim (variante noturna)** | Reflexos/bordas na linha d'água à noite | Vermelho/verde (franjas coloridas) | Noite | **Independente (FG off)** | Persiste com **DLSS off, RT off, FG off, `water_reflection_ssr` off, `water_reflection_res_x` 256/2048** (`1920×1080`) | RTX 3060 Ti 8 GB, Win 11, drv 621.47 | **v1.2.2 (`3a4c0c7`)** |
| **#1417 (`akkadbakkad89` + `callmejaf`)** (`https://github.com/larpcity/larp/issues/1417`) | Fechada (`NOT_PLANNED`) | **Não — defeito distinto** | Silhueta de personagem, troncos de palmeira e fios **contra o céu** (`1417_op.png`); orla limpa | Halo claro/branco-rosado difuso | Crepúsculo | Não isolado (FG 2x) | DLSS, Series S (`1910×1021` / `2560×1440`) | RTX 3070 8 GB, Win 11 | v1.1.12 |
| **#1515 (`curlysasha`)** (`https://github.com/larpcity/larp/issues/1515`) | Fechada (`NOT_PLANNED`) | **Não — defeito distinto** | Bordas de árvores, torre e pássaros **contra o céu** (`1515_op.png`); linha d'água limpa | Halo verde-claro/esbranquiçado difuso | Dia e mais forte à noite; transiente (some/volta após minimizar) | **Independente (FG off)** | DLSS Quality (`2560×1440`, Series X) | RTX 4090 24 GB, Win 11, drv 616.92 | v1.1.12 (`0890fd3`) |
| **#1484 (`dafidafidafi2-bit`)** (`https://github.com/larpcity/larp/issues/1484`) | Aberta | **Indeterminado (prov. distinto / sem print)** | "Object edges and contours" em geral (sem print; issue focou no leak de alias-pool ao trocar Reflections) | Rosa neon | Não especificado | FG 2x | Series S (misturado); sem print do contorno | RTX 5060 Ti 8 GB, Win 11 | v1.1.12 |
| **#1680 (`brunaogomes11`)** (`https://github.com/larpcity/larp/issues/1680`) | Aberta | **Parcial (nota lateral distinta)** | Linha azul na orla atribuída pelo próprio autor a `water_reflection_res_y=256` com `res_x=default` (sumiu ao resetar) | Azul | Não especificado | FSR FG 2x (outro tópico) | `1920×1080`, Series S; resto da issue é ghosting/sombras/blocos | RTX 3060 Ti 8 GB, Win 11, drv 621.47 | v1.1.11 (`0ef11a7`) |
| **#689 (`maoycat`)** (`https://github.com/larpcity/larp/issues/689`) | Fechada (`NOT_PLANNED`) | **Indeterminado (sem logs/detalhes)** | "Edge aliasing on objects in the water" | Não especificado | Não especificado | Não informado | `3068×1768` (sem specs) | Não informada | v1.1.6 |
| **#334, #817, #925, #1360** (`issues/334`, `817`, `925`, `1360`) | `#334/#817/#925` Fechadas; `#1360` Aberta | **Não — defeito distinto** | Superfície inteira da água (grade/mosaico de quadrados escuros) ou listras verticais em carros com GI Ultra | Quadrados escuros / teal; listras R/G/B em carros | Dia e noite | Independente | Vários (Quality/Balanced/Perf/Native) | RTX 4060/4070 Ti/4080/4090/5080/5090 | v1.1.6–v1.1.12 (corrigido em grande parte por `#1090` na v1.2.0) |
| **#1406, #1456, Disc. #2058** (`issues/1406`, `1456`, `discussions/2058`) | `#1406` Aberta; `#1456` Fechada | **Não — defeito distinto** | Superfície de poças/água (distorção geométrica/reflexo SSR ou cubos após crash de sombras) | Reflexo distorcido/cubos | Dia/geral | Independente (`#1406` sumiu com `water_reflection_ssr=off`) | `3440×1440` / 4K / 1440p | RTX 5080 / 4070 Ti | v1.1.12 / v1.2.x |
| **#1087 (`St5sz2Jk` + `rLTplay3r`)** (`https://github.com/larpcity/larp/issues/1087`) | Fechada (`COMPLETED`) | **Não — defeito distinto** | Vidros, lâmpadas e máquina de chicletes (brilho/feixes em cenas internas e externas) | Roxo/verde/arco-íris | Geral | Não relacionado | Corrigido por `LARP_NO_LIVE_QUADS=0` (`7fa542a`, `v1.1.11-amd`) | AMD RX 9070 XT / RX 6700, Linux/Proton RADV | v1.1.8-amd |
| **#1747 (`Bablablu`)** (`https://github.com/larpcity/larp/issues/1747`) | Aberta | **Não — defeito distinto** | Blocos pretos perto de luzes artificiais à noite e em interiores (<30 m) | Preto (blocos) | Noite / interior | Independente | 4K, DLSS Quality, Series X Ultra | RTX 4090 24 GB, Win 11 | v1.1.6–v1.2.0 |
| **`iceboerg00/larp-amd #414`** (`https://github.com/iceboerg00/larp-amd/issues/414`) | Aberta | **Provável / parcial (sem print)** | "green/blue tint on water edges" + patches pretos piscando | Verde/azul nas bordas da água | Geral | Não relacionado | Autor relata que `mirror_quality=high` + `directional_shadow_quality=low` manteve água limpa; Series S | AMD RX 6700 (RDNA2), Win 11 | `larp-amd 4.5.1` |

---

### 1.3 Histórico do código em `larpcity/larp` (`v1.1.0` → `origin/main` + `pr/637`)

Inspecionado somente-leitura no clone `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\fonte\larp` (refs: `v1.2.2 = 3a4c0c7`, `v1.2.3 = eb85fe3`, `origin/main = 018661f`, `pr/637 = 3c63b1f`, `v1.2.3-amd = 46f8f10`).

#### Detalhamento dos commits-alvo solicitados

1. **`9a42871` (`Fix water surface mosaic tiles: port Darner first_thread_init and empty-EXEC loop stall guard (#24)`)**
   - **Primeira tag:** `v1.0.10`. **Em v1.2.2:** Sim · **v1.2.3:** Sim · **origin/main:** Sim.
   - **Arquivos/linhas alterados:**
     - `crates/larp-shader/src/emit/lower.rs:6430-6527` (`Lower::first_thread_init`) e `lower.rs:6801-6818`: garante que a thread `(0,0)` de um grupo compute (ex.: `CS_TransmissionVolumetrics_Tiled`) execute inicializações constantes de LDS mesmo quando seu pixel saiu cedo (`v_cmpx_eq_u32` com `EXEC`), evitando memória compartilhada não inicializada (placas escuras na água perto de cascos/horizonte).
     - `crates/larp-shader/src/ir.rs:995-1178, 1220-1228`: guarda de stall para loops que uma wave vazia (`EXEC=0`) não abandonaria em `without_skips`.
   - **Relação com o defeito do print:** Trata **mosaico/placas escuras na superfície da água** (não o contorno azul/roxo). Já está presente na v1.2.2 onde o print do João foi tirado.

2. **`101e63b` (`Shaders: retry wave64 programs without the stall guard when they stay at 64 lanes`, PR `#142`)**
   - **Primeira tag:** `v1.1.1` / `v1.1.1-amd`. **Em v1.2.2:** Sim · **v1.2.3:** Sim · **origin/main:** Sim.
   - **Arquivos/linhas alterados:**
     - `crates/larp-shader/src/emit/mod.rs:723-746`: quando um compute wave64 em host wave32 continua preso em `WaveSize(64)` (ex.: `CS_CalcRasterClassificationListCounts` `eae3498e6553afa8` e duas variantes) por causa da guarda de `9a42871`, tenta retraduzir sem a guarda de stall (`without_stall_guard`) para evitar recusa do PSO (`E_INVALIDARG`).
     - `crates/larp-shader/src/ir.rs:709-745, 1250`: implementa `without_stall_guard`.
   - **Relação com o defeito do print:** Corrige regressão de `9a42871` em classificadores de raster em wave32. Já está presente na v1.2.2.

3. **`e7267f5` (`Shaders: the water tile generator takes each tile's list slot on its own`, PR `#1090`, autor `brunofgmag`)**
   - **Primeira tag:** `v1.2.0` (também `235cae5` em `v1.2.3-amd` e `b303146` em `iceboerg00/larp-amd`). **Em v1.2.2:** Sim · **v1.2.3:** Sim · **origin/main:** Sim.
   - **Arquivos/linhas alterados:**
     - `shaders/replace/1aa247ed3653b616.compute.hlsl:1-216` (novo arquivo): substituição manual de `water_shading:CS_TransmissionVolumetrics_GenerateTiles`. No console (wave64), uma lane eleita reserva slots de lista para a wave inteira; em wave32, as duas metades colidiam/sobrescreviam slots, gerando mosaico escuro na água (`#817`). A substituição faz cada tile vivo reservar seu próprio slot via atomic individual.
   - **Relação com o defeito do print:** Corrige o mosaico de quadrados escuros da superfície da água (`#817`), não o contorno azul/roxo. Já está presente na v1.2.2 e v1.2.3.

4. **`e6a5d54` (`Merge pull request #1691 from aptenstudio/fix/water-reflection-artifacts`, inclui commit de shader `3782be1`)**
   - **Primeira tag:** `v1.2.1`. **Em v1.2.2:** Sim · **v1.2.3:** Sim · **origin/main:** Sim.
   - **Arquivos/linhas alterados:**
     - Commit 1 (configuração/TAA): `crates/larp-hle/src/settings.rs` (118 linhas), `crates/larp-hle/src/settings/menu.rs`, `crates/larp-gpu/src/dlss.rs`, `crates/larp-game/src/settings.rs`, `docs/environment-variables.md`, `README.md` — reverte o override automático `taa=0` sob DLSS/FSR/DittoSR (restaurando o jitter da câmera do título).
     - Commit 2 (`3782be1`):
       - `crates/larp-shader/src/emit/alike.rs:61-63, 78-258, 376-377, 552-823`: estende `Alike::branches_around` com rastreamento de `makers` para alargar `CS_IrradianceCache_Shade` (`a53a7977fe762268`, 35 branches alargados) em vez de cair em aproximação half-wave.
       - `crates/larp-shader/src/emit/by_hash/whole.rs:30-36, 153-194, 198-207, 217-240`: adiciona regras `WaveWideMade`/`WaveWide` para 9 passes de reflexão/probes/sombras (`CS_DeferredFallback_Fallback/_BVH/_Voxels`, `CS_ClusterLightsWorldSpaceIntensityBased`, `CS_Gather/_Reference`, `CS_ResolveVBuffer_Voxels`, `CS_GenerateShadowMasks/_Raytraced`).
       - `crates/larp-shader/src/emit/by_hash/idle_lds_reads.rs:10-44`: adiciona `CS_TV_Tiled` (`0x5dc3b25986622949`), `TV_Tiled_LocalLights` (`0x6f225b641c5b0708`) e os dois `CS_GenerateShadowMasks*` para zerar endereço `v22` em lanes inativas antes de `ds_read2_b32`.
       - `crates/larp-shader/src/emit/by_hash.rs:584-624` e `lower.rs:1004`.
   - **Relação com o defeito do print:** Corrige quadrados de reflexão em veículos/vidros e leituras LDS inativas em `CS_TV_Tiled`/`TV_Tiled_LocalLights`, além de restaurar jitter de TAA. **Já está integralmente em `v1.2.2` e `v1.2.3`**, onde o contorno azul/roxo na borda da água continua reproduzindo.

5. **`pr/637` (`[v1.2.0] fix(water): fix volumetric water black squares, LDS idle reads, and local-light NaNs`, head `3c63b1fd`, merge-base com `origin/main` em `d241fd1`)**
   - **Estado:** Aberto (Draft). **Em v1.2.2:** Não · **v1.2.3:** Não · **origin/main:** Não.
   - **Arquivos/linhas alterados (escopo atual após `b7fff33` reverter mudanças de barreiras/copyback que causavam `Close() 0x80070057`):**
     - `crates/larp-shader/src/emit/by_hash/idle_lds_reads.rs:46-54`: adiciona `0x6f225b641c5b0708` (já presente na v1.2.1+ via `#1691`) + fallbacks `6871d6e4b3ac9a10`, `a10179ab7eda0dc3`, `926c46bab3b86bd6`.
     - `crates/larp-shader/src/emit/lower.rs:6600-6700, 6836, 6973, 9957, 10102, 10408, 10762, 10815, 15189-15800`: endurece `first_thread_init` (suporte `v_cmpx_eq_i32`, escrita multi-dword, `pre_guard`, rejeição de modificadores), remove gate `IDLE_LDS_READS` no clamp de `ds_read*` sob guarda ativa, aplica `mask_at`.
     - `crates/larp-shader/src/structure.rs:503-549, 633-692, 1212-1247, 1826-1901`: adiciona `Bools::assume` e `Structured::mask_at`/`mask_in`.
     - `shaders/replace/{6871d6e4b3ac9a10,a10179ab7eda0dc3,926c46bab3b86bd6}.compute.hlsl`: guardas `isfinite` em `group_sums`/`meet_sums`, `select(isfinite(...))` nas saídas UAV 2D, clamps em `log2`/`rsqrt`/`rcp_c`/`abs(ma)` e `light_one()`.
   - **Relação com o defeito do print:** Ataca quadrados pretos da água volumétrica e NaNs em luz local volumétrica; porém, `LunaBirb` demonstrou que o contorno azul ocorre mesmo com `LARP_SHADER_REPLACE=0` e nasce em `TL_PS_PBR_MATERIAL_STANDARD_42ad1e50`, e `YaBulochka` relatou que o contorno persiste sem os 3 shaders volumétricos. **Pode ter efeito indireto apenas se `structure.rs`/`lower.rs` (`mask_at`) alterar a tradução de `TL_PS_PBR_MATERIAL_STANDARD`**, o que não foi demonstrado.

#### Outros commits relevantes de `v1.1.0` até `origin/main` (e PRs abertos relacionados)

- **`4fc21bd` (PR `#271`, `v1.1.4+`):** `shaders/replace/e4a9f58e3acfcf7b.compute.hlsl` — projeta coordenadas de lanes do quad que erraram a caixa de decal (`CS_ProjDecalResolve_Scalarized`) para evitar derivadas com posições de mundo (quadrados pretos no chão em larguras não múltiplas de 128).
- **`7fbcda4` (`v1.1.3+`):** preserva bits `d16` em views inteiras e melhora códigos de buffer normalizados.
- **`dfd23d1` / `cd146f8` (`v1.1.9+`):** null UAV passa a ter canais float quando a view tem.
- **`0a53b79` (PR `#1293`, `v1.2.0+`), `8f45a5c`, `11db1ac`, `4e4e005`, `1903165`, `b7a19c6`, `eae4837`:** `textureLoad.i32` para views inteiras (`#471`/`#138`), atomics tipados em `R32_UINT`, classificadores UINT de sombras/raster.
- **`0d2f75b` / `214411c` (`v1.2.0+`):** descriptor join após skip por lane passa a ser wave-wide em grupos de uma console wave.
- **`a813d79` (`v1.2.0+`):** `CS_ShadowRenderTiledMiscCB` em lane pairs em wave32.
- **`d241fd1` (PR `#1640`, `v1.2.1+`):** variante `quad_mask` nunca bloqueia frame e permanece retida.
- **Note sobre `lower.rs` em `v1.2.3` (helper lanes e `quad_read`):**
  - `crates/larp-shader/src/emit/lower.rs:6489` já possui `helper_reads_own` (`[from larp/main 9d5ce7a8]` — helper lane lê próprio valor em `v_readfirstlane_b32`, igual a `LEONIDA_HELPER_OWN`).
  - `crates/larp-shader/src/emit/lower.rs:6311-6344`: `Lower::quad_read` emite `quadReadLaneAt.i32` / `quadOp.i32` **sem guarda de vizinho inativo em fluxo divergente**.
  - `TL_PS_PBR_MATERIAL_STANDARD_42ad1e50` (`1cd9bc634417a981`) e `VS_TiledLighting_fdbb4ddc` (`25ebc92075b62822`) **não têm nenhuma entrada** em `by_hash/` nem em `shaders/replace/` em `larp`, `clancy-larp` ou `iceboerg00/larp-amd`.

#### O que mudou entre `v1.2.2`, `v1.2.3` e `origin/main` que possa afetar o defeito?

- **Verificação direta via `git diff --stat`:**
  - `git diff --stat v1.2.2..v1.2.3 -- crates/larp-shader/ shaders/`: **vazio (0 arquivos alterados)**.
  - `git diff --stat v1.2.3..origin/main -- crates/larp-shader/ shaders/`: **vazio (0 arquivos alterados)**.
- Entre `v1.2.2` (`3a4c0c7`) e `v1.2.3` (`eb85fe3`, 55 commits), todas as mudanças são **Cache: NONE**: correções de launchers, input/DualSense, docs, i18n, logs, lock-striping opt-in de descritores (`b6c013d`), `b3d429e` (ordem de liberação de slot kept), `3b064ae` (drop de cache por heap), `d9259d4` (`LARP_UPSCALER=0`), `7f1a213` (trim de jitter), `2a2078f`/`6091bab`/`641bf4d`/`16a6aa1` (caminhos/avisos/`-Qstrip_debug` em `shader_replace`).
- Entre `v1.2.3` (`eb85fe3`) e `origin/main` (`018661f`, 28 commits), todas as mudanças são **Cache: NONE** de desempenho de CPU/memória/pipeline/input (`bufobj`, `regions`, `finals`, `heapfeed`, `indirect` clamp shader, `residency` WDDM, `copy_stream`, `titleviews`, `created` zero-copy, `DualSense`).
- **Conclusão factual:** **Nenhuma mudança entre `v1.2.2`, `v1.2.3` e `origin/main` toca tradução de shaders, shaders de água/iluminação ou formatos de RT HDR.** Confirmado na prática pelo relato de `cxy12138python` em `#1816`, que reproduziu exatamente o mesmo defeito na `v1.2.3` (`eb85fe3`).

---

### 1.4 Forks, derivados e PRs abertos

1. **Clancy (`ka1qux/clancy-larp`):**
   - Cópia local em `C:\ReC-relatorios\_work\clancy-larp-investigacao-20261207\fonte\clancy-larp` está em `39a7804` (`v1.1.2`, sincronizado com `larp` até `e6a5d54`).
   - Upstream verificado em `https://github.com/ka1qux/clancy-larp.git` avançou até **`28b9b44` (`v1.2.0`)**, com 6 commits novos: `8ca9ae1` (launcher update texts), `85c3457` (upstream `2d63cd7` `#1769` + `6ef5191` `#1135`), `8f5e528` (launcher hardware presets), `a4634e8` (upstream `3a4c0c7` `#1858` static samplers NVIDIA), `28b9b44` (bump 1.2.0).
   - **Nenhuma correção para contorno de água/orla.** O próprio `ka1qux` reportou sofrer do defeito em `#1916` (RX 7800 XT).
2. **`larp-amd` (`larpcity/larp` tag `v1.2.3-amd` `46f8f10` e fork `iceboerg00/larp-amd` `52b2746` / `v2026.12.06-amd-4.5.1`):**
   - Ambos possuem `e7267f5`/`235cae5`/`b303146` (water tile generator) e `70dbed6` (`TITLE_LIMIT` para o tile generator em `iceboerg00/larp-amd`), além de `LARP_NO_LIVE_QUADS` (restrito a Windows AMD em `7fa542a` no `v1.2.3-amd`, ou a 3 shaders de crash em `1b44bb3` no `iceboerg00/larp-amd`), `LARP_QUAD_LIVE` (`cacd1c6`), `heap_first_lane` (`f6954fc`, documentado no próprio `options.ini` como podendo pintar água e luzes de verde em RX 7000/9000) e PR `#61` (`unify_pixel_discards`, portado como PR `#2064` no `larpcity/larp`).
   - **Nenhuma correção específica para o contorno azul/roxo da borda da água.** A issue aberta `iceboerg00/larp-amd#414` relata inclusive "green/blue tint on water edges" em RX 6700.
3. **Outros forks públicos mais ativos/estrelados verificados:**
   - `a76374915-coder/smoothlarp` (`zyanth-v1.1.12`, `7c63245`): focado em apresentação HDR10 PQ e pacing de FG; sem correções de água/contorno.
   - `hawttawtyprincess/CNF-KittyGasm` (`930b8f0`, `v1.0.5`/`v1.0.6`): portou `FINITE_MUL` (PR `#1511`, otimização de `v_mul_legacy_f32`), clima dinâmico, otimizações de `finals`/descritores; sem correção para contorno de água.
   - `TrinityForever15/larp-amd-rdna2` (`rdna2`, `354ae05`): focado em estabilidade RDNA 2 / `LARP_RT=off`; sem correção de contorno de água.
   - `ZerefDragnee1l/larp`: autor dos PRs abertos `#637`, `#1418`, `#1416`, `#521`, `#457` (e do fechado `#638`).
   - `egemego/larp`: autor do PR aberto `#2101` (`fix(shader/quad): guard divergent pixel quad reads against inactive neighbors while preserving helper lanes`).

#### Tabela 2 — Commits, PRs e correções em forks

| Origem / Ref | Estado | Versão inicial / Presença (`v1.2.2` / `v1.2.3` / `main`) | O que muda (`arquivo:linha`) | Ataca causa do print ou sintoma/outro defeito? |
|---|---|---|---|---|
| `larp` `9a42871` (#24) | Merged | `v1.0.10` · **Sim / Sim / Sim** | `emit/lower.rs:6430-6527,6801-6818`, `ir.rs:995-1228`: `first_thread_init` (porte Darner) + guarda de stall EXEC=0 | **Outro defeito** (mosaico/placas escuras na água) |
| `larp` `101e63b` (#142) | Merged | `v1.1.1` · **Sim / Sim / Sim** | `emit/mod.rs:723-746`, `ir.rs:709-745,1250`: retry wave64 sem guarda de stall em wave32 | **Outro defeito** (recusa de PSO wave64 após `9a42871`) |
| `larp` `4fc21bd` (#271) | Merged | `v1.1.4` · **Sim / Sim / Sim** | `shaders/replace/e4a9f58e3acfcf7b.compute.hlsl`: projeta lanes fora da caixa de decal para derivadas | **Outro defeito** (blocos pretos no chão em larguras não múltiplas de 128) |
| `larp` `e7267f5` (#1090) | Merged | `v1.2.0` · **Sim / Sim / Sim** | `shaders/replace/1aa247ed3653b616.compute.hlsl:1-216`: `TV_GenerateTiles` com atomic individual por tile | **Outro defeito** (mosaico escuro `#817` na superfície da água) |
| `larp` `e6a5d54` / `3782be1` (#1691) | Merged | `v1.2.1` · **Sim / Sim / Sim** | `alike.rs:61-823`, `whole.rs:30-240`, `idle_lds_reads.rs:10-44` (`CS_TV_Tiled`, `TV_Tiled_LocalLights`), `settings.rs` (reverte `taa=0`) | **Outro defeito** (quadrados de reflexão/probes wave32 + jitter TAA); contorno persiste em v1.2.2/v1.2.3 |
| `larp` `pr/637` (`3c63b1fd`) | Aberto (Draft) | Não mergeado · **Não / Não / Não** | `idle_lds_reads.rs:46-54`, `lower.rs:6600-10815`, `structure.rs:503-1901` (`mask_at`), 3 HLSL volumétricos de água (`6871d6e4`, `a10179ab`, `926c46ba`) | **Majoritariamente outro defeito** (quadrados pretos/NaNs em água volumétrica); efeito indireto de `mask_at` em `TL_PS_PBR` não testado |
| `larp` PR `#1418` (`23235ae5`, split de `#638`) | Aberto (Draft) | Não mergeado · **Não / Não / Não** | `shaders/replace/7c649c422f6208e4.pixel.hlsl:69,974-984` (`safe_log2`/`isfinite`), `b96880482a17f632.compute.hlsl:170,199,270` (`has_obj`/`rsqrt`), `c4183d3cbee28e8e.compute.hlsl:154-1035` (`has_obj`/`safe_rsqrt`/`safe_sqrt`) | **Sintoma / duvidoso p/ causa do print:** sanitiza NaNs em tonemapper/decals; porém `LunaBirb` provou que o contorno persiste com `LARP_SHADER_REPLACE=0`. (A/B positivo de `@bob12345567544533` foi sobre o PR mega `#638` inteiro, não isolado em `#1418`.) |
| `larp` PR `#1416` (`9bce384d`, split de `#638`) | Aberto (Draft) | Não mergeado · **Não / Não / Não** | `crates/larp-gpu/src/dlss.rs` (sanitiza jitter/mv_scale/exposure) e `nis/NIS_Scaler.h` (NaN/Inf/FP16 em HDR linear) | **Não ataca a causa do print** (defeito ocorre sem DLSS e sem NIS, e já existe em `MRT0` antes do upscaler) |
| `larp` PR `#638` | Fechado (dividido) | Não mergeado · **Não / Não / Não** | Bundled: `#1416` + `#1418` + `#1570` (`TextureCubeArray`, `d16`, `v_cvt_*_f16` NaN, cmp sample ch0, `LOOP_LIMIT=512`) + HDR10 PQ + 3D mip-tail + `byteviews` | **Candidato indireto:** A/B em RTX 5070 (`@bob12345567544533`) relatou sumir contorno roxo/azul de `#577`; se real, a parcela de `lower.rs` (`#1570`) merece atenção além de `#1418` |
| `larp` PR `#2101` (`egemego`) | Aberto | Não mergeado · **Não / Não / Não** | `crates/larp-shader/src/emit/lower.rs:6312-6400`: `quad_read_guarded` protege `quadReadLaneAt`/`quadOp` em pixel shaders divergentes contra vizinho inativo | **Candidato plausível à causa (com bug no draft atual):** revisor apontou que a sonda `quad_pick(isHelperLane)` ainda lê lane inativa; conceito alinha diretamente à pista #1 de `LunaBirb` |
| `larp` PR `#521` (`a9acc333`) | Aberto (Draft) | Não mergeado · **Não / Não / Não** | 14 compute replacements (wave32 reductions, barreiras ScreenProbes, `QuadReadLaneAt` em `2561af95`, NaNs decals/sombras) | **Outro defeito / periférico** (substituições compute; contorno persiste com `LARP_SHADER_REPLACE=0`) |
| `larp` `7fa542a` (PR `#1039`) / `iceboerg` `1b44bb3` | Em `v1.2.3-amd` / `larp-amd` | `v1.1.11-amd` · **Não no NVIDIA main** | `emit/mod.rs`: `LARP_NO_LIVE_QUADS` restrito a Windows AMD (ou 3 shaders de crash no `iceboerg`) | **Outro defeito** (arco-íris em vidros/lâmpadas sob RADV, `#1087`) |
| `clancy-larp` `28b9b44` (`v1.2.0`) | Fork externo | — | Sync upstream até `3a4c0c7` (`#1769`, `#1858`) + VRAM/heaps/launcher | **Nenhuma correção** para contorno na água |
| `Sant-VI NG` `a5da77b` (`by_hash/water.rs`) | Branch C2 local | — | `LARP_WATER_WAVE32_FIX=1`: reescreve alocações de `TV_GenerateTiles` (`1aa247ed3653b616`) em binário GFX10 | **Outro defeito** (mosaico escuro); relatório U explicitou que o azulado tem outra causa |

---

### 1.5 Histórico interno (`C:\ReC-relatorios` e `C:\Users\joaop\Projetos\Sant-VI`)

- **Sant-VI 1ª geração (`mandy`/`darner`/`VIctory`/`leonida`):**
  - `C:\Users\joaop\Projetos\Sant-VI\docs\quadrados-na-agua.md`: documenta a solução `paired lanes` (do `VI-BR-PORT`, `VICTORY_WAVE_PAIRED_FOR`) para `CS_TransmissionVolumetrics_Tiled_LocalLights` (`6f225b641c5b0708`), referente a **blocos escuros 16×16** em volta de marcadores/lanchas — defeito distinto.
  - `C:\ReC-relatorios\_work\organizacao-disco-20261205\preservado\sant-vi-exp-K-check-s-nao-rastreados\d3d12\docs\switches.md`:
    - `LEONIDA_HELPER_OWN` (`switches.md:314`): pixel shader helper lane lê próprio valor em `first_lane` — **já existe no `larp`** como `helper_reads_own` (`lower.rs:6489`, oriundo de `larp/main 9d5ce7a8`).
    - `LEONIDA_AMBIENT_MAGENTA`/`GREEN`/`BLUE` (`switches.md:131-134`): filtro cosmético pós-resolve para lixo colorido de probes quando RT está **desligado** — esconde sintoma de outro caminho.
    - `LEONIDA_REFLECT_MOST=0.5`, `LEONIDA_COMPOSE_NAN`, `LEONIDA_NAN_SCRUB` / `LEONIDA_NAN_EXACT` (`switches.md:200,400,474,742-744`): sanitizadores gerais de NaN/Inf/reflexo, nenhum especificamente registrado para contorno azul/roxo na linha d'água.
  - `C:\Users\joaop\Projetos\Sant-VI\docs\HANDOFF.md:136-195`: registra manchas no pescoço (lacuna de depth), olhos branco-azulados, carros verdes, pontinhos em paredes — **nenhum registro específico da faixa azul/roxa de orla na 1ª geração**.
- **Sant-VI NG e investigações CNF (`C:\ReC-relatorios\_work\`):**
  - `C:\ReC-relatorios\_work\investigacao-cnf-3.9-20261205\03-RELATORIO-PARIDADE-VISUAL.md:64-73`, `sub-01-visual-shaders-hooks.md:190-195` e `C:\ReC-relatorios\_work\sant-vi-ng-c2-investigacao-20261206\10-HISTORICO-PROBLEMAS-CONHECIDOS.md:71`: já registravam **"Água e vegetação azuladas"** durante o aquecimento CNF (`093710`, que rodou em **`1280×720` Quality** após troca no F10, enquanto `cnf-padrao` rodou em `960×544` Performance — coincidindo exatamente com a descoberta de `#1269`/`#1816`!). Sem print sincronizado naquela época, ficou marcado como indeterminado.
  - `C:\ReC-relatorios\_work\sant-vi-ng-c2-impl-20261206\frente-U\RELATORIO-U.md:17,45`: o patch `a5da77b` (`by_hash/water.rs`, `LARP_WATER_WAVE32_FIX=1`) cobre apenas `TV_GenerateTiles` (blocos escuros) e já ressalvava: *"[H] O azulado conjunto pode ter outra causa"*.
  - `C:\ReC-relatorios\_work\larp-releases-pos-v1.1.11-20261206\ANALISE-v1.2.md:43`: listou `#1816` (contornos neon) como problema visual aberto na v1.2.0.
  - `C:\Users\joaop\Projetos\Sant-VI\NG\repo` (`5302f7e`): não contém correção para esse defeito.

---

## 2. Hipóteses (com critérios de confirmação e refutação)

### H1 — Erro de tradução dentro de `TL_PS_PBR_MATERIAL_STANDARD_42ad1e50` (`1cd9bc634417a981`) em bordas de classe/profundidade (mais forte)
- **Mecanismo proposto:** Conforme evidência de `LunaBirb` em `#577`, o pixel shader traduzido do primeiro draw de tiled lighting gera um termo especular azul ~80× maior que o esperado (`MRT0 R16G16B16A16_FLOAT`) em pixels de água (`0x4100`) e folhagem distante (`0x500`) vizinhos a outra classe. Dentro dele, há dois sub-mecanismos principais compatíveis com as evidências externas:
  - **H1a (Semântica de wave/quad/helper lanes em fluxo divergente):** o loop escalarizado de luzes locais (`s_or_saveexec`, `dpp8`, `row_mirror`, `v_permlanex16`, `v_readlane`) ou trocas `quad_read` em fronteiras de classe lê lixo de lanes inativas/helper (cf. `lower.rs:6311` sem guarda e PR `#2101`).
  - **H1b (Upsample dependente de resolução / `reflective-caustics` ou `volumetrics` meia-resolução):** `image_gather4_lz` sobre o bitfield `640×360 R16_UINT` (exatamente metade de `1280×720`) + loads ponderados por profundidade ou o upsample de volumetria meia-resolução (cf. `YaBulochka` com `Volumetric full resolution = on` e `cxy12138python` com `1280×720` vs `1248×704`). A razão de o canal azul dobrar por pixel (`0.068 → 0.128 → 0.255`) encaixa num erro de peso/normalização ou fator de escala de textura dependente de resolução/paridade de froxel.
- **Confirma H1:** Captura `LARP_RECORD` em `1cd9bc634417a981` na cena da baía do João mostrando o azul já em `MRT0` com `LARP_SHADER_REPLACE=0`; e/ou tradução corrigida de `1cd9bc634417a981` removendo o contorno sem mudar resolução.
- **Refuta H1:** `MRT0` após `1cd9bc634417a981` sair limpo na cena do João e o contorno aparecer apenas em um passe posterior (ex.: pós-processamento ou tonemapper `7c649c422f6208e4`).

### H2 — Gatilho geométrico/de dimensão exata em `1280×720` (interação com grade meia-resolução `640×360` / `Volumetric full resolution`)
- **Mecanismo proposto:** A divisão da resolução interna `1280×720` por 2 (`640×360`) ou por tiles 8×8/16×16 (`160×90` exato, sem resto, enquanto `1248×704 → 156×88` e `1120×624 → 140×78` — nota: `720 / 16 = 45` é **ímpar** em tiles de 16 px, ao passo que `704/16 = 44`, `752/16 = 47`, `544/16 = 34`, `832/16 = 52`! E `360/8 = 45` também é ímpar!) ou alguma razão de dimensão/alinhamento dispara o caso degenerado no upsample/reconstrução de borda da água ou no froxel volumétrico.
- **Confirma H2:** Na máquina do João (v1.2.2/v1.2.3, mesma câmera na baía, crepúsculo), o contorno aparece em `LARP_UPSCALER_SCALE=0.667` (`1280×720`), some em `0.652` (`1248×704`) e `0.58` (`1120×624`), e/ou some ao ligar `Volumetric full resolution = on`.
- **Refuta H2:** O contorno persistir igualmente em `1248×704` (`0.652`), `1472×832` (`0.77`) e `Volumetric full resolution = on` na mesma cena/câmera/hora do dia (o que se alinharia aos relatos noturnos `#1816` OP em Ultra Quality e `#1916` `ka1qux` em 1440p).

### H3 — NaN/Inf nos shaders de substituição (`#1418`: `7c649c422f6208e4.pixel`, `b96880482a17f632`, `c4183d3cbee28e8e`) ou em outra parte de `#638` (`#1570` `lower.rs`)
- **Mecanismo proposto:** `cxy12138python` sugeriu `#1418` como explicação, e `@bob12345567544533` relatou que o PR mega `#638` eliminou contornos roxos/azuis de `#577` em RTX 5070.
- **Tensão forte já verificada:** `LunaBirb` demonstrou que o contorno azul sobrevive a **`LARP_SHADER_REPLACE=0`**, o que **refuta** `#1418` como causa raiz exclusiva (já que `#1418` só edita 3 arquivos em `shaders/replace/`). Se `#638` de fato removeu o defeito na RTX 5070, o candidato real dentro de `#638` seria a parte de `crates/larp-shader/src/emit/lower.rs` (hoje isolada em `#1570`, fechado: `TextureCubeArray`, `d16`, `v_cvt_*_f16` NaN, canal 0 em comparison sample, `LOOP_LIMIT=512`), e não `#1418`.
- **Confirma H3:** `LARP_SHADER_REPLACE=0` eliminar o contorno na cena do João (contradizendo `LunaBirb`), ou testar apenas os 3 DXIL do `#1418` eliminá-lo.
- **Refuta H3:** O contorno permanecer inalterado com `LARP_SHADER_REPLACE=0` (confirmando `LunaBirb` e descartando `#1418`).

### H4 — Dois defeitos superpostos (orla azul/violeta diurna/crepuscular de `1280×720` vs franjas neon/RGB noturnas em múltiplas resoluções)
- **Mecanismo proposto:** Os dados de `cxy12138python` (dia, some fora de `1280×720`) vs `#1816` OP (noite, Ultra Quality, neon roxo/vermelho/verde) e `ka1qux` (`2560×1440` FSR Native/Perf, linha RGB noturna + pescoço) podem representar ou (a) o mesmo bug de `TL_PS_PBR_MATERIAL_STANDARD` com sensibilidade à resolução variável conforme iluminação noturna/exposição, ou (b) dois defeitos distintos na borda da água (um de `TL_PS_PBR_MATERIAL_STANDARD`/volumetrics e outro de luzes locais/reflexos noturnos).
- **Confirma H4:** `1248×704` limpar a cena de dia/crepúsculo, mas o contorno neon voltar à noite na mesma câmera em `1248×704`/`1472×832`.
- **Refuta H4:** O mesmo controle (`1248×704` ou `Volumetric full resolution = on` ou fix em `TL_PS_PBR_MATERIAL_STANDARD`) limpar igualmente dia, crepúsculo e noite.

---

## 3. Experimentos Propostos (ordenados por custo/poder discriminatório; executar somente quando o João NÃO estiver jogando)

| Ordem | Experimento (uma variável por vez, mesma câmera/save na baía ao crepúsculo/noite) | Variáveis / Configuração | Custo | O que decide |
|---|---|---|---|---|
| **1** | **Controle de base + FG off + `[untested]` default** | `v1.2.2` ou `v1.2.3`, `series-s.cmd`, `1920×1080`, `upscaler=dlss`, `upscaler_mode=quality` (`1280×720`), **`frame_generation=off`**, `water_quality`/`lighting_quality` default | Baixo (2 min, Cache: NONE) | Descarta FG 2x/3x e `[untested]` na máquina do João; fixa linha de base limpa. |
| **2** | **Varredura de resolução interna (`1280×720` vs vizinhos)** | Mesmo cenário, FG off, `LARP_UPSCALER=dlss`, testar `LARP_UPSCALER_SCALE=0.667` (`1280×720`) vs `0.652` (`1248×704`) vs `0.58` (`1120×624`) vs `0.77` (`1472×832`) | Baixo (5 min, Cache: NONE) | Testa **H2** (descoberta de `cxy12138python`/`#1269`) em crepúsculo e noite; se `0.652` limpar, já oferece contorno operacional imediato sem rebuild. |
| **3** | **Toggle `Volumetric full resolution` + `water_reflection_ssr`** | Em `1280×720` (onde o defeito aparece), testar `Volumetric full resolution = on` vs `off`, e separadamente `water_reflection_ssr = off` | Baixo (3 min, Cache: NONE) | Testa gatilho de `YaBulochka` (`#577`) e descarta SSR (`#2011`). |
| **4** | **Desligar todos os shader replacements** | Em `1280×720` com o defeito ativo, rodar com `LARP_SHADER_REPLACE=0` | Baixo (3 min, Cache: NONE; só recria PSOs em memória) | Reproduz o controle de `LunaBirb` (`#577`) e decide **H3** (confirma ou refuta PR `#1418` e qualquer substituição em `shaders/replace/`). |
| **5** | **Captura de passe direcionada (`LARP_RECORD`)** *(exige build `--features diagnostics`)* | `LARP_RECORD=25ebc92075b62822,1cd9bc634417a981,2dc364df5d3278b8,940c2635dc1312f4,34fb51b8a0312e82` + `LARP_RECORD_CROP` sobre a orla na cena do João | Médio (1 build diag + 1 captura curta) | Confirma **H1** localmente: prova se o azul/roxo da cena do João já está em `MRT0` (`R16G16B16A16_FLOAT`) logo após `TL_PS_PBR_MATERIAL_STANDARD_42ad1e50`, e captura todas as entradas do passe. |
| **6** | **A/B de tradução: guarda de `quad_read` (baseado em PR `#2101` corrigido)** *(build de teste)* | Aplicar guarda segura de `quad_read` (capturando `isHelperLane` antes do desvio, corrigindo o bug de revisão do `#2101`) apenas para `1cd9bc634417a981` | Médio–alto (1 tradução isolada se filtrado por hash) | Testa **H1a** diretamente sem reescrever o jogo inteiro. |

---

## 4. Pontos de Correção Candidatos (para as frentes de shader/GPU)

1. **Prioridade 1 — Auditoria da tradução de `TL_PS_PBR_MATERIAL_STANDARD_42ad1e50` (`1cd9bc634417a981`):**
   - Inspecionar o DXIL traduzido e o disassembly GCN desse shader nos 3 pontos levantados por `LunaBirb` (`#577`): (i) loop escalarizado de luzes locais com reduções wave (`s_or_saveexec`, `dpp8`, `row_mirror`, `v_permlanex16`, `v_readlane`); (ii) upsample de `reflective-caustics` (`image_gather4_lz` `640×360 R16_UINT` + 4 loads ponderados por profundidade); (iii) usos de `v_mul_legacy_f32` e `quad_read` em bordas de classe material.
2. **Prioridade 2 — `Lower::quad_read` em `crates/larp-shader/src/emit/lower.rs:6311-6344` (conceito do PR `#2101`, corrigindo o defeito de revisão):**
   - Atualmente `quad_read` emite `quadReadLaneAt.i32` / `quadOp.i32` sem checar se a lane fonte do quad está ativa no bloco divergente. O PR `#2101` propôs `quad_read_guarded`, mas chamou `quad_pick(isHelperLane)` *dentro* do bloco divergente (lendo lane inativa = UB). Uma versão corrigida precisa capturar o status de helper lane em ponto convergente antes do branch.
3. **Prioridade 3 — Interação `1280×720` (`640×360`, `160×90`, `45` tiles verticais ímpares) com passes de meia-resolução (`Volumetric full resolution` / `ReflectiveCaustics`):**
   - Verificar se algum shader de upsample/classificação assume altura em tiles par ou escala fixa em `640×360` vs `1280×720` (explicando tanto `cxy12138python` quanto `YaBulochka`).
4. **Não priorizar como causa raiz (antes do Experimento 4):**
   - PR `#637` (focado em quadrados pretos de água volumétrica), PR `#1416` (DLSS/NIS, posteriores a `MRT0`) e PR `#1418` (shaders de substituição, descartados se `LARP_SHADER_REPLACE=0` mantiver o defeito como no teste de `LunaBirb`). Também **não** portar filtros cosméticos tipo `LEONIDA_AMBIENT_BLUE` da 1ª geração, que apenas mascaram o sintoma.
