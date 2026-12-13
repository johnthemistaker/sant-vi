# Contorno violeta na borda da água

## Continuação com as gravações dos quatro candidatos

**Resultado.** O contorno já está no MRT0 antes de `577248728544d74b` e de `731a39171b568298`. `982f3cccd5c04294` escreve texturas auxiliares e alimenta o primeiro compute. `0d95a0ceb34fc6f1` é o candidato a escritor direto entre os quatro que ainda falta medir. O recorder perdeu sua saída em todos os quadros úteis. A autoria, a razão causal para 1280×720 e uma eventual instrução mal traduzida seguem em aberto. O patch de tipos da primeira rodada foi refutado no jogo e revertido em `2b62de6`. Os testes futuros devem partir da v1.2.4 (`00af3db58c7dd218888584cac1f94c7232286f49`).

### Fatos verificados nas gravações

O decodificador usa o pitch de cada PRB, verifica a identidade das texturas por IDs de título **e** host e ordena os passes por submissão e posição da lista. Os números dos eventos refletem a gravação das listas e podem aparecer fora da ordem de execução. O limiar HDR deste relatório é `B > 5` e `B > 2,5 × max(R,G) + 2`. Ele é aplicado ao recorte linear RGBA16F. Os números do patch de tipos foram medidos no PNG final, com outro limiar. [Decodificador](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.py) · [Saída reproduzível](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.out.txt).

| Passe em ordem de execução no quadro Quality 5663 | Registros | Resultado |
|---|---|---|
| PS `0d95a0ceb34fc6f1` | `25405/22`, e41596, índice 68–106 | O RTV0 é o mesmo recurso do UAV do composite. A cópia de saída do RTV0 foi recusada pelo limite na linha 102. O gravador padrão só anuncia o RTV como saída. |
| CS `982f3cccd5c04294` | `25406/6`, e41592, índice 122–154 | Grava seis cópias de saídas auxiliares de 480×272. Os IDs ligam `t1+19` e `t1+25` a `t1+2` e `t1+3` de `5772…`. Nenhuma saída registrada é o MRT0. |
| CS `577248728544d74b` | `25406/7`, e41593, índice 155–170 | Antes/depois no MRT0 `t1+6`. 663→627 pixels acima do limiar, com zero novos. Em (652,437), B **57,8125→57,1875**. |
| CS `731a39171b568298` | `25406/25`, e41580, índice 174–191 | Antes/depois no MRT0 `t1+12`. 623→615, com zero novos e B **57,1875→57,1875** em (652,437). |

[Índice Quality](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-170624-rec4-quality/captura/record-toggle-5662/index.txt:68) · [Índice Balanced, mesma ordem no quadro 6167](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-170953-rec4-balanced/captura/record-toggle-6166/index.txt:66).

- Nos dez quadros Quality 5663–5672, havia **589–728** pixels acima do limiar antes de `5772…`. Cada compute reduziu essa população em todos os quadros Quality, sem introduzir novos pixels acima do limiar. Antes de `5772…`, **todos** os positivos tinham `A = max(R,G,B)` exatamente no FP16. Em Balanced 6167–6176 houve **0–3** positivos antes de `5772…`, nenhum com essa assinatura. O compute gerou um positivo isolado em 6175, removido por `731a…`. [Série por quadro](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.out.txt:3).
- Em Quality 5663, os **663/663** positivos anteriores a `5772…` têm o bit de água ligado em `t0+23`. No pico em **(652,437)**, RGBA é **(6,4922; 11,8125; 57,8125; 57,8125)**, a profundidade subjacente é 0,000606754 e a palavra de água é `0xffff`. Em **(652,435)**, água e profundidade parecidas, B = **20,9531**. Em **(653,437)**, a máscara é `0x0000`, a profundidade subjacente é zero e B = **0,3154**. O vizinho limpo na água tem 36,8594 a menos em B e 1,9453 a mais em G. As entradas empacotadas de especular do PS lidas em (652,437) tinham B de **5,11** (`t0+57`) e **8,00** (`t0+126`) na interpretação RGB9E5. Isso caracteriza o excesso. A máscara 640×360 e os tiles de luz recusados pelo gravador impedem reconstruir os pesos e os termos internos do PS nesse pixel. [Valores e profundidades](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.out.txt:27) · [Script dos inputs](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/inspect_vio_origin.py).
- A interpretação RGB9E5 da saída `982f… t1+19` na ROI dá B máximo **36,125** em Quality e **36,375** em Balanced, com zero positivos no limiar em ambos. O resultado afasta essa saída como origem direta do pico de B=57,8125 via `5772…` naquele quadro. Uma contribuição indireta, inclusive por histórico, exige rastrear o consumidor e o quadro em que aparece. [Vínculos e máximos Q/B](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.out.txt:16).
- A captura de operações Quality 9589 mostra outros escritores do MRT0, incluindo o compute `348e1e8c414c7eca` e os PS de água `2de553a08b3f5873`, `c706ecc8ef573459`, `49adec105943fef3` e `4536a8bd77616602`. O DXIL extraído do cache por assinatura de bindings para `2de553…` calcula `A = max(R,G,B)` antes da mesma multiplicação que aplica aos três canais. Isso torna os PS de água candidatos concretos. A assinatura por si só admite mais de um escritor. `cad2edef5ecea3ba` lê MRT0 e escreve uma textura f26 que aparece como entrada dos PS de água. A captura de operações é de outra rodada e serve para identificar dependências e candidatos a observar. [Draws de água](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-150003-diag-q-cap/captura/frame-9589-ops.txt:71070) · [Compute de água e bindings](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-150003-diag-q-cap/captura/frame-9589-ops.txt:58163) · [UAV de 348e…](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-150003-diag-q-cap/captura/frame-9589-ops.txt:86377) · [DXIL candidato de 2de553…](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/water_extracted/2de553a08b3f5873.dxil.ll:2879).

### ISA, DXIL e a v1.2.4

- Em `0d95…`, o caminho de saída de B termina em `0x006ba4: v_fma_f32 v13, v15, v4, v6`, `0x006c2c: v_cvt_pkrtz_f16_f32 v3, v13, v7` e `0x006c30: exp mrt0`. No DXIL salvo, `%12297 = FMad(%12273, %87, %12237)` alimenta `storeOutput.f32` de MRT0.c2. `%87` é o canal B de um `textureLoad`, e `%12237` é a parcela aditiva com guarda de multiplicação legacy. O alpha exportado em c3 segue outra expressão, terminando em uma combinação ponderada no ISA `0x006be4–0x006c10`. O DXIL entrega B em f32 à conversão do RTV, enquanto o ISA o empacota em fp16 com RTZ. Para um B finito na faixa [32,64), a diferença isolada de arredondamento fica em até **0,03125**, muito abaixo do excesso HDR observado. Os trechos pertinentes de `lower.rs` (`v_fma_f32` em 10492, `v_cvt_pkrtz_f16_f32` em 10868 e `export` em 14313 da v1.2.4) ficaram fora dos hunks alterados entre as tags. [ISA](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.isa.txt:5214) · [DXIL do B](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.dxil.ll:12952) · [DXIL dos exports](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.dxil.ll:13108).
- Os gathers `0x001338` e `0x001b94` de `0d95…` têm `Texture2D<4xU32>` e `textureGather.i32` no DXIL de `cand4`. O typed buffer é `bufferLoad.i32`. Os arquivos correspondentes em `medicoes/shader-save` datam de 17:00:52–17:00:58, durante a rodada com patch, antes da gravação rec4 feita após a reversão. O teste dessa variante produziu **1709/2219/1482** positivos nos prints de 150/160/170 s, com o contorno ainda visível. Isso refuta o patch como correção. A rota de gather inteiro da v1.2.4 continua dependente do caminho de emissão e merece confirmação com o binário da versão se voltar a ser relevante. [Gather no ISA](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.isa.txt:1151) · [Gather DXIL](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.dxil.ll:2637) · [Medição](C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-170041-patch1-q/violeta.json).
- O fix **#2257** altera `v_mbcnt_{lo,hi}_u32_b32` no `lower.rs:12238–12296` da v1.2.4. Os quatro ISAs inspecionados têm zero `v_mbcnt`. `0d95…` tem reduções `dpp8 / v_permlanex16 / v_readlane` e restaurações de EXEC. `5772…` e `731a…` têm `s_wqm_b64` em `0x20` e o DXIL usa operações wave. `982f…` tem `v_rcp_iflag_f32` em `0x265c`, cujo lowering em `lower.rs:10698` emite `1/x`; o trecho permanece igual entre as tags. A presença dessas operações identifica o que auditar depois de localizar o primeiro escritor. O **#2233** também mudou análise de dependências e estruturação, então a inspeção de `lower.rs` sozinha não certifica que a tradução de um shader inteiro continua equivalente. [Wave em 0d95…](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/0d95a0ceb34fc6f1.pixel.isa.txt:2668) · [Recíproco em 982f…](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/982f3cccd5c04294.compute.isa.txt:1947) · [Censo ISA/DXIL](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/audit4.out.txt).

### O que muda com 1280×720 e como testar a causa

O bitfield usado pelo PS muda de **640×360** para **560×312**, os tiles de **160×90×13** para **140×78×13** e a máscara de água de **1280×45** para **1120×39**. No volumétrico passamos de **480×272** para **420×236**. As escalas normalizadas em X são ambas 0,375; em Y são 0,377778 e 0,378205. O alinhamento integral de grupos 8×8 em Quality é um discriminador potencial. O excesso já aparece antes do composite desse caminho, portanto o alinhamento sozinho não demonstra a causa. O campo `c3+0x150..0x178` do PS é **idêntico em Q e B**, inclusive `640,640,1/640,1/640` nos primeiros quatro floats. Os jitters em `c4+0x60` variam entre os quadros amostrados. A hipótese de footprint/jitter de uma textura de água pode ser testada com 1280×720 nos dois modos de volumetria, mesma câmera, comparando as coordenadas e amostras no primeiro passe que criar o sinal. A observação anterior de full-res veio de outro enquadramento. [Comparação de PRBs e constantes](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/verify_rec4.out.txt:59).

Se `2de553…` for o primeiro escritor, o DXIL candidato já fornece onde bifurcar a investigação. O export B é `%2690 × FMad(%2691, %2404, %2403)`, com as guardas de zero. A parcela `%2691` vem de duas rotas, uma das quais amostra em LOD 0 com UVs selecionados (`%2621/%2622`) e passa o resultado por dois fatores. A amostra usa o trecho de tabela `%6 + 288`, correspondente a `s1+72` pela codificação de descritores. A textura nesse slot é a saída f26 de `cad2…` na captura 9589. Registrar essa entrada e os dois termos da FMad separa excesso vindo de um texel/peso de excesso na parcela aditiva. Se `348e…` for o primeiro escritor, o DXIL candidato mostra um `fadd` por canal na UAV. Para B, o delta medido deve coincidir com `%1639` nessa tradução, sujeito ao arredondamento do armazenamento. [Amostra e mistura candidata de 2de553…](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/water_extracted/2de553a08b3f5873.dxil.ll:2790) · [Adição ao UAV em 348e…](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/cand4/water_extracted/348e1e8c414c7eca.dxil.ll:1765).

1. **Base na v1.2.4.** Repetir Quality e Balanced na palafita com o mesmo save, câmera, horário e FG off. Conferir o contorno no PNG e capturar o MRT0 no mesmo intervalo de quadros. Se a release estiver limpa em Quality, isolar a mudança entre as versões antes de editar o tradutor.
2. **Localizar a primeira escrita.** Gravar `0d95a0ceb34fc6f1` sozinho, com `LARP_RECORD_FIRST=1`, crop `0.25,0.30,0.55,0.40` e `LARP_RECORD_COPIES=128`, conferindo no índice a existência de ambos os `file … target 0`. O modo abaixo permite comparar diretamente antes e depois do RTV0. Se o pico vier pronto, gravar os PS de água, em especial `2de553…`, e `348e…` em rodadas curtas. Conferir máscaras e os mesmos IDs de recurso para o pico e os vizinhos. Se o valor entrar já no primeiro escritor do quadro, estender à dependência de histórico em `cad2…`.
3. **Comparar os termos do primeiro escritor.** Em nova coleta normal, sem o modo RTV0, salvar seu CDXIL, DXIL v1.2.4, textura de classe, tiles, profundidades, constantes de GPU e texels dos footprints. Reproduzir uma lane em Quality e outra em Balanced, com os valores de antes/depois de sua instrução divergente. Só então editar o lowering da instrução demonstrada ou usar um replacement do hash que preserve o pipeline.
4. **Aceitação da correção localizada.** Comparar v1.2.4 base e modificada com cache isolado e cenas equivalentes. Exigir que a primeira escrita perca o excesso em B nos pixels de contorno, que o PNG final fique limpo em Quality e que os pixels válidos de água e da cena vizinha mantenham RGB/A e profundidade. Repetir Balanced e Quality com volumetria full-res.

**Patch entregue para diagnóstico na v1.2.4.** `LARP_RECORD_RTV0_ONLY=1` faz duas cópias frescas do RTV0 de cada draw observado, mantém as constantes e evita gastar o limite nas outras texturas desse draw. O caminho compute permanece disponível em rodadas separadas. O diff foi conferido com `git apply --check --cached`; o blob de `passrec.rs` é idêntico nas duas tags. A compilação e as barreiras em execução ainda precisam de validação. A correção visual permanece pendente da medição da primeira escrita. [Patch de diagnóstico](C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/recorder-rtv0-before-after-v1.2.4.patch).

## Análise anterior na v1.2.3

A seção abaixo documenta a rodada anterior. A hipótese de que o patch de tipos removeria o contorno foi refutada. A coincidência do perfil espacial com a grade volumétrica e a ligação causal com a resolução permanecem hipóteses.

**Escopo:** Análise offline de ISA/DXIL do PS `1cd9bc634417a981` + VS `25ebc92075b62822`, decodificação forense da gravação `record-toggle-5918` (Quality `1280×720`), comparação de bindings/dimensões entre `1280×720` (`frame-9589-ops.txt`) e `1120×624` (`frame-5776-ops.txt`), e proposta de patch localizado em `crates/larp-shader`.

**Resumo executivo das conclusões (fatos verificados vs hipóteses):**
1. **FATO (refuta atribuição de #577 ao PS `1cd9bc634417a981`):** O draw `VS 25ebc92075b62822 + PS 1cd9bc634417a981` roda com `u10 = 0`, `depth EQUAL 0`, `write 0`, `blend false`: ele **só grava pixels de classe `0x0000`** (nunca água `0x3c00`/`0x4100` nem árvores `0x0500`). Todos os **87.843** pixels gravados por `1cd9bc634417a981` em `f5919` saíram **limpos (0 violetas)**. Os **67/67 (100%)** pixels violeta extremos visíveis em `MRT0` logo após `1cd9bc634417a981` no quadro `f5920` são **resíduo preservado do fim do quadro `f5919`** (o pre-clear `f0c91b4d2578f5bf` só limpa o céu `0xffffff`), e **100% deles eram água (`d19 ∈ {0x3c00, 0x4100}`, `t0+61 == 1`) em `f5919`**; a classe `0x0500` vista no quadro seguinte é artefato de 1 quadro de defasagem quando o vento move folhagem sobre a água.
2. **FATO (assinatura numérica e espacial do estouro no canal B):** Nos **739/739 (100%)** pixels violeta de água (`B > 22` e `B > 2.2·G`) em `f5920`, todos estão a distância $L_\infty \le 5\text{ px}$ de pixels não-água (`t0+61 == 0`: dist 1 = 483, dist 2 = 185, dist 3 = 41, dist 4 = 14, dist 5 = 5, dist $\ge 6$ = **0**). Numericamente, o artefato segue uma mistura linear $(1-\alpha)\cdot\text{água} + \alpha\cdot(0,0,B_{\text{src}})$ com $B_{\text{src}} \in [94, 500]$ (mediana `201`), onde **R e G diminuem** enquanto **B explode** e **`MRT0.A` acompanha `B`** ($A \approx 1.005\cdot B$, idêntico à fórmula `A ≈ max(R,G,B)` da água limpa) e **oscila linha a linha entre quadros** (`f5919..f5926`). Na borda vertical do corrimão (`x = 662 | 663..665`, `y = 496`), a razão entre `(664,496)` e `(663,496)` ($\Delta B: 0.479$, $\Delta G: 0.441$, $\Delta R: 0.413$) bate com o peso bilinear da grade volumétrica **`480×272`** ($0.3125 / 0.6875 = 0.455$).
3. **FATO (dois bugs concretos no tradutor `crates/larp-shader/src/emit/lower.rs`):** Embora `1cd9bc634417a981` não grave pixels de água, sua tradução (e a de todos os shaders irmãos que usam os mesmos ops, inclusive o lighting de água `0d95a0ceb34fc6f1`) possui **duas divergências semânticas reais de tipagem DXIL**:
   - **`image_gather4_lz` em `R16_UINT` (`s1+72` / `t1+9`, `640×360`)** emitido como `Texture2D<4xF32>` (`0x409`) + `dx.op.textureGather.f32` + `bitcast float→i32` (`lower.rs:12944, 13358, 13483`), em vez de `Texture2D<4xU32>` (`0x405`) + `dx.op.textureGather.i32`. Todo valor `R16_UINT` não-nulo (`0x0001..0xffff`) tem expoente IEEE-754 zero (**subnormal `f32`**), além de violar D3D12/Vulkan `VUID-vkCmdDraw-None-08611`.
   - **`buffer_load_format_x` em buffer tipado de flags (`s0+32`)** emitido como `TypedBuffer<4xF32>` (`0x409`) + `dx.op.bufferLoad.f32` + `bitcast` (`lower.rs:14083–14103`), em vez de `TypedBuffer<4xU32>` + `dx.op.bufferLoad.i32`.
4. **FATO (exclusividade `1280×720`) + HIPÓTESE A CONFIRMAR:** Entre todas as 6 resoluções testadas (`1280×720` com bug; `1120×624`, `1248×704`, `1344×752`, `960×544`, `1472×832` limpas), `H/16` ímpar fica **refutado** como causa única (`1120×624 → 39` e `1344×752 → 47` também são ímpares e ficam limpos). O traço dimensional exclusivo de `1280×720` na cadeia volumétrica/água é que o alvo de raymarch volumétrico `480×272` (`3/8` arredondado a múltiplo de 4, com meia-res `240×136`) é o **único** onde todas as 4 dimensões `(480, 272, 240, 136)` são múltiplos exatos de 8 (e `480, 272` múltiplos de 16, com padding `+2 px` só em Y: `720*3/8 = 270 → 272`), além da razão exata `1280/240 = 720/135 = 16/3` na textura `240×135` fixa do pass de água `731a39171b568298`. Isso se alinha diretamente ao fato de `volumetrics_raymarch_resolution_unclamped = on` eliminar o artefato.

---

## (a) Desmontagem ISA de `PS 1cd9bc634417a981` e `VS 25ebc92075b62822`

Arquivos gerados offline (`larp.exe shader-info --disasm` e `dxc.exe -dumpbin`):
- [ps_1cd9bc634417a981.isa.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt) (`3642` instruções, `3933` linhas)
- [vs_25ebc92075b62822.isa.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/vs_25ebc92075b62822.isa.txt) (`420` linhas)
- [ps_1cd9bc634417a981.dxil.ll](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll) (`9913` linhas)
- [ps_translate.log](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_translate.log) (validado com `dxil.dll`, `LARP_SHADER_REPLACE=0`)
- [isa_dxil_audit.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/isa_dxil_audit.out.txt)

### A.1 Vertex Shader `25ebc92075b62822` (seleção de classe por depth)
- `VS 25ebc92075b62822` emite um triângulo de tela cheia com `pos.z = float(u10) / 65535.0`.
- Em `frame-9589-ops.txt` L95043 (Quality) e `frame-5776-ops.txt` L54383 (Balanced), o draw de `1cd9bc634417a981` usa `u10 = 0x0`, `depth true write 0 func 3` (`D3D12_COMPARISON_FUNC_EQUAL`), `blend false`. Logo, o PS só executa para pixels onde o buffer de classe/profundidade `out_depth` vale exatamente `0x0000` (materiais padrão/opacos).
- Os pixels de água (`0x3c00`, `0x4100`) são sombreados posteriormente por outros draws de tiled lighting — em especial `VS 72c739b61097456d (u10=0x41) + PS 0d95a0ceb34fc6f1` (`frame-9589-ops.txt` L96239; `frame-5776-ops.txt` L54445) — e pelas passagens de água/volumetria (`2de553a08b3f5873`, `731a39171b568298`, `577248728544d74b`).

### A.2 Mapa de recursos-chave no ISA de `1cd9bc634417a981`

| Recurso (`ops.txt`) | Formato / Dimensão (Q → B) | ISA (`ps_1cd9bc634417a981.isa.txt`) | Uso semântico |
|---|---|---|---|
| `s0+488` (`t0+61`) | `R16_UINT` (`f57`), `1280×45` → `1120×39` | [L308](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L308), [L321](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L321) (`image_load v6, v[2:3], s[16:23]`) | Bitmask vertical empacotado (16 linhas/texel): `x = v51`, `y = v52 >> 4`, teste `(v6 >> (v52 & 15)) & 1`. |
| `s0+32` (`t0+4`) | Typed buffer `44032 B` (B) | [L746](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L746), [L761–L768](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L761-L768) (`buffer_load_format_x v53`) | Flags por tile 16×16 (`(v53 >> 14) & 1 == 1` habilita filtro 5×5 L770–935). |
| `s1+72` (`t1+9`) | `R16_UINT` (`f57`), `640×360` → `560×312` | [L973–L1040](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L973-L1040), [L1226–L1245](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L1226-L1245) (`image_gather4_lz v[64:67]`) | Bitfield 16-bit empacotado (3 campos: `bits 0..5` ÷ 63, `bits 6..10` ÷ 31, `bits 11..15` ÷ 31) com upsample bilateral guiado por 4 loads de profundidade full-res (L1041–1044, L1236–1239). |
| `s1+80` (`t1+10`) | `R32_UINT` (`f42`), `160×90×13` → `140×78×13` | [L1796–L1865](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L1796-L1865) (`image_load` 3D) | Lista de luzes por tile 8×8: fatia `z=0` dá `[min_slice, max_slice]` (`-1` = sem luzes); fatias `z+1` dão bitmasks 32-bit de luzes. |
| `s0+968` (`t0+121`) | `R32_UINT` (`f42`), `7680×90` → `6720×78` | [L2200+](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L2200-L2260) (`image_load`) | Estruturas/índices de luzes locais por tile. |
| `s0+456` (`t0+57`) | `R9G9B9E5` (`f67`), `1280×720` → `1120×624` | [L3561–L3585](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3561-L3585) (`image_sample_lz v[28:30]`) | Radiância especular indireta (com sampler imediato `s_brev_b32 s30, 40 = 0x14000000`). |
| `s0+1008` (`t0+126`) | `R9G9B9E5` (`f67`), `1280×720` → `1120×624` | [L3587–L3590](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3587-L3590) (`image_sample_lz v[34:36]`) | Irradiância difusa indireta (sampler imediato `0x14500000`). |

### A.3 Caminho que produz o canal B em `MRT0` e `MRT1`
Em [ps_1cd9bc634417a981.isa.txt:3580–3926](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3580-L3926):
1. Combina iluminação direta (sol + loop de luzes locais) com indireta (`s0+456` especular e `s0+1008` difusa).
2. Grava **`MRT0` (`RGBA16F`)** via `v_cvt_pkrtz_f16_f32` ([L3916–3917](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3916-L3917)) + `exp mrt0 v2, v2, v3, v3 done compr vm`:
   - `MRT0.R = v14 = diffuse_R * albedo_R + specular_R`
   - `MRT0.G = v11 = diffuse_G * albedo_G + specular_G`
   - `MRT0.B = v16 = diffuse_B * albedo_B + specular_B` (**cor completa iluminada, NÃO somente especular**)
   - `MRT0.A = v9 = 0.2125*(spec_R + s0*diff_R) + 0.7154*(spec_G + s0*diff_G) + 0.0721*(spec_B + s0*diff_B)` (luminância Rec.709, [L3905–3911](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3905-L3911)).
3. Grava **`MRT1` (`R32_UINT`)** como 3 floats `10/10/10` empacotados com a irradiância difusa (usando `s_setreg_imm32_b32 hwreg(HW_REG_MODE, 2, 2), 0` em [L3894](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L3894) para arredondamento nearest-even em `v_cvt_f16_f32`).

### A.4 Censo de wave/quad/legacy/exec/interpolação no ISA
Contagens exatas de [isa_dxil_audit.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/isa_dxil_audit.out.txt):
- `v_mul_legacy_f32`: **751×**; `v_mad_legacy_f32`: **3×** (L1113, L1308, L3783); `v_fma_legacy_f32`: **0×**.
- `v_cvt_pkrtz_f16_f32`: **3×** (L3916, L3917, L3921 — somente nos exports finais).
- Wave ops: `v_readfirstlane_b32` (**28×**), `dpp8` (**9×**), `row_mirror` (**3×**), `v_permlanex16_b32` (**3×**), `v_readlane_b32` (**3×**), `s_ff1_i32_b32` (**1×**), `s_brev_b32` (**1×** em L3563).
- `exec` / branches divergentes: **39×** (`s_and_saveexec_b32`, `s_or_saveexec_b32`, `s_andn2_b32 exec_lo`, `v_cmpx_*`).
- `s_wqm*`: **0×**; `s_quadmask*`: **0×**; `v_interp_*`: **0×** (não há interpolação de atributos; só `SV_Position`).

---

## (b) Comparação ISA vs DXIL (`dxc -dumpbin`) — Divergências Semânticas

### Divergência #1 (BUG CONCRETO): `image_gather4_lz` em `R16_UINT` (`s1+72`) rebaixado como `Texture2D<4xF32>` + `textureGather.f32`

**ISA ([ps_1cd9bc634417a981.isa.txt:985–1039](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L985-L1039)):**
```asm
image_gather4_lz v[64:67], [v42,v55], s[16:23], s[28:31] dim:SQ_RSRC_IMG_2D
s_waitcnt vmcnt(0)
v_bfe_u32 v42, v64, 6, 5          ; bits 6..10 (consumo 100% inteiro)
v_bfe_u32 v55, v65, 6, 5
v_bfe_u32 v42, v66, 6, 5
v_bfe_u32 v55, v67, 11, 5         ; bits 11..15 (consumo 100% inteiro)
...
v_and_b32 v65, 63, v65            ; bits 0..5 -> v_cvt_f32_ubyte0
```
Todos os 4 VGPRs (`v64..v67`) são consumidos exclusivamente como inteiros sem sinal (também no ramo `else` L1226–1245). O descritor real em runtime (`frame-9589-ops.txt` L95043) é **`DXGI_FORMAT_R16_UINT` (`fmt=57`)**, `640×360`.

**DXIL emitido ([ps_1cd9bc634417a981.dxil.ll:2072–2082](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L2072-L2082)):**
```llvm
%1864 = call %dx.types.Handle @dx.op.createHandleFromHeap(i32 218, i32 %1863, i1 false, i1 false)
%1865 = call %dx.types.Handle @dx.op.annotateHandle(i32 216, %dx.types.Handle %1864,
        %dx.types.ResourceProperties { i32 2, i32 1033 })  ; resource: Texture2D<4xF32>  <-- ERRADO! (0x409)
%1868 = call %dx.types.ResRet.f32 @dx.op.textureGather.f32(i32 73, %dx.types.Handle %1865,
        %dx.types.Handle %1867, float %1850, float %1855, float undef, float undef, i32 0, i32 0, i32 0)
%1869 = extractvalue %dx.types.ResRet.f32 %1868, 0
%1870 = bitcast float %1869 to i32
```

**Causa no tradutor (`crates/larp-shader/src/emit/lower.rs`):**
- [lower.rs:12944](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L12944): `let int_load = !sample && !*d16 && self.image_load_read_as_int(inst);` — exclui qualquer `sample == true`, inclusive `image_gather4*` (`op == 73`).
- [lower.rs:13483](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L13483): `if *d16 || !matches!(inst.name(), "image_load" | "image_load_mip") { return false; }` — exclui `image_gather4*` e usa `dmask.count_ones()` (que é `1` em `gather4`, embora a instrução escreva 4 VGPRs).
- [lower.rs:13358](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L13358) e [lower.rs:13345](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L13345): emitem incondicionalmente `"textureGather.f32"` (e `"textureLoad.f32"` no fallback explícito de LOD).

**Risco semântico:** Além de mismatch de tipo D3D12 / Vulkan `VUID-vkCmdDraw-None-08611` (`OpTypeImage %float` sobre `VK_FORMAT_R16_UINT`, exatamente a classe de bug documentada no comentário de `lower.rs:13465–13472` para `image_load`), **todo inteiro `R16_UINT` não-nulo (`0x0001..0xffff`) tem expoente 0 como `float32` (subnormal)**, ficando vulnerável a flush-to-zero (FTZ) ou conversão indefinida em driver/hardware.

### Divergência #2 (BUG CONCRETO): `buffer_load_format_x` em buffer tipado de flags (`s0+32`) rebaixado como `TypedBuffer<4xF32>` + `bufferLoad.f32`

**ISA ([ps_1cd9bc634417a981.isa.txt:761–768](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.isa.txt#L761-L768)):**
```asm
buffer_load_format_x v53, v53, s[4:7], 0 idxen
v_lshrrev_b32 v53, 14, v53
v_and_b32 v55, 1, v53
v_cmpx_eq_u32 exec_lo, 1, v55
```

**DXIL emitido ([ps_1cd9bc634417a981.dxil.ll:1594–1599](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L1594-L1599)):**
```llvm
%1405 = call %dx.types.Handle @dx.op.annotateHandle(i32 216, %dx.types.Handle %1404,
        %dx.types.ResourceProperties { i32 10, i32 1033 })  ; resource: TypedBuffer<4xF32> <-- ERRADO!
%1407 = call %dx.types.ResRet.f32 @dx.op.bufferLoad.f32(i32 68, %dx.types.Handle %1405, i32 %1406, i32 undef)
%1408 = extractvalue %dx.types.ResRet.f32 %1407, 0
%1409 = bitcast float %1408 to i32
```

**Causa no tradutor:** [lower.rs:14083–14103](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L14083-L14103) só emite `bufferLoad.i32` quando `scalar_uint || halves`, sem verificar se os VGPRs carregados têm consumo estritamente inteiro.

### Trechos auditados e confirmados SEM divergência relevante em `1cd9bc634417a981`
- **`s0+488` (`1280×45 R16_UINT`), `s1+80` (`160×90×13 R32_UINT`), `s0+968` (`7680×90 R32_UINT`)**: todos corretamente rebaixados como `Texture*<4xU32>` (`0x405`) + `textureLoad.i32` ([DXIL L282](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L282), [L4274](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L4274), [L5001](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L5001), [L5115](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L5115)).
- **Reduções de wave (`dpp8`/`row_mirror`/`v_permlanex16`/`v_readlane`, ISA L1812–1862):** rebaixadas com fidelidade para `waveActiveOp.i32` (`UMin`, `UMax`) e `waveActiveBit.i32` (`Or`) dentro do bloco ativo ([DXIL L4286–4312](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L4286-L4312)).
- **`v_readfirstlane_b32` (28×):** protegido por `isHelperLane.i1` (`select helper, own, first`, [lower.rs:6486–6493](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L6486-L6493), [DXIL L4306–4308](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L4306-L4308)).
- **`v_mul_legacy_f32` (751×):** rebaixado via `legacy_mul` com guarda `0 * x = +0.0` ([lower.rs:5118–5129](file:///C:/Users/joaop/Projetos/CNF-v1.2.3-agua/fonte/wt-agua/crates/larp-shader/src/emit/lower.rs#L5118-L5129)).
- **`s_brev_b32 s30, 40` (ISA L3563):** corretamente dobrado (`0x14000000`) para sampler estático `s4` ([DXIL L8647](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L8647)).
- **`v_cvt_pkrtz_f16_f32` (ISA L3916–3921):** elevado para `storeOutput.f32` ([DXIL L9792–9795](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/ps_1cd9bc634417a981.dxil.ll#L9792-L9795)); diferença de arredondamento RTZ vs RNE do ROP é $\le 1$ ULP em fp16.

---

## (c) Decodificação Forense da Gravação `record-toggle-5918`

Arquivos de evidência gerados:
- [diff_f19_to_f20_class0.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/diff_f19_to_f20_class0.out.txt)
- [violet_5x5_patches.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/violet_5x5_patches.out.txt)
- [vertical_edge_663.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/vertical_edge_663.out.txt)
- [temporal_and_consts.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/temporal_and_consts.out.txt)
- [open_water_and_cbufs.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/open_water_and_cbufs.out.txt)
- [violet_physics_and_vol_ops.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/violet_physics_and_vol_ops.out.txt)

### C.1 Prova de que `1cd9bc634417a981` NÃO gera os pixels violeta
- No recorte `704×288` (`x ∈ [320, 1024), y ∈ [216, 504)`) de `f5919` → `f5920`:
  - **`d19 == 0x0000`** (todos os **87.843** pixels realmente escritos por `1cd9bc634417a981` em `f5919`): **0 pixels violeta** no `MRT0` de saída de `f5919`.
  - Entre os **1.725** pixels que eram `d19 == 0x0000` em `f5919` e mudaram para `d20 ∉ {0, sky}` em `f5920` (revelando seu valor final pós-volumetria em `m20`): **0 viraram violeta** ([diff_f19_to_f20_class0.out.txt:35](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/diff_f19_to_f20_class0.out.txt#L35)).
  - **67/67 (100%)** dos pixels violeta extremos (`B > 1` e `B > 5·max(R,G)`) presentes em `f5920-e68090-out-target-0.prb` tinham classe **`d19 ∈ {0x3c00, 0x4100}` (água)** e **`t0+61 == 1`** em `f5919`. Eles não foram tocados por `1cd9bc634417a981` em `f5920` (por causa de `depth EQUAL 0`) nem limpos por `f0c91b4d2578f5bf` (que só limpa céu), sendo portanto o `MRT0` preservado do final de `f5919`.
  - Todas as entradas de `1cd9bc634417a981` em `f5919` nesses pixels são completamente normais: ex. em `(663, 496)` (`VIO`) vs `(665, 496)` (`CLEAN`), `t0+57` especular indireta é `0x96196031` (`B=6.09`) vs `0x96416231` (`B=6.16`), `t1+9` (`640×360 R16_UINT`) é idêntico (`0x2b` em ambos!), `t0+61` é `0xffff` em ambos, e `MRT1` (difusa) em `(663,496)` é `(9.75, 33.0, 31.0)` — sem nenhum estouro em B ([open_water_and_cbufs.out.txt:60–80](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/open_water_and_cbufs.out.txt#L60-L80)). Em 48/67 violetas extremos, `bits 6..10` de `t1+9` é zero em toda a vizinhança 3×3.

### C.2 Anatomia numérica do estouro no canal B (pixels violeta vs vizinhos limpos)
Exemplo exemplar na borda vertical do poste do corrimão (`x = 662` madeira `0x0000`, `z1 = 0.006386` | `x = 663..665` água `0x3c00`, `z1 = 0.000716`, `z2 = 0.00094`):

| Pixel (`x, y`) | Classe (`f5919`) | `z1` (`t0+54`) | `MRT0.R` | `MRT0.G` | `MRT0.B` | `MRT0.A` | Observação |
|---|---|---|---|---|---|---|---|
| `(662, 496)` | `0x0000` (poste) | `0.006386` | `0.54` | `0.72` | `0.83` | `1.82` | Madeira limpa |
| **`(663, 496)`** | **`0x3c00` (água)** | **`0.000716`** | **`4.21`** | **`8.83`** | **`48.91`** | **`49.19`** | **Violeta: R/G caem 13%, B +32.08, A ≈ B** |
| **`(664, 496)`** | **`0x3c00` (água)** | **`0.000716`** | **`4.59`** | **`9.56`** | **`32.19`** | **`32.34`** | **Violeta: R/G caem 5%, B +15.36, A ≈ B** |
| `(665, 496)` | `0x3c00` (água) | `0.000715` | `4.86` | `10.14` | `16.83` | `16.88` | Água limpa |
| `(663, 497)` | `0x3c00` (água) | `0.000718` | `4.84` | `9.86` | `16.67` | `16.72` | **Limpo na linha seguinte contra o mesmo poste!** |

**Fatos matemáticos medidos em todo o recorte ([violet_physics_and_vol_ops.out.txt:1–33](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/violet_physics_and_vol_ops.out.txt#L1-L33)):**
1. **Lei de mistura com fonte azul pura $(0, 0, B_{\text{src}})$:** Em todos os 14 pares medidos ao longo da borda `x = 663..664`, `R` e `G` sofrem atenuação quase idêntica ($\alpha_R \approx \alpha_G \in [0.04, 0.20]$), enquanto `B` recebe um termo aditivo gigante que implica $B_{\text{src}} = (B_{\text{vio}} - (1-\alpha)B_{\text{cln}})/\alpha \in [94, 500]$ (mediana **`201`**, `272` em `(663,496)`). Isso tem exatamente a forma algébrica do composite volumétrico $C_{\text{out}} = T\cdot C_{\text{in}} + S$ (com $T < 1$ e $S \approx (0, 0, \text{enorme})$) ou de um blend de refração/espalhamento de água com fonte corrompida apenas em B.
2. **Alinhamento bilinear à grade `480×272`:** Projetando `x = 662, 663, 664, 665` em `480` (`× 3/8`): `248.4375, 248.8125, 249.1875, 249.5625`. O peso do texel `248` (que contém o poste `x=662`) é `0.6875` em `x=663`, `0.3125` em `x=664`, e `0.0` em `x=665` — razão `0.3125/0.6875 = 0.455`, batendo com a razão observada em `(664,496)/(663,496)` (`ΔR: 0.413`, `ΔG: 0.441`, `ΔB: 0.479`). Além disso, nos **739** pixels violeta (`B>22 & B>2.2·G`), o alcance máximo até `t0+61 == 0` é **5 px** (`0` pixels em dist $\ge 6$), compatível com 1–2 texels de `480×272` (`2.67 px/texel`) / `240×136` (`5.33 px/texel`).
3. **Canal `MRT0.A`:** Em toda a água limpa e violeta, `MRT0.A ≈ max(R, G, B)` (inclusive nos 56 pixels de água onde `G > B`, ex. `(900,376)` `RGB=(2.77, 5.54, 3.93), A=5.75`; e nos violetas `A ≈ 1.005·B`). Em pixels `0x0000` (madeira/ilhas), o composite atmosférico `577248728544d74b` altera `A` segundo luminância (`ΔA ≈ 0.37·ΔB` em `(630,327)`), não `1.00·ΔB` — forte indício de que o ramo de água em `577248728544d74b` (que lê **ambas** as máscaras `s0+184` e `s0+568` + `z1` e `z2`) ou o pass de água `731a39171b568298` / `0d95a0ceb34fc6f1` grava `MRT0.A = ~max(RGB)` já sobre o `B` estourado.
4. **Oscilação temporal por quadro (`f5919..f5926`):** Em `x = 663, y = 496`, `B` varia `16.41 → 48.91 → 16.66 → 23.84 → 16.95 → 27.38 → 16.94 → 22.08` (e `maxB` no recorte chega a `187.38` em `f5922`, [temporal_and_consts.out.txt:11–26, 138–146](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/temporal_and_consts.out.txt#L11-L26)), acompanhando o jitter de câmera por quadro presente em `c4` (`dw 24..25`: `(-0.000736, -0.001164)` em `f5919` → `(+0.000444, +0.000031)` em `f5920`, [open_water_and_cbufs.out.txt:135–152](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/open_water_and_cbufs.out.txt#L135-L152)).

### C.3 Constantes decodificadas de `f5919-e68024` (`c0..c4`)
- `c0` (`544 B`): resolução de saída `1920×1080` (`+0x130=1920`, `+0x138=1080`), constante entre quadros.
- `c2` (`48 B`): limites/escala de mundo `[-13312, -9216, 16384, 33792, -3072, -6144, 1536, 1536, ...]`.
- `c3` (`656 B`): dimensões `640.0` e `1/640 = 0.0015625` (`+0x150..0x178`) + 34 dwords dinâmicos (tempo, vento, sol).
- `c4` (`480 B`): matrizes de câmera e **jitter subpixel** (`+0x060/+0x064` e `+0x140/+0x144`).

---

## (d) Por que só `1280×720` dispara — Comparação `1280×720` vs `1120×624` e demais resoluções

Comparação completa de bindings ([vol_passes_q_vs_b.out.txt](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/vol_passes_q_vs_b.out.txt)) e aritmética das 6 resoluções medidas:

| Render (`W×H`) | Bug? | Half (`W/2×H/2`) | Tiles 16px (`W/16×H/16`) | Volum. 3/8 (`W_v×H_v`, dispatch `8×8`) | Half-vol (`W_v/2×H_v/2`, dispatch `8×8`) | Pad Y em `H_v` vs `3H/8` | Todos 4 múltiplos de 8? |
|---|---|---|---|---|---|---|---|
| **`1280×720`** | **SIM** | `640×360` | `80×45` (ímpar) | **`480×272` (`60×34` exato)** | **`240×136` (`30×17` exato)** | `+2 px` (`270→272`), X exato | **SIM (`480,272,240,136`)** |
| `1120×624` | Limpo | `560×312` | `70×39` (ímpar) | `420×236` (`53×30`, sobra X e Y) | `210×118` (`27×15`, sobra X e Y) | `+2 px` (`234→236`) | NÃO |
| `1248×704` | Limpo | `624×352` | `78×44` (par) | `468×264` (`59×33`) | `234×132` (`30×17`) | `0 px` | NÃO |
| `1344×752` | Limpo | `672×376` | `84×47` (ímpar) | `504×284` (`63×36`) | `252×142` (`32×18`) | `+2 px` (`282→284`) | NÃO |
| `960×544` | Limpo | `480×272` | `60×34` (par) | `360×204` (`45×26`) | `180×102` (`23×13`) | `0 px` | NÃO |
| `1472×832` | Limpo | `736×416` | `92×52` (par) | `552×312` (`69×39`) | `276×156` (`35×20`) | `0 px` | NÃO |

**Fatos deduzidos desta tabela:**
1. **Refutação de `H/16` ímpar:** `1120×624` (`39`) e `1344×752` (`47`) também têm `H/16` ímpar e `+2 px` de padding em `H_v`, mas são **limpos**.
2. **Fato exclusivo de `1280×720` na cadeia volumétrica (`4e65e4280be47b4b → 022eb4531da1421b → d9978c76c746d809 → 982f3cccd5c04294 → 577248728544d74b`):**
   - `1280×720` é a **única** resolução testada onde a cadeia de volumetria 3/8 cai em `480×272` / `240×136` com **todas as 4 dimensões múltiplos exatos de 8** (e `480=30×16`, `272=17×16`), sem threads fora de borda nos dispatches `60×34` e `30×17`, enquanto X é exato (`1280·3/8 = 480`) e Y tem `+2 px` (`720·3/8 = 270 → 272`).
   - Também é a única resolução com razão exata `16:9` (`1280/240 = 720/135 = 16/3`) contra a textura fixa `240×135` (`f87`) lida pelo pass de água `731a39171b568298` (`s1+16`).
   - Isso explica diretamente a observação de que **`volumetrics_raymarch_resolution_unclamped = on`** elimina o contorno: essa opção tira a cadeia volumétrica de `480×272`!
3. **Hipótese aberta (requer captura mínima abaixo):** Por que exatamente `480×272` / `1280×720` faz o canal B (e só B, com R/G atenuados) explodir na borda da água? Há duas hipóteses restantes, impossíveis de distinguir sem os `.cdxil` e `before/after` dos 4 passes de água/volumetria:
   - **H-A (bug de tradutor em `0d95a0ceb34fc6f1`, `731a39171b568298`, `982f3cccd5c04294` ou `577248728544d74b`):** O mesmo bug de `image_gather4` / `buffer_load_format` em texturas inteiras (ou um bug de `R9G9B9E5` / `R10G10B10A2` / wave op) corrompe um peso ou canal B quando as dimensões batem em `480×272` / `1280×720`.
   - **H-B (alinhamento/escala UV na passagem `577248728544d74b` ou `982f3cccd5c04294`):** Um cálculo de UV ou bilateral weight entre `1280×720` e `480×272` (com padding `+2 px` em Y e `480` exato em X) zera o denominador ou lê um texel de classe errada com peso explosivo em B.

### Gravação mínima recomendada para fechar 100% (1 rodada em Quality + 1 em Balanced)
Gravar com o mesmo recorte `0.25,0.30,0.55,0.40` e `LARP_RECORD_FIRST=1`:
- **`LARP_RECORD=0d95a0ceb34fc6f1,731a39171b568298,982f3cccd5c04294,577248728544d74b`** (os 4 escritores de água/volumetria que tocam `MRT0` ou geram `480×272` `R9G9B9E5`/`R10G10B10A2`)
- **`LARP_SHADER_SAVE`** para esses 4 hashes (mais `d9978c76c746d809` e `2de553a08b3f5873`).
Isso entregará no primeiro quadro: (1) o `before/after` exato de `MRT0` em cada um dos 4 passes (isolando em segundos qual único pass cria `B = 48.91`), (2) as constantes de Balanced (`1120×624`) para comparação direta com `1280×720`, e (3) os `.cdxil`/`.dxil` do pass culpado.

---

## (e) Correção Proposta (Patch Localizado) e Plano de Validação

### Patch proposto (sem aplicar em `wt-agua`)
Arquivo: [larp-shader-int-gather-and-typed-buffer.patch](file:///C:/ReC-relatorios/_work/agua-margem-20261207/D-correcao/analise/larp-shader-int-gather-and-typed-buffer.patch)

Alvo: `crates/larp-shader/src/emit/lower.rs`:
1. **`lower.rs:12944`, `13340–13380`, `13473–13525`:** Estende `int_load` / `image_load_read_as_int` para cobrir `image_gather4`, `image_gather4_lz`, `image_gather4_lz_o`, `image_gather4_l`, `image_gather4_l_o` (`op == 73`, não-comparação, não-`d16`), checando os **4 VGPRs** de saída via helper comum `vgprs_read_as_int`. Quando todos os usos são estritamente inteiros, declara o SRV como `ElementType::U32` (`0x405` = `Texture2D<4xU32>`) e emite `@dx.op.textureGather.i32` (ou `@dx.op.textureLoad.i32` no fallback de LOD explícito) com `dx.types.ResRet.i32`, eliminando o `bitcast float→i32` e a exposição de `R16_UINT` como subnormais `f32`.
2. **`lower.rs:14083–14103`, `14166`:** Reutiliza `vgprs_read_as_int` em `buffer_load_format_*` tipado (não-`d16`) para emitir `TypedBuffer<4xU32>` (`0x405`) + `@dx.op.bufferLoad.i32` quando o payload é consumido exclusivamente como inteiro (caso do buffer de flags `s0+32`).

### Escopo honesto do patch e validação
- **O que este patch corrige com 100% de certeza:** Elimina as duas divergências semânticas DXIL reais encontradas em `1cd9bc634417a981` e **automaticamente** em todos os shaders irmãos que usam `image_gather4*` em `R16_UINT`/`R32_UINT` (inclusive o tiled lighting de água `0d95a0ceb34fc6f1`, que lê o mesmo `s1+72: 640×360 R16_UINT`, e qualquer pass de água/volumetria que faça gather inteiro). Não desliga efeito, não reduz qualidade e não muda resolução.
- **Ressalva crítica:** Como provamos em (c) que `1cd9bc634417a981` não grava pixels de água, este patch só removerá o contorno violeta **se** o pass culpado (`0d95a0ceb34fc6f1`, `731a39171b568298` ou `577248728544d74b`) sofrer do mesmo bug de `image_gather4`/`buffer_load_format` inteiro. Caso o contorno persista após validar o patch, a gravação mínima listada em (d) isolará imediatamente a instrução exata no pass culpado.

### Como validar
1. **Offline (sem GPU / sem jogo):**
   - Aplicar o patch em worktree de teste e rodar `cargo test -p larp-shader` (incluindo novo teste unitário para `image_gather4_lz` inteiro checando presença de `dx.op.textureGather.i32` + `dx.types.ResRet.i32` e ausência de `dx.op.textureGather.f32`).
   - Rodar `larp.exe translate 1cd9bc634417a981.pixel.cdxil --list --validate --jobs 1` com `LARP_SHADER_REPLACE=0` e confirmar com `dxc.exe -dumpbin` que `s1+72` passou para `Texture2D<4xU32>` + `textureGather.i32` e `s0+32` para `TypedBuffer<4xU32>` + `bufferLoad.i32`, ambos passando na validação `dxil.dll`.
2. **Em runtime (instância isolada `1280×720`, DLSS Quality, FG off, cena da casa de palafita):**
   - Limpar o cache dos shaders afetados (ou usar pasta de cache isolada), rodar com `LARP_SHADER_REPLACE=0` e verificar nos prints + captura `MRT0` se a contagem de pixels violeta (`B > 22 & B > 2.2·G`) caiu de `~739` para `0`.
   - Se persistir, rodar na mesma cena a gravação mínima `LARP_RECORD=0d95a0ceb34fc6f1,731a39171b568298,982f3cccd5c04294,577248728544d74b` + `LARP_SHADER_SAVE` para inspecionar o pass que introduz o `+32` em B.
