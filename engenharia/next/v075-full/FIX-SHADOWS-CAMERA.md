# Sant-VI Next · Sombras, câmera e HUD em Series S

15/12/2026 · `sant/v075-full` · base `05cb7953` · comparação com `backup-pre-v075` (`f72e1d67`) e Clancy 1.9.1 (`0d66ded`).

**Conclusão.** Corrigi uma janela de corrida na compactação de BLAS e a dependência da câmera da fase das leituras do analógico. O defeito de concorrência é demonstrável no código. A ligação com os artefatos da loja continua sem confirmação. Nenhum dos dois logs mostra o HUD reconhecido pelo filtro de composição na textura. O par alternativo ainda precisa ser identificado.

As referências Rust abaixo usam `S:\Sant-VI-dev\engenharia\next\src\crates\larp-gpu\src` com as mudanças locais, salvo indicação de revisão. Os caminhos de shaders partem de `src\shaders\replace`. No Clancy, consultei os objetos Git de `S:\Sant-VI-dev\engenharia\next\temp\audit-20261215\clancy` em `HEAD:crates/clancy-gpu/src` e `HEAD:shaders/replace`.

- [Log A, 19h48](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-194814-482-51256/play.log.err)
- [Log B, 20h07](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-200752-456-48196/play.log.err)
- [Captura da loja](C:/Users/joaop/.t3/userdata/attachments/b7281307-6044-4f11-bc6e-2edb66195936-6aaba598-e42a-4c5f-b324-d8ae4c106abd.png)

## 1. Sombras em blocos e blocos pretos

A captura mostra degraus retangulares na sombra do personagem sobre o piso. Uma imagem isolada não permite medir a intermitência nem identificar a origem dos blocos pretos relatados. Não há número de quadro que associe a imagem a um despacho da GPU.

### Corrida corrigida na Wave C

1. Em `05cb7953:rt.rs:2790–2816`, o compactador verificava a geração, os escritores e as faixas ocupadas. Liberava os bloqueios e alocava o destino com o tamanho compactado da construção A.
2. Nesse intervalo, outra lista podia reivindicar a escrita em `05cb7953:rt.rs:5352` e decidir reutilizar a mesma faixa em `05cb7953:rt.rs:5580`. O registro em `COMPACTING` acontecia apenas na linha 2826. Manter o objeto vivo não impede escrever de novo nos mesmos bytes.
3. A cópia podia ler a construção B com um destino dimensionado para A. A verificação ao publicar evitava substituir uma geração nova no mapa, mas acontecia depois da operação da GPU. Clancy revalida e marca a origem após a alocação em `rt.rs:1525–1537`. A base `f72e1d67` não continha essa rotina de compactação automática.
4. Agora `rt.rs:2648–2668,2843–2871` verifica a identidade da geração por `Arc::ptr_eq`, gravações pendentes, escritores e ambas as faixas sob os mesmos bloqueios, na ordem MAP → COPY_ACCESS → COMPACTING. Se o escritor chegou antes, a cópia é descartada antes do comando nativo. Se chegar depois, `rt.rs:5416,5644` impede o reaproveitamento da origem. As alocações e liberações de recursos ficam fora dos bloqueios. O teste em `rt.rs:3032` cobre escritor antecipado, reconstrução pendente, cancelamento, lote sobreposto, liberação e nova geração no mesmo endereço.

A compactação permanece ativa. O custo adicional é uma revalidação por lote com candidatos alocados. Permanecem a exclusão de BLAS atualizáveis, o limite de 90%, as barreiras UAV e a publicação após conclusão da GPU (`rt.rs:2583–2599,2733–2778,2870–2896`). O log B:383,751 mostra 7.750 cópias acumuladas, 429 → 172 MB, 7.746 movimentações e `left=0`. São contadores cumulativos anteriores à correção. Não medem VRAM líquida nem registram a janela de corrida. Não há prova de que uma TLAS tenha lido um BLAS incorreto na loja.

### Outros mecanismos examinados

| Suspeita | Evidência e decisão |
|---|---|
| Zeros e limites de VB/IB | Revisei o diff de `177198d1` em `draw.rs` e `shadow.rs` e a origem Clancy `05231d08`. Em `pipeline/host.rs:1253–1276`, as entradas promovidas e comuns seguem ramos exclusivos. Os zeros para raiz ou tabela ausente em `draw.rs:5897–5968` não se sobrepõem aos parâmetros promovidos. Os limites de VB/IB atuam na entrada gráfica (`draw.rs:5205–5260`). `shadow.rs:4876,4940,4999–5089,5626,6306` trata arena, buffers nulos e registro de cópias. Clancy usa os mesmos zeros em `draw.rs:4084–4141`. |
| Cache de estágios | `draw.rs:5575–5617,5970–6016` exige estágio sem UAV promovida, épocas e tabelas coerentes. Os quatro shaders de GI e materiais com contratos `.tuavs` usam UAVs promovidas (`shader_replace.rs:185–188,1488–1499`). Não são elegíveis nesse caminho. `191ecaed` usa tabelas e deslocamentos em t252/t253. A normalização de `shader_replace.rs:1405–1463` remove as promoções da tradução antes de aplicar o contrato do substituto. |
| Constantes LivePiece | `pieces.rs:1156–1193` confere identidade, escrita e comprimento sob bloqueio. `draw.rs:2720–2737,7965–7979,8211–8248` mantém a cópia da placa quando a leitura da peça falha. Clancy usa `readable_unwritten` em `pieces.rs:1083`. Não encontrei evidência de leitura obsoleta nesses logs. |
| Barreiras | `177198d1` mantém referências de recursos em `list.rs:1052–1106` e limita sub-recursos com soma saturada em `resource.rs:434–458,2005` e `host.rs:3253`, como Clancy `f903b8d7`, `resource.rs:435`. Contagens máximas cobrem o restante. `barriers.rs:1424–1542` e `host.rs:13547,13601` sincronizam os buffers das cópias de constantes e SRVs. Não identifiquei descarte de barreira de uma textura válida. |
| Cascatas | `191ecaed66eea3b1.compute.hlsl:1–26,384–410,1541–1581,1630–1647` reorganiza 6.548 linhas em 1.648, com grupos de 16×16 pixels, dois caminhos separados na memória compartilhada e OR atômico. A base e o Clancy usam a versão plana. O guard de `pipeline/host.rs:911–949` cobre apenas `2f03a2df10503cef` e `9991e29feaa26e3e`. O guard Blackwell em `shader_replace.rs:343–390,473–510` trata esgotamento de memória no compilador do shader plano. Nenhum dos dois demonstra uma falha visual do shader estruturado. |
| Raios e GI | O diff de `trace_shadow_rays.hlsli:49–51,119–135,170–210,635–641` mostra leituras vetoriais, reaproveitamento de deslocamentos e descarte de primitivas procedurais. Os chamadores adaptativos reaproveitam o voto anterior ao desvio, por exemplo `dbdbf36298727135.compute.hlsl:8336,8389`. O pareamento por XOR em `f0c91b4d2578f5bf.compute.hlsl:855–860` reduz quads de materiais e já existia na base. `2dc364df` e `940c2635` amostram GI, `34fb51b8` acumula histórico. Clancy não contém esses quatro substitutos. Não há evidência suficiente para alterar HLSL ou desativar promoções. |
| RR | `rr/convert.rs` não mudou entre as revisões. `rr/gbuffer.rs:39–60,167–191,262–323` passa a rastrear conjuntos por tamanho e validar o layout. Em `f72e1d67:dlss.rs:1747` a máscara do título tinha prioridade, como em Clancy `dlss.rs:1863`. Agora `dlss.rs:1902–1917,1938–1944` seleciona por política. A:1104–1105 e B:370–381 confirmam RR F, 1280×720 → 1920×1080 e máscara de luminância. B:406–420,532–533 mostra trocas temporárias para SR e retorno ao RR. Os logs não ligam essas trocas à captura. |

B:97–105,119,132–144,165–168,177,217 registra o guard NVIDIA e a seleção de substitutos de cascatas, GI, RTShadowTrace e TraceShadowRays durante preparação. Isso não confirma quais rodaram em cada quadro da loja. B:90,243,371 registra limite do heap de views, retorno à tradução sem promoções de um pipeline gráfico de 66 DWORDs e uma UAV de contagem zero. Não há recusa dos cinco substitutos investigados, aviso de barreira inválida nem erro de dispositivo identificado nesses registros.

## 2. Tremor de câmera

A:13–14,1145–1149,1164,1177,1192,1205 confirma Reflex 2, `with_fg=true fg_field=true`, DLSS-G 2× e contador de 546 warps. A:49 e B:48 indicam ausência de SDL3 e uso de XInput. Não há identificação direta do DS4 ou evidência de como foi emulado.

- `framewarp.rs:115–122,276,377–386` deixa a combinação desligada por padrão. `LARP_FRAME_WARP_WITH_FG=1` restaura o caminho experimental do DLSS-G. FSR FG e XeFG continuam sem suporte ao campo de distorção. `host.rs:16343–16349` impede que o caminho direto retire uma segunda entrada durante a geração. Com XeFG pausado, o caminho direto continua disponível.
- Portei a integral de `7cb5b2d9` mantendo o preditor de velocidade novo. `framewarp.rs:823–865,1054–1065` usa a mesma integral nos instantes da câmera e da apresentação, com retenção máxima de 50 ms. O tempo de previsão também parte da captura, eliminando o erro de fase da última leitura. `framewarp.rs:1947–1969` exige previsão confiável, inicia a 0,08° e mantém a partir de 0,03°.
- `framewarp.rs:2164,2231,2250` testa todas as fases inteiras de leituras de 8 e 16 ms para uma previsão de 23 ms, a histerese e a exclusividade da geração. Não houve teste físico de controle.

## 3. HUD-less

`hudless.rs:46,181–197`, a base e Clancy `hudless.rs:38` exigem o par `0602c2384acbb3b2 / a78d088fa55aa495` e um triângulo. A:1182,1190 e B:528 mostram `89f4093036398691 / b30b0ce52e51bc0c`. A soma das janelas registradas dá 12 outros desenhos em A e 3.336 em B, com zero composições e zero capturas entregues nas duas sessões. Não há telemetria de warp ativo em B.

B:528–529 coincide com uma pausa por falta de entradas. B:574–577 mostra DLSS-G 2× e zero outros desenhos na janela. B:757–804 mostra nova pausa e janelas com 600 outros desenhos. Um triângulo de tela cheia pode substituir a cena inteira. Aceitar esse par sem verificar a mistura pode enviar uma imagem antiga ao gerador. Mantive o filtro e acrescentei o estado de mistura em `hudless.rs:203–211` e `planes_over` em `dlssfg.rs:2448–2453`. Em `dlssfg.rs:2190–2208,2283–2301` a cópia pode já excluir planos separados desenhados depois em `host.rs:16402–16405`. Assim, `hudless=true` indica disponibilidade da textura e `interface_excluded=false` indica ausência da captura anterior à composição na própria textura.

## Verificação

`CARGO_TARGET_DIR=S:\Sant-VI-dev\engenharia\next\temp\target-fix1` · `cargo test --offline --locked -p larp-gpu --lib -j 4 -- --test-threads=1`.

- Binário final, seleção de Frame Warp, compactação, HUD-less, DLSS-FG e cache promovido — **83 aprovados, 0 falhas, 1 ignorado**.
- Suíte completa final — **1.116 aprovados, 2 falhas, 45 ignorados**. `texevents::registry_tests::texture_reader_sizing_and_routing` falhou também isoladamente em `texevents.rs:6091` (2 versus 4). `pipeline::blobs::tests::flush_waits_for_writes_on_every_shard` encontrou pasta não vazia (Windows 145) na suíte e passou isoladamente. A repetição da suíte com temporário separado reproduziu as duas falhas. Esses módulos estão fora do escopo de edição.
- `git diff --check` passou nos arquivos autorizados. Mantive resolução, RR, substitutos, otimizações de memória e CPU. Nenhuma recompilação DXC foi necessária. Sem commit, instalação ou execução do jogo.

Ainda falta reproduzir a mesma cena com a compilação corrigida e comparar a sombra, os blocos, o tempo de quadro e a VRAM nas mesmas condições. Se persistirem os blocos, o primeiro controle isolado é `LARP_RT_COMPACT_PREBUILT=0` somente para o ensaio. Para o HUD, verificar a mistura, os planos e a imagem antes do triângulo durante uma janela com entradas válidas. O impacto visual e o desempenho permanecem sem medição em jogo.
