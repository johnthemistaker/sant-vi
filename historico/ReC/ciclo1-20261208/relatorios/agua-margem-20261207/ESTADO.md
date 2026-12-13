# Estado da investigação da borda da água

O coordenador atualiza este arquivo a cada marco. As instruções das frentes estão em [00-BRIEFING.md](C:/ReC-relatorios/_work/agua-margem-20261207/00-BRIEFING.md).

## 07/12/2026

**04:58:** o João está jogando a CNF v1.2.2 (larp PID 24516, desde 04:56:47). A fila está pausada (`orq\pausa-fila.txt`, das 03:58), então só faço trabalho leve.

**05:0x: frentes delegadas.** As três são só de leitura: sem build e sem jogo.

| Frente | Conta e modelo | Pasta |
|---|---|---|
| A, pesquisa externa e histórico | antigravity, gemini-4-neon high | `A-pesquisa\` |
| B, tradução de shaders | js8, gpt-6.2-sol high, priority | `B-shaders\` |
| C, pipeline e recursos | snowxyd, gpt-6.2-sol high, priority | `C-pipeline\` |

A frente D (correção e validação independente) será aberta quando houver evidência de causa.

**05:05: base v1.2.3.**
- Zips conferidos contra a página da release. Pacote extraído com checagem de caminhos; 265 arquivos.
- Em relação à v1.2.2, só mudaram `larp.exe`, `configure.ps1`, `BUILD.txt` e `controls.example.ini`. O `shader-replace` é igual.
- Procedência: [PROCEDENCIA.md](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/PROCEDENCIA.md).
- Instância isolada `C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua`:
  - pronta: pacote conferido (0 divergências) e `game-dir.txt`;
  - falta: cache, a semear por cópia conferida do cache da v1.2.2 depois da partida do João;
  - falta: saves, de uma cópia controlada.
- Rodada autônoma: [rodar-agua.ps1](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/rodar-agua.ps1).
  - Recusa rodar com a pausa, com a trava ou com outro larp aberto.
  - Usa o mesmo ambiente do `launch.ps1`, mais extras.
  - Capturas `now` (meia resolução) e print da janela (resolução cheia).
  - Fecha por SC_CLOSE.

**Fato a controlar:** às 05:00:42 o `settings.ini` da v1.2.2 foi alterado em jogo, para FG 3x e uma seção `[untested]` com `lighting_quality = high`, `water_quality = high`, `desired_fps = 30` e `first_person = on`. Não se sabe o estado às 04:48, hora do print.
- **05:1x:** o João disse que o defeito "estava assim antes das configurações" e que está ajustando as opções por conta própria. É relato dele, não medição. As opções `[untested]` não são a causa, mas continuam controladas nas rodadas. Não mexo no `settings.ini` dele.

**Frente C concluída** ([RELATORIO](C:/ReC-relatorios/_work/agua-margem-20261207/C-pipeline/RELATORIO.md), [RESUMO](C:/ReC-relatorios/_work/agua-margem-20261207/C-pipeline/RESUMO.txt)). A causa segue em aberto; nada foi medido. O que se aproveita:
- **Relato #1269:** o "Native" era upscaler off, ou seja, o TAA2 do próprio jogo. Logo o halo aparece **sem DLSS/FSR do PC**, o que aponta para o pipeline do título antes do SR. Quality (1280×720) mostra o halo; Balanced (1120×624) e Performance (960×544) ficaram limpos naquele teste.
  - Além do tamanho, mudam as fases de jitter (18/23/32), o PerfQualityValue e as grades de tiles.
- **Log das 04:38**, antes do print: FG 3x, DLSS Quality M e as opções `water_quality`/`lighting_quality` em high já ativas. Valores anteriores do jogo: água 4 (Custom) e iluminação 1 (Medium). Não fica provado que o print saiu dessa coleta.
- **Border custom imediato** (tipo 3, tabela do console) vira preto transparente na tradução (`emit/sampler.rs`). Fica como pista se o passe usar esse border.
- **Hipóteses ranqueadas:**
  1. composição água/cena junto da descontinuidade (refração/SSR/máscara de meia resolução);
  2. histórico/desoclusão;
  3. visibilidade de reflexo DXR (VBuffer `41d9434155880e8a`);
  4. hazard;
  5. alias/LDS;
  6. sampler/PSO;
  7. formato;
  8. FG.
- **Chaves de A/B levantadas:**
  - imagem e upscaler: `LARP_FRAME_GENERATION`, `LARP_SHARPENING=off`, `LARP_UPSCALER`/`LARP_UPSCALER_SCALE` (inclusive valores numéricos), `LARP_DLSS_JITTER`;
  - fila, memória e cache: `LARP_ONE_QUEUE=1`, `LARP_ALIAS_SHARE=0`, `LARP_PIPELINE_BLOBS=0`;
  - shaders: `LARP_SHADER_REPLACE=0` (triagem ampla), `LARP_LEAVE_OUT`.
- **Hashes candidatos:** `d3c330847c597f3c` (máscara subaquática), `1aa247ed3653b616`, `5dc3b25986622949`, `6f225b641c5b0708`, `41d9434155880e8a`, `7c649c422f6208e4`.

**05:1x: teste do João na CNF v1.2.2, em jogo, só com DLSS.** O resultado visual é relato dele. Os tamanhos de render vêm do log `Larp-teste\logs\play.log.err` (UTC 08:02–08:12, ou seja, 05:02–05:12 local).

| Modo | Escala | Render (log) | Contorno |
|---|---|---|---|
| Ultra Quality | 0,77 | 1472×832 | **sim** |
| Quality | 0,667 | 1280×720 | **sim** |
| Balanced | 0,58 | 1120×624 | não |
| Performance | 0,5 | 960×544 | não |
| Ultra Performance | 0,333 | 640×368 | não |
| "Nativo" (DLSS a 1,0) | 1,0 | 1920×1072 | não |

- **Cruzamento com o #1269:**
  - o "off" do larp é o TAA2 do próprio jogo, que renderiza a 2/3 da saída (`settings.rs:281`), e ali o contorno também aparece;
  - o FSR Quality também mostra o contorno.
- **Leitura (inferência, não demonstrada):** o defeito segue a **faixa de escala de render** (0,667–0,77), não o backend do upscaler. Abaixo de 0,58 some, e a 1,0 também.
  - O padrão não é monotônico no tamanho. Isso sugere que o jogo escolhe um caminho (de reflexo, água ou meia resolução) conforme a escala, ou um problema numérico só nessa faixa.
- **Experimentos decisivos:**
  1. bissecção numérica com `LARP_UPSCALER_SCALE` (0,60…0,66 e 0,8…0,99);
  2. `LARP_UPSCALER=off` (TAA2 a 2/3) e FSR em Balanced, para separar escala e backend;
  3. com build `diagnostics`: lista de operações (`frame-<n>-ops.txt`) em Quality × Balanced, na mesma cena, para achar o passe que só existe, ou muda de dimensão, na faixa com defeito.
- **Também no `settings.ini` dele agora:** `reflection_quality = medium` e `global_illumination_quality = default` (`[untested]`), `upscaler_sharpening = off`, `reflex = boost`.

**Frente B concluída** ([RELATORIO](C:/ReC-relatorios/_work/agua-margem-20261207/B-shaders/RELATORIO.md), [RESUMO](C:/ReC-relatorios/_work/agua-margem-20261207/B-shaders/RESUMO.txt)). A causa segue em aberto; a auditoria foi estática.
- **Tradutor e replacements iguais nas três versões:** `crates/larp-shader` e `shaders/replace` são os mesmos objetos git em v1.2.2, v1.2.3 e `origin/main`. Logo trocar de release não muda a tradução.
- **`7c649c422f6208e4`** é o PS da composição final (tela cheia). **Oito replacements compute são de água:** volumetria de transmissão e classificadores da máscara subaquática.
- **O Sant-VI NG já tem uma correção experimental de água:** `LARP_WATER_WAVE32_FIX=1` para `1aa247…` (gerador de tiles), com o launcher `c2-agua`. Ela mira outro sintoma (mosaico) e não se liga ao contorno sem evidência.
- **A guarda legacy (0×Inf) já existe no tradutor.** A conversão RTZ para fp16 não cria Inf a partir de valor finito.
- **Hipóteses de tradução, em ordem:**
  1. tap de profundidade/máscara/SSR que cruza a silhueta;
  2. quad/derivadas depois de discard ou centroid;
  3. não finitos/limiar de Δz;
  4. LDS/Wave32;
  5. export fp16.
- **Roteiro pronto:**
  - build `diagnostics` isolado (comando na seção 1 do relatório);
  - F7/`now` para o quadro inteiro (alvos e `frame-<n>-ops.txt`);
  - bissecção por `LARP_LEAVE_OUT`/`LARP_SKIP_PIPELINES`;
  - `LARP_RECORD` com ROI;
  - `LARP_SHADER_SAVE`, que funciona sem `diagnostics`;
  - teste de PS por `LARP_SHADER_REPLACE`, com dxc e as flags do `build.rs`.

**Frente A concluída** ([RELATORIO](C:/ReC-relatorios/_work/agua-margem-20261207/A-pesquisa/RELATORIO.md), [RESUMO](C:/ReC-relatorios/_work/agua-margem-20261207/A-pesquisa/RESUMO.txt)). São relatos de terceiros, ainda não reproduzidos aqui.

**Mesmo defeito do print:** #1816, #1916, #1269, #577 e #2011.

**Defeitos diferentes, a não misturar:**
- #1417/#1515: halo contra o céu;
- #334/#817/#925/#1360: mosaico na água;
- #1406/#1456: poças/SSR;
- #1747: blocos perto de luzes.

**#577, LunaBirb** (RTX 5060, `LARP_RECORD`, 1280×720):
- o azul já está no MRT0 (RGBA16F) logo depois do 1º draw de tiled lighting: VS `25ebc92075b62822` + **PS `1cd9bc634417a981`** (`TL_PS_PBR_MATERIAL_STANDARD_42ad1e50`);
- só no **termo especular, canal azul, ~80× acima**, em pixels de classe água (`0x4100`) e árvores distantes (`0x500`) vizinhos de outra classe;
- persiste com `LARP_SHADER_REPLACE=0`, com DLSS e com FSR.

**#1816, cxy12138python** (v1.2.3, RTX 5060, FG off):
- aparece só a 1280×720, inclusive com o upscaler off;
- limpo a 1248×704 (0,652), 1344×752, 1120×624 e 960×544;
- ele diz que 1472×832 fica limpo; **o João viu o defeito em Ultra Quality (1472×832)**, e isso precisa ser medido aqui.

**#577, YaBulochka** (AMD/RADV): `Volumetric full resolution = on` eliminou a franja. Em #2011, desligar DLSS, RT, FG e `water_reflection_ssr` não resolveu.

**PR #2101** (aberto): `quad_read_guarded` em `lower.rs:~6311`. Protege leituras de quad de vizinho inativo em PS divergente. O revisor apontou que o rascunho ainda lê `isHelperLane` dentro do ramo divergente. É a pista de tradutor mais próxima.

**Correções existentes:** nenhum fork nem o Sant-VI NG corrige este contorno. A v1.2.2→v1.2.3→main não toca tradução nem shaders.

**Histórico interno:** o sintoma já tinha sido visto no aquecimento da CNF a 1280×720 Quality (`investigacao-cnf-3.9-20261205\03-RELATORIO-PARIDADE-VISUAL.md`).

## 07/12, tarde: medições na instância isolada v1.2.3 (fila liberada às 13:40)

**Preparação:**
- Pausa do João retirada às 13:40. Ele disse: "Não estou usando meu pc agora, livre para uso". O arquivo foi guardado como `orq\pausa-fila-liberada-20261207-1340.txt`.
- Semeadura conferida ([semeadura-instancia.json](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/evidencias/semeadura-instancia.json)):
  - cache: 110.876 arquivos e 7,75 GB, iguais por SHA-256;
  - blobs: 91.479 íntegros;
  - data: 26 arquivos, iguais.

**Rodadas de ajuste da reprodução:**
- **R1:** o título só aceita entrada depois de fazer todos os pipelines (106 s na 1ª abertura), então os toques em A do roteiro chegaram cedo demais. Corrigido no roteiro r2/r3, com A entre 70 e 145 s.
- **R1b:** o save mais recente (autosave das 07:16) carrega no posto, longe da água.
- **R1c:** o slot **SARC0000**, em cópia própria de dados só com ele, carrega numa casa de palafita, de dia, de frente para as ilhotas de mangue. **Esta é a cena de referência.**
- O jogo grava autosave ao carregar. Por isso cada braço parte de uma cópia nova de `data-modelo-sarc0000` ([lote-escala.ps1](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/lote-escala.ps1)).

**Métrica:** [medir-violeta.py](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/medir-violeta.py) conta pixels com B≥110, B−G≥45 e B−R≥25. A bandeira azul da cena entra como fundo legítimo.

**Resultado do A/B de escala** (FG off, DLSS, mesma cena, câmera parada; prints em resolução cheia aos 150–190 s):

| Braço | Render | Violeta, quadro inteiro (5 prints) | Inspeção visual da ROI |
|---|---|---|---|
| Quality (2 rodadas) | 1280×720 | 1453–2687; 1334–2261 | **franjas violeta** nas folhas, nas ilhotas e na grade contra a água |
| Balanced | 1120×624 | 326–702 | só a bandeira |
| 0,652 | 1248×704 | 73–749 | só a bandeira |
| Ultra Quality | 1472×832 | 88–953 | só a bandeira |

- [Comparação da ROI](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/comparacao-escala-0150.png).
- **Medido aqui:** de dia, nesta cena, o defeito aparece **só a 1280×720**. Isso confirma o relato do cxy (#1816).
- O relato do João de defeito em Ultra Quality não se reproduziu nesta cena. Ele pode depender da cena ou da noite; segue em aberto.

**Discriminadores, todos em Quality (1280×720) na mesma cena:**

| Braço | Violeta, quadro inteiro | Leitura |
|---|---|---|
| `LARP_SHADER_REPLACE=0` | 1142–1793 | **o defeito persiste**: está na tradução dos shaders do jogo, não nos replacements (igual ao LunaBirb) |
| `volumetrics_raymarch_resolution_unclamped = on` ("Volumetric full resolution") | 16–295 | **sem franjas** nas folhas e na grade contra a água, mas com enquadramento diferente (a câmera carregou atrás do personagem). Bate com o YaBulochka |

- [Comparação da ROI](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/comparacao-volfull-0150.png).
- **Leitura, ainda não demonstrada:** o contorno depende do caminho de volumetria com resolução "clamped" exatamente a 1280×720 (meia resolução 640×360). Isso é compatível com o bitfield R16_UINT 640×360 lido por `image_gather4_lz` no PS `1cd9bc634417a981`, segundo o LunaBirb.

**Incidente de privacidade (corrigido):** duas rodadas (volfull e volfull2) tiraram o print com `CopyFromScreen`. Com outra janela do João por cima do jogo, os prints pegaram a área de trabalho dele.
- Esses PNGs foram apagados na hora.
- O `rodar-agua.ps1` agora usa só `PrintWindow` (PW_CLIENTONLY|PW_RENDERFULLCONTENT) na janela do jogo, nunca a tela.

**15:0x:** build `diagnostics` da v1.2.3 no worktree `fonte\wt-agua` (branch `local/agua-margem-diag`), com target `build\target-diag` ([build-diag.ps1](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/build-diag.ps1)).

**15:0x–16:10: build diag, capturas e análise.**
- Build `diagnostics` da v1.2.3 em 3m36s. Dois commits de instrumentação na branch `local/agua-margem-diag` (worktree `fonte\wt-agua`):
  - `7b6ba01`: `LARP_SHADER_SAVE_ONLY`;
  - `9e9eeaa`: arquivo `rec` na pasta de captura liga e desliga o gravador, como o F8.
- Captura inteira em Q (`diag-q-cap`, quadro 9589) e em B (`diag-b-cap`, quadro 5776): o PS `1cd9bc…` tem as mesmas ligações nos dois modos, só com tamanhos escalados.
  - Q: bitfield 640×360 R16_UINT (s1+72), tiles 160×90 R32_UINT (s1+80), 1280×45 R16_UINT (s0+488).
  - B: 560×312, 140×78, 1120×39.
- Gravação do `1cd9bc…` (`diag-q-rec`) e `LARP_SHADER_SAVE` do PS e do VS em `medicoes\shader-save`.
- **Frente D-análise** (antigravity neon high) ([RELATORIO](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/RELATORIO.md)):
  - **O PS `1cd9bc634417a981` não pinta o violeta.** Ele só escreve a classe 0x0000 (depth EQUAL, u10=0). O violeta no MRT0 depois dele é resíduo do quadro anterior em pixels de água (0x3c00/0x4100), contrariando a atribuição do #577.
  - **Assinatura:** 739/739 pixels violeta de água estão a ≤5 px de não-água. B explode, A≈B, e a razão entre vizinhos bate com o peso bilinear de uma grade volumétrica de **480×272** (3/8 de 1280×720, com +2 px de padding em Y). Isso explica a exclusividade de 1280×720 e o efeito do "volumetric full resolution".
  - **Dois erros reais de tradução em `lower.rs`:**
    - `image_gather4*` sobre textura de inteiros emitido como `textureGather.f32` + bitcast;
    - `buffer_load_format` de uint como `bufferLoad.f32`.
  - O patch existe; não está provado que ele corrige o violeta (o escritor é um shader irmão, para a classe de água).
- **Commit experimental `5f743e1`** na `local/agua-margem-diag`, com o patch. Ainda não compilado: o João abriu o jogo às 16:11.
  - Próximo: build, depois uma abertura de aquecimento (o tradutor mudou, então todas as traduções são refeitas; chave = BLAKE3 das fontes, `shader_cache.rs`), depois a medição em Q.
  - Na medição, `LARP_SHADER_SAVE_ONLY` e `LARP_RECORD` dos candidatos `0d95a0ceb34fc6f1, 731a39171b568298, 982f3cccd5c04294, 577248728544d74b`.

**Pedido do João: FPS em 1440p Qualidade.**
- Parado (cena da palafita, FG off ou 3x): 1440p Q 25,5/28,4 FPS contra 1080p Q 27,9/28,4. O jogo fica limitado pela CPU (~28–30); com FG 3x a GPU vai a ~100% em 1440p.
- **Render 1712×960: sem contorno.**
- Dirigindo: duas tentativas por roteiro bateram (loja; carro estacionado). Descartado por não ser confiável.
- A instância de jogo **CNF v1.2.3** (`C:\Users\joaop\Projetos\CNF-v1.2.3`) está montada, conferida ([montagem](C:/Users/joaop/Projetos/CNF-v1.2.3/evidencias/montagem-instancia.json)) e já em 2560×1440 Q, a pedido dele.

**Disco:** agente delegado `disco-20261207` (snowxyd sol high).
- Lista fechada: targets do NG, npm-cache, Temp >3 dias; CNF v1.1.10/v1.1.11/v1.2.1, pacotes NG C1/C2 e VIctory-testes → S:.
- Pausou sozinho às 16:11 com a pausa do João, durante o zip da v1.1.11.

## Plano de medição (quando a fila for liberada)

Tudo na instância isolada v1.2.3, com FG off, Quality, mesma cena, câmera e hora, e prints em resolução cheia.

0. **Preparação:** semear o cache por cópia conferida do cache da v1.2.2; copiar os saves (save atual do João, em cópia controlada).
1. **R1, base:** escala 0,667 com `LARP_SHADER_SAVE`, para tentar obter o CDXIL/DXIL de `1cd9bc634417a981`. Confirmar o defeito nos prints.
2. **R2–R3, escala:** 0,652 (1248×704) e 0,77 (1472×832).
3. **R4:** `LARP_SHADER_REPLACE=0` a 0,667.
4. **R5:** `Volumetric full resolution = on` a 0,667, por settings controlado.
5. **Build `diagnostics`** da v1.2.3, pela fila. Depois a R6: `LARP_RECORD=1cd9bc634417a981` com ROI na orla, para ver os valores do MRT0 antes e depois do draw e as entradas do passe.
6. **Engenharia reversa do PS:** ISA do console × DXIL traduzido, com foco em `quad_read`, no loop escalarizado de luzes (dpp/permlane/readlane) e no `gather4` do bitfield de meia resolução.
7. **Correção:** no tradutor, em branch `local/agua-margem-*` de um worktree próprio, ou como replacement do PS. Validar com A/B na mesma cena.

## Ferramentas já verificadas no código (v1.2.3)

- **`LARP_CAPTURE=<pasta>` funciona também no build de release.**
  - Ele grava o PNG, em meia resolução, de cada quadro potência de 2.
  - Um arquivo `now` na pasta captura o quadro seguinte (`crates/larp-gpu/src/capture.rs:73-103`).
  - Os alvos e a lista de operações só saem no build com `diagnostics`.
- **`LARP_INPUT_SCRIPT=<arquivo>`:** um passo por linha, `<s>s|f<quadro> press|down|up|stick|trigger …` (`crates/larp-hle/src/modules/gameinput/script.rs:1-23`).
- **O `launch.ps1` oficial apaga todas as `LARP_*` do ambiente** (linha 40). Por isso a rodada autônoma chama o `larp.exe` direto.
- **`LARP_UPSCALER`** (`off`/`dlss`/`fsr`) e **`LARP_UPSCALER_SCALE`** (0.33–1.0) vencem o `settings.ini` (`docs/environment-variables.md:59-60`). Servem para testar a dependência de modo do #1269.

## Próximos passos

1. Ler os relatórios das frentes A, B e C.
2. Quando o João liberar a fila:
   - semear o cache da instância por cópia conferida;
   - copiar os saves (o save atual dele perto da baía, se existir, por cópia controlada);
   - fazer a 1ª rodada de reprodução com prints.
3. Build com `diagnostics` da v1.2.3, com target dir próprio, pela fila.
4. Capturar o quadro inteiro com alvos e achar o passe e o hash do shader.

## 07/12, 16:30–17:30: patch refutado, gravações dos candidatos, cena da cidade, v1.2.4

**Patch de tipos (`5f743e1`) medido e refutado.**
- Aquecimento com retradução total (`patch1-aquecer`) e medição em Q na mesma cena (`patch1-q`). Violeta no quadro inteiro: 1709 / 2219 / 1482 aos 150/160/170 s, a mesma faixa da base (1142–1793).
- Comparações: [0150](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/comparacao-patch1-0150.png) e [0170](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/comparacao-patch1-0170.png).
- **Fato:** os dois erros de tipo em `lower.rs` existem, mas **não** são a causa do contorno.
- Revertido em `2b62de6`. O diag atual (`bin-diag`, sem o patch) foi recompilado. As 29.632 entradas de cache do patch (2,26 GB) foram apagadas, com log em `evidencias\limpeza-cache-patch1.tsv`.

**Gravações dos 4 candidatos** (`0d95a0ce…` pixel; `577248…`, `731a39…`, `982f3c…` compute), em Q e em B:
- `rec4-quality` (record-toggle-5662) e `rec4-balanced` (record-toggle-6166).
- ISA/DXIL em `D-correcao\analise\cand4`. A frente D-análise (Antigravity) está com eles.

**Cena da cidade (save "70%")**, achada a pedido do João e extraída para `data-modelo-70pct`. O save atual dele não foi tocado.
- Rodada `cena70-q-70pct`: rua densa de dia, com 8,2–8,3 mil draws e **22,1–22,8 FPS** em 1080p Q com FG off.
- A janela foi fechada às 17:17:26 por fora do harness. O log diz "window closed", sem erro.
- Esta é a cena de aceitação das otimizações.

**LarpCity v1.2.4 publicada em 07/12, à tarde** (tag `00af3db`, 207 commits depois da v1.2.3, cache FULL).
- O tradutor muda (`lower.rs` +538/−208, `structure.rs`, #2233 e #2257), então **o contorno precisa ser re-testado na v1.2.4**.
- As notas da release não citam água, volumetria nem o #577/#1816.

**18:05: retomada da D-análise.** A cota do Antigravity acabou às 17:5x. O João pediu Codex, e a thread passou para js8, gpt-6.2-sol high priority ([RESUMO](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/RESUMO.txt)).
- **Fato:** o contorno já está no MRT0 **na entrada** do CS `577248…`. Em 10 quadros Q, 589–728 pixels já passavam do limiar HDR, com A=max(R,G,B); em Balanced, 0–3. `577248…` e `731a39…` só **reduzem** a contagem. `982f3c…` escreve auxiliares e não toca o MRT0.
- **Em aberto:** o escritor direto. O candidato principal é o PS `0d95a0ceb34fc6f1`: o gravador bateu no limite de cópias antes do RTV0 dele. Há outros escritores, como `348e1e8c414c7eca` e os PS de água; o DXIL de `2de553a08b3f5873` também produz a assinatura A=max(R,G,B).
- O #2257 (v_mbcnt) da v1.2.4 não é acionado pelos quatro ISAs.
- Patch de diagnóstico para a v1.2.4: `D-correcao\analise\recorder-rtv0-before-after-v1.2.4.patch` (RTV0 antes e depois do draw).
- **Próximo da água, pela fila, depois do teste andando do João:**
  1. Ver se o contorno persiste na v1.2.4 oficial (Q, sarc0000).
  2. Se persistir, montar um build diag da v1.2.4 com esse patch, mais `LARP_SHADER_SAVE_ONLY` e o gatilho `rec`.
  3. Gravar `0d95a0…`, `348e1e8c…` e `2de553a0…` em Q e B.
