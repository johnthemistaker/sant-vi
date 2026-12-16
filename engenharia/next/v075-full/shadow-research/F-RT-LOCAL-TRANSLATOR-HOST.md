# F — Sombras locais, tradutor e descritores D3D12

Investigação de 15/12/2026. Fonte [sant/v075-full](S:/Sant-VI-dev/engenharia/next/src) em `102ef1b742eafd389e34928dca80779383a068da`. Análise estática e leitura de registros já existentes. Sem build, jogo, escrita no checkout ou modificação de cache. Nesta nota, S é `crates/larp-shader/src`, E é `S/emit`, G é `crates/larp-gpu/src` e H é `shaders/replace` dentro desse checkout. As linhas e os endereços GFX10 referem-se a essa revisão e aos contêineres encontrados.

## Diagnóstico e decisão

**O mecanismo capaz de produzir exatamente o degrau foi localizado. A origem do valor incorreto naquele quadro continua aberta.** O renderizador toma uma decisão por luz e por bloco de 8×8. O pixel shader lê uma entrada de tabela. Se ela está entre 0 e 255, usa uma constante para o bloco e nem consulta o atlas. Acima de 255, subtrai 256 e endereça uma região de texels. Perder a reserva, confundir a tabela, ler um zero ou escolher uma constante indevida faz a silhueta avançar em passos de oito. A 1280×720 → 1920×1080, oito amostras viram doze pixels antes da reconstrução. A grade é relativa ao recorte da luz. A observação não discrimina entre uma constante incorreta e o conteúdo uniforme de um slot que deveria ter variação.

**Primeiro experimento** — mesmo binário, Medium já no início, um processo novo com apenas a variável abaixo. Manter o restante igual, inclusive câmera, luz, resolução, RR e horário. Voltar ao controle sem a variável ao final.

```powershell
$env:LARP_LEAN_SHADERS = '2620618869072a85,eb9a057a81d18c42,e6ac855a4cddb16d'
```

A variável precisa estar no ambiente do processo que inicia o executável. Um launcher já aberto não herda uma alteração feita em outro terminal. Conferir no stderr a lista aceita e `first pipeline with ... uses unpromoted bindings`. A lista é lida uma vez. Não há recarga F10 dela. Pode-se julgar a imagem em segundos depois de voltar à cena, sem Prepare Shaders completo. Não há garantia de dez segundos de ponta a ponta. A primeira criação pode traduzir e gerar PSO. Nenhum desses testes foi executado nesta investigação.

Se melhorar, repetir só com `2620618869072a85`, depois só com os dois ScreenSpace e separar o positivo. Confirmar A/B/A. Se não mudar, verificar se os três despacharam e testar o PS do material atingido separadamente. Para o padrão, `1cd9bc634417a981,48e74d16cbfa45e3`. Para pele, `01999631eaafe981,e3bcc5316b65b7b0`. O apêndice cobre as outras permutações. Uma diferença no PS abrange todos os estágios daquele pipeline. Uma ausência de efeito com um PS genérico não absolve os outros. **Não incluir os sete HLSL no teste de promoção.** A via lean também retira substituições, inclusive a adaptação de ray query e as correções já aplicadas. O resultado seria ambíguo.

## Evidência observada e limites do controle

- [Sessão Medium, linhas 15 e 24](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-215919-775-36396/play.log#L15) registra DLSS Quality, RR ligado, 1920×1080, direcional Medium e local Medium. [stderr, linhas 1 e 204–214](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-215919-775-36396/play.log.err#L204) identifica a revisão e substituições carregadas. [Outra sessão do mesmo binário, linhas 26–33](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-220543-040-26808/play.log#L26) registra Low do título → Medium → High → Low → padrão Low. A evidência visual Medium → Low vem do relato ao vivo. O log desta segunda sessão mostra a entrega ao gerenciador e inclui High no percurso. Não há captura de GPU associando uma instrução ao pixel observado.
- [settings.rs, 894–897](S:/Sant-VI-dev/engenharia/next/src/crates/larp-game/src/settings.rs#L894) expõe `0x58c`, I32, QUALITY, When::Now, independente do sol em 0x588, LOD 0x590 e dinâmicas 0x591. A decisão de montar as listas está no título. O código Rust não fornece uma tabela de correspondência de Medium, High e Ultra com Half, Quarter etc. [whole.rs, 256–267](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/by_hash/whole.rs#L256) identifica expressamente Medium ou superior com o classificador de custo constante. Low evita o sintoma. Não se pode concluir daí que Low desligue todo RT ou selecione um único shader. O commit externo ao HEAD `f6ce6b99` (#5260) relata persistência de recursos na troca ao vivo em outra máquina. Por isso comparar também inicializações separadas, preservando o relato local.
- [created.rs, 1–37, 284–306, 506–549](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/created.rs#L506) e [make.rs, 945–969](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/make.rs#L945) explicam uma limitação decisiva. O título cria as permutações em massa. `note_drawn` está sob `!p.computes()` nas duas saídas. O histórico [drawn-pipelines.txt](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/pipelines/drawn-pipelines.txt) não permite identificar o compute da cena. “Replaced” também não prova Dispatch nem contagem indireta positiva.

## Como o leitor realmente acessa as sombras

Li [created-shaders.bin](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/pipelines/created-shaders.bin), 197.481.500 bytes, assinatura VICPSHD1, 19.092 registros completos, tamanho u32 LE e DXBC. Recalculei os 16 primeiros hex de BLAKE3 do DXBC para as famílias listadas, extraí nomes `_Wrapped` e inflei XDAT tipo 0x0d, XBCH, FSSM conforme [native.rs, 1–29 e 422–459](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/native.rs#L1). Identifiquei 2.682 CS e 8.543 PS. A enumeração abaixo usa índices começando em zero. O contêiner guarda código de console anterior aos patches. O código DXIL que roda pode ser substituído.

**Leitura direta do GFX10 de `1cd9bc634417a981`**, registro 4318, TL_PS_PBR_MATERIAL_STANDARD. Endereços em bytes dentro de seu código. Os opcodes estão em S/gfx10/opcodes.rs, em particular 246, 389, 399 e 668.

| PC | Evidência e efeito |
|---|---|
| 0x28f0–0x2940 | `f40c0404 fa000f20` carrega o descritor de tabela. Coordenadas ajustadas e deslocadas por três, depois `image_load` em 0x2938. Stride de descritor 32 B, +0xf20 equivale à entrada 121 da tabela apontada por s[8:9]. |
| 0x2944–0x297c | Seleção de 15 ou 255, conversão inteira, comparação com 0xff, desvio e soma de 0xffffff00 se apontar para slot. A constante não passa pela codificação dos nove escritores. |
| 0x298c–0x2aa4 | Máscara 7 nas coordenadas locais, cálculo de linha e coluna, descritor `f40c0404 fa001220` em 0x2a64, entrada 145, carga de texel em 0x2a98. O endereço +0x1220 é deste PS, não o offset dos produtores. |
| 0x2aac–0x2ae4 | `7e880d44` converte uint em float e multiplica por 0x3b808081 (1/255). A alternativa usa `368e888f` (AND 15), `d5480044 02110944` (extrai quatro bits a partir do quarto) e duas multiplicações por 0x3d888889 (1/15). Não há extração de classe nessa leitura. |

Encontrei **240 de 240 TL_PS** com a mesma assinatura local. Em cada um há um par próximo de 1/15, AND 15 e 1/255. Nas 140 palavras anteriores ao primeiro 1/15 do par também aparecem `fa000f20`, `fa001220`, 255, −256, 15.0 e 255.0. É uma comparação de padrões, não uma prova de equivalência de todos os caminhos de controle. Há 120 NoDir. Nenhum nome `Shadow*Atlas*` adicional surgiu. A existência de 1/63 em outros trechos isolados do PS não identifica um decodificador de classe. Em G/rr.rs 1–19 o caminho de guias deriva albedo, especular, normais e rugosidade. Não encontrei ligação explícita do atlas local como guia de RR. A reconstrução pode acentuar o degrau sem ser a primeira etapa que o gerou.

## Escritores e filtros encontrados

Procurei nos 2.682 CS o literal 0x427c0000 alinhado como terceiro DWORD de `v_fma_f32` (0xd54b, src0 literal, src2 0,5), com `v_sqrt_f32` para o VGPR de src1 nas 30 palavras anteriores. Obtive 20 sítios em **exatamente nove** programas. É uma assinatura conservadora, não uma análise de dominância. Outra forma algébrica, uma cópia pura ou um escritor de tabela sem sqrt pode escapar dela.

| Registro | Hash e função | Wave e grupo originais | Sítios | Caminho nesta versão |
|---|---|---|---:|---|
|1974|`2620618869072a85` RTConstantCostShadowsTileClassificationNormalCones|64, 8×8|0|LanePairs. Uma lane cobre 2×2 tiles, 16×16 internos. Seleção de luzes e listas.|
|1990|`b1eb5db361c10621` DenoiseShadowMaskPoissonDisc|64, 8×8|2|HLSL com 64 threads em Wave32, lê e reescreve.|
|1993|`c07823591d4c66c0` DenoiseShadowMaskPoissonDiscPacked|64, 8×8|2|HLSL, mesma família. O sufixo Packed por si não demonstra o modo de quatro bits.|
|1997|`96ccb14ef981fd85` TraceShadowRays_Eighth|32, 8×4|4|HLSL, quatro tiles por grupo, #1614.|
|1998|`0e64f14fae060d04` Quarter|32, 8×4|4|HLSL, dois tiles por grupo, #1614.|
|1999|`002e93a6cc2aa355` Half|32, 4×8|2|HLSL, um tile por grupo, #1614.|
|2000|`07c93bfb77fecebb` Full|64, 8×8|1|HLSL, junta duas Wave32, #2460.|
|2003|`eb9a057a81d18c42` ScreenSpaceOnlyFullRes|64, 8×8|1|Traduzido, WaveWide e leitura LDS ociosa protegida.|
|2005|`dbdbf36298727135` FullAdaptive|32, 4×8|2|HLSL, um tile por grupo, #1614.|
|2008|`e6ac855a4cddb16d` ScreenSpaceOnlyCheckerboard|32, 4×8|2|Traduzido, wave32 nativa, dois pixels por lane.|

Os **outros dois** TraceShadowRays são `559d9f0184e15fe3` Checkerboard (1995, wave32 4×8) e `4e816e1ef600ddcf` Fullres (1996, wave64 8×8). Nenhum dos dois contém sequer o literal 63.0 no código nativo. Os dois aparecem como substituições no log. Não confundir Fullres com Full, nem Checkerboard com ScreenSpaceOnlyCheckerboard. A evidência não justifica aplicar a eles a troca de bits. No apêndice estão outras máscaras, preparadores de indiretos e denoisers por nome. A lista não impõe uma ordem de execução nem afirma que todos leem o mesmo recurso.

**Há, contudo, escritores de visibilidade direta fora dos nove.** [Fullres, 2077–2189](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/4e816e1ef600ddcf.compute.hlsl#L2077) usa +320, `entry−256`, passo horizontal 4/8 e vertical 8, lê a UAV e grava `round(255v)` em 2150 ou **dois valores diferentes** quantizados em quatro bits juntos em 2177–2188, inclusive destino alternativo +352. [Checkerboard, 2192–2235](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/559d9f0184e15fe3.compute.hlsl#L2192) também endereça blocos e grava 255v. Esses são candidatos reais a uma transição de formato entre passes. A igualdade numérica de offsets entre tabelas de pipelines diferentes não estabelece alias. Confirmar o recurso, a vida útil e o subrecurso. Se um deles alimentar diretamente TL, a escala já combina. Se alimentar o denoiser que interpreta 6+2 no mesmo frame, a cadeia exige outra análise.

## Onde a silhueta se torna um quadrado

[Half, 73–114](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/002e93a6cc2aa355.compute.hlsl#L73) dá uma reconstrução concreta. Na tabela de constantes +5696, vetor 8.z, bit 0, o corpo só executa se o bit estiver limpo. A mesma guarda aparece em Quarter/Eighth 82, Full 125 e Adaptive 114. O passo horizontal calculado como 4 ou 8 tem valor 8 nesse ramo. Não inferir do sufixo Packed ou da presença do literal 4 que o caminho Medium tenha dois pixels por byte. A palavra indireta contém x e y em 11 bits cada e luz em nove bits. A origem do recorte da luz é dividida por oito nas linhas 99–100. Cada lane produz dois pixels em Half.

[Half, 4266–4493](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/002e93a6cc2aa355.compute.hlsl#L4266) e [Full, 3958–4122](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/07c93bfb77fecebb.compute.hlsl#L3958) mostram a mesma decisão. Em Half, `_17571` indica visibilidade uniforme e `_17638` classe uniforme. A variância é `sum(v²)/64 − (sum(v)/64)²`. O limiar vem do elemento 3 do buffer +384 quando a classe é uniforme, senão vale zero. Se ambos uniformes, ou se a variância não ultrapassa o limiar, a lane eleita publica a sua visibilidade de 8 bits. Mesmo havendo variação, se a reserva exceder a capacidade `_826`, linhas 4378–4385, a saída é a mesma constante. Para 63 pixels claros e um escuro, a variância binária é 63/4096 ≈ 0,01538. Um limiar dessa ordem já descartaria essa borda, se as classes coincidirem. Não medi o limiar usado. Se o primeiro pixel for o escuro, a constante pode ser zero para todos os 64 pixels. O escritor ainda pode receber uma imagem uniforme antes da redução.

| Tabela 1 em Half e Full | Operação observada |
|---|---|
| +0x180 / 384 | Contador de reserva, máximo, limiar e indiretos. Em Half, 4312–4317, 4351–4393. |
| +0x280 / 640 | Half 4438–4442 e Full 4089–4095. Entrada de visibilidade `E = uint(255v + 0,5)` ou `256 + slot`. |
| +0x220 / 544 | Entrada paralela com classe na via constante, mesmo índice na via alocada. |
| +0x1e0 / 480, +0x200 / 512, +0x2a0 / 672 | Em Half, identificador associado, parâmetro de filtragem e flags. Este último passa por read/modify/write. Não confundir o flag com a visibilidade. |
| +0x240 / 576 e +0x260 / 608 | Half 4448–4493. Atlas e cópia recebem a mesma palavra. Coluna = (slot % larguraEmBlocos) × 8 + x, linha = floor(slot / larguraEmBlocos) × 8 + y. |
| +0x140 e +0x160 em **outro layout** | ScreenSpaceOnly, `eb9a` stores 0x6404/6410, `e6ac` 0x70a8/70b0/70bc/70c4. [code.rs, 1627–1704](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/by_hash/code.rs#L1627). |

Em [PoissonDisc, 167–221](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/b1eb5db361c10621.compute.hlsl#L167) há entradas +192 e +96, tratamento de 0xffffffff, separação em 256, byte via +128, decodificação `((b>>2)/63)²` e `b&3`, classe constante via +32. Escrita +288 nas linhas 413–424 e 1558–1561. A versão c078 tem a mesma distinção em 175–233 e dois locais de escrita. O sentinela interno não deve ser tratado automaticamente como um slot TL válido.

### Por que #2806 não basta

[code.rs, 1607–1625](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/by_hash/code.rs#L1607) trata o erro histórico com classe alta. Para v=0 e k=3, o byte antigo era 192 e agora é 3. Os CS participantes decodificam classe baixa corretamente. Mas a iluminação usa aproximadamente √v no atlas de seis bits e v no caminho constante de oito bits. Com v=0,25 e k=0 são 128/255 e 64/255. Uma mudança de ramo pode produzir contraste entre tiles mesmo sem erro de endereço. A diferença máxima contínua √v−v é 0,25 em v=0,25, fora arredondamentos. Para v=0 ou 1, essa diferença de curva desaparece. **Trocar sqrt não restaura 64 amostras se a tabela já decidiu emitir uma constante.** Se slots e constantes contíguos contiverem meios-tons, a curva é uma hipótese forte para a intensidade do degrau. Se só houver preto e branco, procurar a causa no seletor, capacidade, índice ou conteúdo.

Recalculei os três FNV-1a (S/emit/by_hash.rs 180–184), inclusive o do classificador. Os patches nativos são selecionados por tamanho e FNV, não por nome. `eb9a` 29.632 / 40c310aabce182f4, `e6ac` 32.896 / 342a9848c7dc1377. Ambos têm `every_host`. No primeiro, a alteração em 0x60d8 preserva EXEC usando s[36:37] também em 0x6318 e desloca v5 dois bits. No segundo, simplifica o AND redundante, desloca v5 em 0x6cec e muda o empacotamento do vizinho em 0x6f94. Os testes [shadow_atlas.rs](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/tests/shadow_atlas.rs#L56) verificam instruções e estrutura dos HLSL. Não examinam a textura lida pela placa.

## O que o PR #2099 realmente altera

Li o [diff completo](https://github.com/skuza-oss/vodka/pull/2099.diff) da cabeça `a9e1d33c1a08f7bdae4a47ed94bed78653cda38a` via API, 539.252 bytes, 17 arquivos, +6.658/−1.639. O [relato do autor e a avaliação](https://github.com/skuza-oss/vodka/pull/2099) descrevem melhora majoritária em uma RTX 4090 a 5120×1440 e degraus persistentes durante movimento. Não há sequência de ablação, captura de tabela ou prova de qual modificação causou a melhora. Atribuir todo o resultado a uma delas excederia os dados.

| Arquivos do diff | Delta efetivo frente a 102ef1b7 |
|---|---|
| E/by_hash/code.rs, E/by_hash.rs, S/native.rs | `2620`, 12.544 bytes, FNV b65c23c401d060aa. Limites 16 → 64 nos PCs 0xbb4 e 0x255c. Reescreve [0x21bc,0x2348) e [0x25a8,0x26d8) para pontuações f16 aos pares em v120–151, seleção indireta com m0 e máscara EXEC, temporários até v156 e mínimo de 160 VGPR virtuais. Muda orçamento e seleção, não o stride da tabela. Pode corrigir falta de seleção onde havia mais de 16 candidatas, pode pressionar mais o atlas. Sem contagem da cena, insuficiente para culpar o limite. |
| E/by_hash/whole.rs, E/mod.rs, E/widen_tests.rs | PR troca WaveWide por LanePairs para 2620. HEAD já usa LanePairs por padrão. A exceção `LOCAL_WAVES_UNPROVEN` só é consultada dentro de LocalWaves, não na regra selecionada (E/mod.rs 1259–1290). `eb9a` continua WaveWide com guarda LDS, `e6ac` é nativamente 32. `LARP_PAIRED_SHADOWS=0` altera também outros hashes e a alocação, E/by_hash.rs 825–831 e S/lib.rs 190–199. É um teste diferente. |
| E/by_hash/plain_copies.rs, E/lower.rs e regras de E/by_hash.rs / code.rs | Remove os patches de instrução nos dois ScreenSpaceOnly. Nos seis stores já citados pega a primeira componente, extrai q=b&63 e k=b>>6, calcula `4×round(q²/63)+k` e replica em quatro componentes. Preserva o store float. Só 48 códigos de saída distintos para 64 entradas. Não altera o formato DXGI, não habilita uint, não despromove nenhum shader. |
| H/002e…, 0e64…, 96cc…, dbdb…, 07c9… e trace_shadow_rays.hlsli | Remove o quadrado de leitura e sqrt de escrita em Half, Quarter, Eighth, FullAdaptive e Full. A visibilidade linear do HLSL usa até 64 códigos. Nos quatro de 32 lanes inclui o broadcast de #1614 já presente. Full do PR não contém a nova redução conjunta de #2460. Não substituir o arquivo inteiro. |
| H/b1eb… e c078… | Em cada filtro troca nove leituras de q² por q e duas saídas por `4×round(63 saturate(v))+k` ou `17×round(15 saturate(v))` se bit 0 ativo. Este último replica o mesmo nibble nas duas metades. TL pode ler dois valores distintos. Exigir prova de que o par representa o mesmo valor antes de copiar essa parte. |
| H/191ecaed66eea3b1.compute.hlsl | +6.360/−1.460 linhas. Troca a cascata estruturada pelo blob flat `0a245127ac`, conferido como o blob de `f72e1d67`. Sem alteração em G, no leitor TL ou em recursos desse atlas. |

O melhor teste de curva, **caso a captura mostre transição constante/slot com meios-tons**, é uma variante diagnóstica restrita à leitura TL do modo byte, desfazendo a curva apenas no ramo de slot comprovadamente 6+2. Não elevar ao quadrado constantes, nibbles nem 255v de outro produtor. Se as origens não forem distinguíveis, usar uma variante coordenada dos nove participantes, histórico coerente desde o primeiro frame. Não portar em bloco o #2099. Para testar o novo limite, medir primeiro a distribuição de candidatas por 16×16 e a ocorrência de descarte no 17º item. Mudar só o limite e armazenamento no segundo experimento.

## D3D12 e o tipo efetivo

[trace_shadow_rays.hlsli, 77–78](S:/Sant-VI-dev/engenharia/next/src/shaders/replace/trace_shadow_rays.hlsli#L77) toma `RWTexture2D<float>` e `RWTexture2D<float4>` de `ResourceDescriptorHeap[i]`. O índice vem da lista de descritores com deslocamento dividido por 32, leitura de DWORD e limite. A escrita usa `asfloat(código).xxxx`. Os filtros fazem o mesmo com nomes de helpers diferentes. O tipo da expressão **não identifica o DXGI_FORMAT**. A declaração float4 não implica quatro bytes de armazenamento. A máscara, o índice e os flags cumprem papéis distintos.

- [lower.rs, 16153–16205](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/lower.rs#L16153) aceita image_store completo dmask F, converte os quatro registradores para representação float e emite opcode 67 `textureStore.f32`. O planejador de UAV em 11525–11557 também classifica esse store como 0x409. O caminho lean não torna o store inteiro.
- [lower.rs, 16260–16278 e 16831–16899](S:/Sant-VI-dev/engenharia/next/src/crates/larp-shader/src/emit/lower.rs#L16831) pode inferir uso inteiro de image_load e então anotar 0x405 e emitir `textureLoad.i32` em 16723. É uma prova de usos no IR, não uma consulta ao formato do descritor. No PS padrão os dois loads de interesse têm consumidores inteiros no GFX10. A tabela de recursos nativa confirma slot 0, entradas SRV 121 e 145, FNV 4d0e7a7b58eb2120. Não extrapolar o resultado de um load para todos os stores. O comentário explica uma falha no Vulkan. Não comprova que o driver D3D12 do usuário faça a mesma conversão.
- [resource.rs, 257–300, 643–669, 2297 em diante](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/resource.rs#L257) mapeia formatos do título, sem troca geral de R8. Famílias 60–65 (R8), 53–59 (R16), 39–43 (R32). [formatviews.rs, 18–67](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/formatviews.rs#L18) só acrescenta por tabela a dupla 42→67, além dos casts pedidos pelo título. Ver também o fluxo de views em endereço colocado em G/descriptor/host.rs 4735 em diante. Não há criação dedicada de um recurso rotulado como atlas de sombras que permita fixar seu formato offline.
- **Assimetria verificável** em [descriptor/host.rs, 4197–4266, 4518–4611](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/descriptor/host.rs#L4203). Para um SRV do objeto, `fits` recebe `copy.casts()`. Para UAV recebe `&[]`. Uma textura typeless pode conservar as views da família. Para recurso tipado, sem cast permitido e com formato da mesma família, a função substitui o pedido pelo formato do recurso. Exemplo condicional concreto — recurso 61 R8_UNORM, UAV pedida 62 R8_UINT, resultado 61 se suportado. No sentido inverso um SRV 61 de um recurso 62 pode sair 62. Isso não demonstra que o título fez esse pedido. O host consulta suporte de typed UAV em 4302–4311, confere limites de mip/slice e chama `residency::settle` antes da criação. Não valida ali a compatibilidade com cada instrução DXIL. Um tile lógico de oito não é evidência de tiled resource, mip ausente ou paginação de VRAM.

| Formato efetivo | Consequência a testar |
|---|---|
| R8_UNORM com conversão float → UNORM | `asfloat(255u)` é aproximadamente 3,57×10⁻⁴³. Todos os padrões 0..255 arredondam a zero nessa conversão. Não há saturação desses padrões a 255. `float(255u)` seria outra operação. No retorno, `asuint(1.0f)` vale 1065353216, não 255. Se a view realmente for normalizada, escrever `float(b)/255` e ler com arredondamento de `saturate(x)*255`, respeitando o contrato tipado. Não aplicar isso a índices. |
| R8_UINT | Cabe um código de atlas. Declarar typed uint e gravar o valor inteiro é a referência. Não assumir que float sobre UINT preserva os bits ou que os converte numericamente. Comparar dados brutos. |
| R16_UINT ou R32_UINT | A tabela precisa representar pelo menos 256 e distinguir todos os slots. Uma única componente R8 é insuficiente. R16 comporta até 65280 slots além das 256 constantes, antes de reservar sentinelas. Se 0xffffffff for preciso como tal, é necessário preservar todos os bits ou reconstruir explicitamente o sentinela. A largura real precisa de captura. |
| R32_FLOAT usado como transporte de bits | Conservar os bits em toda a cadeia é essencial. Uma operação aritmética sobre o padrão subnormal pode destruí-lo. Não converter globalmente para R8. |

Referências de contrato — [DXGI_FORMAT](https://learn.microsoft.com/en-us/windows/win32/api/dxgiformat/ne-dxgiformat-dxgi_format), [conversões numéricas](https://learn.microsoft.com/en-us/windows/win32/direct3d10/d3d10-graphics-programming-guide-resources-data-conversion), [typed UAV loads e requisito de tipo](https://learn.microsoft.com/en-us/windows/win32/direct3d12/typed-unordered-access-view-loads), [regras de casting](https://microsoft.github.io/DirectX-Specs/d3d/RelaxedCasting.html). A documentação dos loads não estabelece como uma GPU determinada executará um store de tipo incompatível. Colapso total em UNORM seria uma previsão testável, não um fato da sessão.

## Promoções

[host.rs, 911–1021](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/host.rs#L911) protege automaticamente só os dois compute solares `2f03a2df10503cef`, `9991e29feaa26e3e`. O 2620 e os dois ScreenSpace estão elegíveis para promoção. E/lower.rs 341–348, 502–510, 11652–11798 e E/abi.rs 535–553 ativam o planejador por padrão. Ele escolhe por candidato, peso e orçamento. A elegibilidade não implica que cada recurso tenha sido promovido ou que haja corrupção. `LARP_CLASSIFIER_UINT` em E/by_hash.rs 697–711 só seleciona três outros hashes de buffers de flags e não muda essas texturas.

O plano de G/pipeline/host.rs 1361–1520 separa entradas simples e bundles. [draw.rs, 5571–5578, 5672–5790, 8339–8396 e 8496–8540](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/draw.rs#L8496) resolve as tabelas. Uma raiz ausente, entrada fora de alcance ou record ausente pode resultar em view nula da dimensão certa. O caminho calcula `table + 32 × entry`, e o bundle pode preencher lacunas com nulos. São pontos concretos para comparar o endereço, a geração do descritor, o recurso final e os slots de destino com a via sem promoção. A dimensão 2D correta sozinha não garante que o recurso ou o formato esteja correto.

[shader_cache.rs, 293–356, 387–404, 717–833](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/shader_cache.rs#L387) distingue tradução base e não promovida. A lista lean é um seletor de pipeline. Usa a variante existente, sem invalidar todas as traduções. Ela também desliga packed shifts. Mesmo uma melhora isolada nesse teste localiza a família de mudanças, sem provar que o defeito seja especificamente da UAV promovida. Os sete HLSL acessam o heap e não se tornam shaders de store inteiro com essa variável.

### Correspondência com as traduções persistidas

Decodifiquei VSH5, estágio 7 ou 5, nos arquivos de pelo menos 5.000 bytes. Comparei o conjunto de pares (root slot, deslocamento em DWORDs / 8) dos recursos nativos SRV/UAV com a união de slot_views, promoted_srvs, promoted_table_srvs e promoted_table_uavs. A distância por diferença simétrica foi **zero e única** para cada um dos três CS nesses candidatos. O segundo melhor teve, respectivamente, 10, 3 e 3 diferenças. Para o PS padrão há dois candidatos exatos com a mesma conclusão de tipo. Este é um vínculo por interface, não por reprodução da chave do build. Não identifica o PSO final nem exclui fallback de layout na execução.

| Família | Prefixo da chave VSH5 | DXIL em bytes | CBV / SRV raiz / SRV tabela / UAV tabela promovidos | Entradas relevantes |
|---|---|---:|---|---|
|2620|[0ae88b208e5e8b63](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/shaders/0a/e88b208e5e8b63dc0993863b314b258a8f88df526765dcbb5b3b2c29d1871f)|123792|2 / 1 / 14 / 8|UAVs 2D da tabela 1, entradas 26 e 23 em u6 e u7. Entradas 14, 21, 24 e 25 continuam no caminho comum.|
|eb9a|[67a80280c1d17b95](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/shaders/67/a80280c1d17b953c571c3152fa6ad80252eb45e06a0d5080751bbaddbc29ff)|82648|4 / 3 / 17 / 7|Tabela 1, entradas 10 e 11 → u3 e u4, shape 2.|
|e6ac|[5279afc8bccd30c4](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/shaders/52/79afc8bccd30c479a05cedb66358a8ffb557bec22757ba3a20bf772e684148)|79092|4 / 3 / 18 / 7|Tabela 1, entradas 10 e 11 → u1 e u2, shape 2.|
|TL A|[1f4f6fdf14db27fc](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/shaders/1f/4f6fdf14db27fc99ad68c9f2d202a9962cc13fee892e646b0894f1a21e4840)|56374|2 / 5 / 41 / 0|Tabela 0, entradas 121 e 145 → t9 e t10, shape 130, bundle de 41 SRVs.|
|TL B|[6705aaae2bad72ce](C:/Sant-VI-dev/Sant-VI-Next/partida/cache/shaders/67/05aaae2bad72ce4a7dfd6da7330aa7e4fe1c130b71af8e155fd1afc79a8c89)|59118|2 / 5 / 41 / 0|Tabela 0, entradas 121 e 145 → t9 e t10, shape 130, bundle de 41 SRVs.|

A **assimetria de tipo existe nas interfaces encontradas**. Em E/mod.rs 485–502 e E/lower.rs 11782, 11876, 130 = 0x82 indica Texture2D uint, enquanto 2 indica Texture2D sem bit inteiro. Os dois ScreenSpace promovem ambas as saídas +0x140 e +0x160 como shape 2. Os candidatos TL promovem as duas entradas como 0x82. Em G/draw.rs 8510–8517 e 8620–8671, comparar a forma básica mascara o bit de tipo. Assim uma forma 2D compatível não detecta por si uma conversão UINT/UNORM. G/descriptor/host.rs 2189 e 2291 usa o bit ao criar views nulas. O teste lean separa o caminho de binding, mas mantém a diferença de tipagem entre store e load. Se der negativo, a investigação de formato continua válida.

## Captura decisiva e intervenção mínima

1. Registrar dois tiles adjacentes da mesma luz, um na borda e outro íntegro. Capturar Medium desde o início e Low como controle. Identificar o dispatch efetivo, incluindo argumentos indiretos, hash do PS, coordenadas internas e origem da luz. Coletar três quadros parado e três em movimento. Conferir o bit 0 de CBV +5696, byte +136, largura em slots no +80 e capacidades. Verificar se o primeiro erro já existe antes de RR.
2. No classificador, anotar luzes candidatas, aceitas, descarte por limite, lista de destino e máscara. No trace registrar visibilidades antes da redução, min/max, classes, variância, limiar, contador retornado, capacidade e E. Separar constante legítima, constante por limiar, falha por lotação e slot válido. Para um tile misto em que E≤255, testar temporariamente reservar só para tiles mistos com capacidade disponível. Se funcionar, corrigir o predicado, a entrada do limiar ou o orçamento segundo o contador. Nunca forçar índices fora da capacidade.
3. Para E≥256, comparar tabela e região 8×8 depois do trace, depois de cada filtro e no draw TL. Verificar byte a byte destino e histórico. Rastrear em `fits` pedido e resultado, ID do recurso, offsets, formato de criação, SRV/UAV, mip, slice, lifetime, barreira, estado, PSO lean/promovido e slot de heap. Conferir TL 121/145 contra os **recursos** vistos no trace, não pelo mesmo número de binding. Reservas distintas que apontem para a mesma região exigem revisar contador, ordem e alias. Se a tabela estiver boa no produtor e zerada no leitor, atacar a view do leitor, sua sincronização ou o remapeamento do heap.
4. Avaliar em bancada posterior um padrão de bytes 0, 1, 3, 15, 63, 64, 127, 128, 192, 252, 255 e entradas 255, 256, 257, último slot e sentinela. Comparar readback bruto, shader typed uint compatível e shader atual. Se houver substituição 62→61 indevida, conservar a família tipada apropriada desde a criação com views válidas e validar os dois sentidos. Se houver apenas incompatibilidade de tipo no store, especializar os emissores e respectivos handles, inclusive plano 0x405/0x409, e os helpers HLSL somente para os bindings comprovados. Sem trocar todos os `heap_rwtex2d`.
5. Se apenas lean resolver, restringir o guard ao hash e combinação comprovados até corrigir a resolução do descritor. Se o atlas já estiver correto antes de TL e a iluminação errar, investigar os loads 0x2938 e 0x2a98, seleção dos nibbles e as variantes do material. Se TL estiver correto antes da reconstrução, só então isolar RR. Critério de sucesso — a borda mista preserva gradação espacial em Medium, sem perda de luzes, sem novas falhas em movimento e sem degradar Low. Nenhuma dessas alterações foi aplicada.

## Evidência externa cruzada

Consultei via `gh api` as 19 entradas indicadas e seus comentários disponíveis. [larpcity/larp#2806](https://github.com/larpcity/larp/issues/2806), [#3096](https://github.com/larpcity/larp/pull/3096) e #4128 responderam HTTP 451. Não atribuo conteúdo não lido à discussão. O vínculo entre a issue 2806 e a correção 3096 é documentado no comentário local, histórico `efcd2aed` e no [Vodka #468](https://github.com/skuza-oss/vodka/pull/468). O número 2806 **de Vodka** trata de alocações do histórico e é outro assunto.

- [#740](https://github.com/skuza-oss/vodka/issues/740) é v0.6.1 e relata aproximadamente 16 pixels de tela. [#1183](https://github.com/skuza-oss/vodka/issues/1183), [#1601](https://github.com/skuza-oss/vodka/issues/1601), [#1431](https://github.com/skuza-oss/vodka/issues/1431), [#1269](https://github.com/skuza-oss/vodka/issues/1269) e [#1553](https://github.com/skuza-oss/vodka/issues/1553) corroboram ocorrências já na 0.7.0. [#1865](https://github.com/skuza-oss/vodka/issues/1865) relata os três níveis em 0.7.1 e [#3067](https://github.com/skuza-oss/vodka/issues/3067) compara Ultra e Low em 0.7.5. Não são medições idênticas de oito pixels internos. A cronologia antecede a adoção ampla de promoções em `60e4ffd2`.
- [#468](https://github.com/skuza-oss/vodka/pull/468) também encontrou nove assinaturas e testou dois WaveWide juntos numa 4080 Super. [#533](https://github.com/skuza-oss/vodka/pull/533) reúne atlas, 64 luzes, água e EXEC. Foi fechado com pedido de separação. [#330](https://github.com/skuza-oss/vodka/pull/330), [#331](https://github.com/skuza-oss/vodka/pull/331) e [#996](https://github.com/skuza-oss/vodka/pull/996) tratam de cobertura e substituições RT. Rodar os cinco programas não valida a semântica da tabela.
- [#2171](https://github.com/skuza-oss/vodka/issues/2171) e [#2230](https://github.com/skuza-oss/vodka/issues/2230) documentam a regressão de 0.7.2 e alívio com 0.7.3. Há relato de 5090 no primeiro em que as sombras locais acima de Low continuam ruins. [#2438](https://github.com/skuza-oss/vodka/pull/2438) fornece o seletor lean. [#2448](https://github.com/skuza-oss/vodka/issues/2448) inclui materiais e roupas piscando e [#2549](https://github.com/skuza-oss/vodka/issues/2549) mistura moving shadows com stutter. Nenhum isola os três hashes.
- [#1614](https://github.com/skuza-oss/vodka/pull/1614) corrige comunicação de uma entrada já escolhida. [#2460](https://github.com/skuza-oss/vodka/pull/2460) corrige a redução de Full. [#3051](https://github.com/skuza-oss/vodka/pull/3051) e [#3186](https://github.com/skuza-oss/vodka/pull/3186) tratam de gravação paralela e estados de iluminação/céu. Eles não demonstram correção dos limiares, das views ou da diferença de curva.

## Apêndice — outros programas e permutações

Inventário reproduzível por hash, sem inferência de uso naquela cena. Omiti os sufixos internos _XXXXXXXX_Wrapped e os prefixos CS_ e TL_PS_ onde óbvios.

| Registro | Programa relacionado por nome | Hash |
|---:|---|---|
|879|ShadowTileSimpleClear|`1580e5a72e54fcdf`|
|883|ShadowTileClassify|`9991e29feaa26e3e`|
|885|ShadowTileBalanceRTCost|`7b2c3c1db2298f44`|
|886|CopyShadowTileCounts|`1b665832ef2a0ca6`|
|1023|ResetShadowMaskScreenBounds|`0f0b95cf52ddeb26`|
|1024|ComputeShadowMaskVTableOffsets|`3cfb50ada169b379`|
|1972|ClearShadowMask|`e22a5d3d6857a2f5`|
|1973|GenerateShadowMasks|`bc76c37f9fa3672b`|
|1975|GenerateShadowMasks_Raytraced|`12b0005a30bc18a9`|
|1976|GenerateShadowMasks_Checkerboard|`208e39fafbdf639d`|
|1977|GenerateShadowMasks_RaytracedCheckerboard|`b53dd5baea7ac7da`|
|1978|GenerateShadowMasks_HairOnly|`0a5ecfee6b79e13b`|
|1979|GenerateShadowMasks_Checkerboard_NoHair|`5cf00dc39042edaf`|
|1980|GenerateShadowMasks_SampleHairScreenSpace|`2889c21328c69e58`|
|1981|GenerateShadowMasksCheckerboard_SampleHairScreenSpace|`47608b6c13152cd1`|
|1982|GenerateShadowMasksHairOnly_SampleHairScreenSpace|`888af37a584acf98`|
|1983|SetShadowMaskIndirectArgs|`495c6013589afd60`|
|1984|CopyTempVtableData|`2818f3c910f74e70`|
|1985|DilateDenoiseInfo|`03546d9c50d82518`|
|1986|CopyDenoiseInfo|`2f0101814913d7df`|
|1987|ClearDenoiseInfo|`16a299aaa23d8bfb`|
|1988|DenoiseShadowMaskLDS|`a7ea75e2653e54d1`|
|1989|DenoiseShadowMask|`04e36794ef6fdf63`|
|1990|DenoiseShadowMaskPoissonDisc|`b1eb5db361c10621`|
|1991|DenoiseShadowMaskLDSPacked|`0ea6fac38d096770`|
|1992|DenoiseShadowMaskPacked|`1963cfb471a3cf19`|
|1993|DenoiseShadowMaskPoissonDiscPacked|`c07823591d4c66c0`|
|1994|SetRTShadowsIndirectArgs|`c331a83aa58c3d33`|
|2979|ShadowMaskPrunePrescalarizedLightMask|`307e048e4cdd99d4`|

### Todos os leitores TL_PS encontrados

A segunda coluna é a variante padrão do nome na primeira. A terceira inclui o prefixo NoDir_. Usar uma permutação por vez ou um par material/NoDir quando o draw ainda não estiver identificado.

| Sufixo de TL_PS_ | Com direção | NoDir |
|---|---|---|
|PBR_MATERIAL_STANDARD|`1cd9bc634417a981`|`48e74d16cbfa45e3`|
|PBR_MATERIAL_STANDARD_WETNESS|`a2f4056b21115d43`|`d36c1d9b2c71eb0e`|
|PBR_MATERIAL_STANDARD_UNDERWATER|`6118bc6caf96212f`|`318677e7a4d285a0`|
|PBR_MATERIAL_STANDARD_GLOBAL_GLINTS|`d9355e2acf83e22b`|`63fcf180886f3ee9`|
|PBR_MATERIAL_CLEARCOAT|`d45b2b89640bf050`|`64952657564ac80b`|
|PBR_MATERIAL_CLEARCOAT_WETNESS|`aad45a3abf2dd14e`|`f9ee29866711515f`|
|PBR_MATERIAL_CLEARCOAT_UNDERWATER|`92b0b849091e5555`|`aad19532d7780c6c`|
|PBR_MATERIAL_CLEARCOAT_GLOBAL_GLINTS|`d224d52e1668c641`|`a236719883c0b1d8`|
|PBR_MATERIAL_ANISOTROPY|`e9dc7a3acfe9caae`|`b9bc79bfd0277e66`|
|PBR_MATERIAL_ANISOTROPY_WETNESS|`ba7e8d0c6d4fe972`|`2b4c23611363ca49`|
|PBR_MATERIAL_ANISOTROPY_UNDERWATER|`a243de59b2d011e6`|`19a0f73f65b212da`|
|PBR_MATERIAL_ANISOTROPY_GLOBAL_GLINTS|`d1ca004ed00c1243`|`bfbae74e962864b5`|
|PBR_MATERIAL_IRIDESCENCE|`c486b5b0998694d8`|`5681f3efec027bb3`|
|PBR_MATERIAL_IRIDESCENCE_WETNESS|`c8c9598f8c4da0f7`|`657fde7e6b7c5022`|
|PBR_MATERIAL_IRIDESCENCE_UNDERWATER|`995ba081f7e2b0cd`|`ea9a83af99e236cf`|
|PBR_MATERIAL_IRIDESCENCE_GLOBAL_GLINTS|`5b9c019537e61e8c`|`7de7af880c99a7e4`|
|PBR_MATERIAL_EMISSIVE|`1b14318ca02eeada`|`612df2975f0911b8`|
|PBR_MATERIAL_EMISSIVE_WETNESS|`9f4fb3cfc4b1ade5`|`926aa2a378c45939`|
|PBR_MATERIAL_EMISSIVE_UNDERWATER|`3e7b4f542f8df12c`|`300260edd2874f2d`|
|PBR_MATERIAL_EMISSIVE_GLOBAL_GLINTS|`f3a9177bae9cd87f`|`0390f2214e12203c`|
|PBR_MATERIAL_TRANSLUCENCY|`a9a0b814cd938ec0`|`1702071f810bed34`|
|PBR_MATERIAL_TRANSLUCENCY_WETNESS|`05a8a301c0003780`|`3be5dacd1837226a`|
|PBR_MATERIAL_TRANSLUCENCY_UNDERWATER|`0d95a0ceb34fc6f1`|`ab5a4fcfd3397eff`|
|PBR_MATERIAL_TRANSLUCENCY_GLOBAL_GLINTS|`4757c84de337930b`|`49669a09b183ba66`|
|PBR_MATERIAL_HAIR|`e5a6ec7657990b89`|`a944b2f732760372`|
|PBR_MATERIAL_HAIR_WETNESS|`8be3f98f633e3561`|`6714207ed48b0464`|
|PBR_MATERIAL_HAIR_UNDERWATER|`6992feba843e3b84`|`a526d35fb055216b`|
|PBR_MATERIAL_HAIR_GLOBAL_GLINTS|`0267195778c9df59`|`0ec92cc4249a78bb`|
|PBR_MATERIAL_SHEEN|`78a7a69c077ecfdc`|`21e71a8255a23fba`|
|PBR_MATERIAL_SHEEN_WETNESS|`2891d4c723a11554`|`04fd420176be05c1`|
|PBR_MATERIAL_SHEEN_UNDERWATER|`960a7c706257ea0b`|`b3cee404a0434d80`|
|PBR_MATERIAL_SHEEN_GLOBAL_GLINTS|`50a37379dcc6c285`|`aebdbf9ce0be6d84`|
|PBR_MATERIAL_GLINTS|`a4d6fe2c1450281b`|`8dc057ff021fc7f1`|
|PBR_MATERIAL_GLINTS_WETNESS|`fd940a43c740ed46`|`c01891759d6c4f2f`|
|PBR_MATERIAL_GLINTS_UNDERWATER|`c3b4b08090e25acf`|`05e66d0be49e027a`|
|PBR_MATERIAL_GLINTS_GLOBAL_GLINTS|`7d6080c4c5f3ac28`|`53ee2d9052165a37`|
|PBR_MATERIAL_RETROREFLECTION|`017e20bf5d2a2258`|`6779f6d8f122374e`|
|PBR_MATERIAL_RETROREFLECTION_WETNESS|`d75041520a656dbf`|`5911a3b7090199fb`|
|PBR_MATERIAL_RETROREFLECTION_UNDERWATER|`fccd4ff79c0c664d`|`3e8ad5988701d3f6`|
|PBR_MATERIAL_RETROREFLECTION_GLOBAL_GLINTS|`fab944690f736227`|`c599cd4c00f942b6`|
|PBR_MATERIAL_HAZE|`be640574342f9145`|`c78c88091754e7c2`|
|PBR_MATERIAL_HAZE_WETNESS|`ebc77e1cefd43d5f`|`9d611ede930e5962`|
|PBR_MATERIAL_HAZE_UNDERWATER|`839a71b2ae1ed3cc`|`edb2f543cc59a381`|
|PBR_MATERIAL_HAZE_GLOBAL_GLINTS|`ad88120e5ccc108a`|`039cf97cb3885bc0`|
|PBR_MATERIAL_DIFFRACTION|`47072c7c53d05ebc`|`98c5128c42d140fe`|
|PBR_MATERIAL_DIFFRACTION_WETNESS|`0ee1af2a410b17d8`|`a054e7d60e882066`|
|PBR_MATERIAL_DIFFRACTION_UNDERWATER|`15a5b58a3a22df2a`|`5c328c66aebf35c2`|
|PBR_MATERIAL_DIFFRACTION_GLOBAL_GLINTS|`8c7541bdc15a9357`|`bd0f6e95fd3667a0`|
|PBR_MATERIAL_RADIAL_DIFFRACTION|`823fb4575dcee101`|`2b12548ea9a26733`|
|PBR_MATERIAL_RADIAL_DIFFRACTION_WETNESS|`fd7e2d86959f135e`|`23833b143a9df9a1`|
|PBR_MATERIAL_RADIAL_DIFFRACTION_UNDERWATER|`3406fa59069f6845`|`c9fd5909b862647c`|
|PBR_MATERIAL_RADIAL_DIFFRACTION_GLOBAL_GLINTS|`7db0b7dbe9198665`|`ec911cb3a92d21b4`|
|PBR_MATERIAL_CLEARCOAT_ANISOTROPY|`509c6f5687ee4a8a`|`611b6752059e35b4`|
|PBR_MATERIAL_CLEARCOAT_ANISOTROPY_WETNESS|`f58238fa543d5ce3`|`0add77586f25189d`|
|PBR_MATERIAL_CLEARCOAT_ANISOTROPY_UNDERWATER|`eb4f145a7e0568ee`|`56547b837d9925bd`|
|PBR_MATERIAL_CLEARCOAT_ANISOTROPY_GLOBAL_GLINTS|`c27fb3744d6285f9`|`3d479ec704a173fa`|
|PBR_MATERIAL_CLEARCOAT_DIFFRACTION|`801757b6b310456b`|`bd8c9aae0855b150`|
|PBR_MATERIAL_CLEARCOAT_DIFFRACTION_WETNESS|`ecdb5b426197607e`|`c0a91bf2b86b59ba`|
|PBR_MATERIAL_CLEARCOAT_DIFFRACTION_UNDERWATER|`56f461b68c70d514`|`652059bbff01b947`|
|PBR_MATERIAL_CLEARCOAT_DIFFRACTION_GLOBAL_GLINTS|`f7bfa8a415de8b34`|`88e20064789770e2`|
|PBR_MATERIAL_CLEARCOAT_RADIAL_DIFFRACTION|`b83c0eb36755cd84`|`92ef2381790a1276`|
|PBR_MATERIAL_CLEARCOAT_RADIAL_DIFFRACTION_WETNESS|`80879448645a5770`|`71fd409891c40b7a`|
|PBR_MATERIAL_CLEARCOAT_RADIAL_DIFFRACTION_UNDERWATER|`28c70aed49666625`|`9ea0bbe23e1d1aad`|
|PBR_MATERIAL_CLEARCOAT_RADIAL_DIFFRACTION_GLOBAL_GLINTS|`6207482024c5fd9b`|`ef4be25f16f19a5e`|
|PBR_MATERIAL_CLEARCOAT_IRIDESCENCE|`f7856b17a664eb79`|`4208aa08680e120d`|
|PBR_MATERIAL_CLEARCOAT_IRIDESCENCE_WETNESS|`20ff9e83842556e7`|`78f880b15bdf527c`|
|PBR_MATERIAL_CLEARCOAT_IRIDESCENCE_UNDERWATER|`c268a62e75a6e6cd`|`af2eb4e9bca12fb6`|
|PBR_MATERIAL_CLEARCOAT_IRIDESCENCE_GLOBAL_GLINTS|`b0911551ad4565d9`|`45fe0471e151b08b`|
|PBR_MATERIAL_CLEARCOAT_GLINTS|`b2b24814c181f319`|`7b53bfb908e600dc`|
|PBR_MATERIAL_CLEARCOAT_GLINTS_WETNESS|`bc2a04b36a530fb6`|`5c0525c0cfb49a4c`|
|PBR_MATERIAL_CLEARCOAT_GLINTS_UNDERWATER|`8efefcb585ea794b`|`d1bab293b9855d7a`|
|PBR_MATERIAL_CLEARCOAT_GLINTS_GLOBAL_GLINTS|`d3195a49f8539847`|`c98ebb5a3f6ddddf`|
|PBR_MATERIAL_SHEEN_ANISOTROPY|`eb85ee57dc64978f`|`e719b4c6e4da60b5`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_WETNESS|`0296ce709dc01870`|`9c51ec9ad7c1e018`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_UNDERWATER|`e3c5c6e1a15f4cd2`|`5af770c45604f8ce`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_GLOBAL_GLINTS|`ce940b37ace91453`|`346ead06ac8c69f3`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_SSS|`677ea27c05f1a634`|`5a53c4e2b9144bea`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_SSS_WETNESS|`a9dca1630af9a7e2`|`1dfc591be994933e`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_SSS_UNDERWATER|`bb126ca8a9cffa15`|`c54460b5beb4c89e`|
|PBR_MATERIAL_SHEEN_ANISOTROPY_SSS_GLOBAL_GLINTS|`355dc0e2e6c6be4e`|`ceb1dd7abc4d2de3`|
|PBR_MATERIAL_SHEEN_IRIDESCENCE|`95088e9dd85295fd`|`9ae1a9dbf3fb93b7`|
|PBR_MATERIAL_SHEEN_IRIDESCENCE_WETNESS|`40bb538794d42890`|`e96f7139032f8f5d`|
|PBR_MATERIAL_SHEEN_IRIDESCENCE_UNDERWATER|`7359cd38fb6f4e5f`|`bf18e2718c0d440e`|
|PBR_MATERIAL_SHEEN_IRIDESCENCE_GLOBAL_GLINTS|`3ba6df7a0d8ce9cc`|`bb7f9baf4d309834`|
|PBR_MATERIAL_EYE|`c18de7d104e56b65`|`4f09104daf5ba5ca`|
|PBR_MATERIAL_EYE_WETNESS|`a9e081652a1aef19`|`7f1732ffa6159eb1`|
|PBR_MATERIAL_EYE_UNDERWATER|`de68993bba6ad983`|`5d6f22410f5949b7`|
|PBR_MATERIAL_EYE_GLOBAL_GLINTS|`70b3df8090a47177`|`c269316a8fb1aef4`|
|PBR_MATERIAL_EYE_RETROREFLECTION|`f51f10b884794568`|`54d209e7e321ba05`|
|PBR_MATERIAL_EYE_RETROREFLECTION_WETNESS|`dc17f8b88d0e48a4`|`e6f7b6d9e22cd324`|
|PBR_MATERIAL_EYE_RETROREFLECTION_UNDERWATER|`1cfc0a2558857e87`|`1fa497691eb7c266`|
|PBR_MATERIAL_EYE_RETROREFLECTION_GLOBAL_GLINTS|`187f053719d2206e`|`17761234145ad256`|
|PBR_MATERIAL_EMISSIVE_RETROREFLECTION|`785ec243988600c6`|`2c8d50980febb198`|
|PBR_MATERIAL_EMISSIVE_RETROREFLECTION_WETNESS|`112608299bba6140`|`84b8a5a6f75d51ab`|
|PBR_MATERIAL_EMISSIVE_RETROREFLECTION_UNDERWATER|`c37f4bac82b9a6a2`|`a85222eff5bb9244`|
|PBR_MATERIAL_EMISSIVE_RETROREFLECTION_GLOBAL_GLINTS|`344e304452dc72d5`|`4ce2194772fb9fec`|
|PBR_MATERIAL_EMISSIVE_DIFFRACTION|`ebe3cfbb7f589b5a`|`2df9f97cd6586068`|
|PBR_MATERIAL_EMISSIVE_DIFFRACTION_WETNESS|`19fa793c58887164`|`76c4122122312996`|
|PBR_MATERIAL_EMISSIVE_DIFFRACTION_UNDERWATER|`dbbaadd28af3826d`|`0d17116cce6cd5e3`|
|PBR_MATERIAL_EMISSIVE_DIFFRACTION_GLOBAL_GLINTS|`1a7dbcfb216ed984`|`739489f726fc39f8`|
|PBR_MATERIAL_RETROREFLECTION_DIFFRACTION|`68f05ab862676b0d`|`81e89c94c362212c`|
|PBR_MATERIAL_RETROREFLECTION_DIFFRACTION_WETNESS|`252d7d1918382b30`|`91c9a0113a71a427`|
|PBR_MATERIAL_RETROREFLECTION_DIFFRACTION_UNDERWATER|`911d7fc4b8c8a0f2`|`e976a8bdc0d7f6a6`|
|PBR_MATERIAL_RETROREFLECTION_DIFFRACTION_GLOBAL_GLINTS|`4683848e84952ab8`|`b73d6a34ed8d2839`|
|PBR_MATERIAL_TERRAIN_GLINTS|`60aa3af524b8e3d4`|`7e39ed4b99383eeb`|
|PBR_MATERIAL_TERRAIN_GLINTS_WETNESS|`ae6cafce2e785964`|`6f6b8d4baad18e0c`|
|PBR_MATERIAL_TERRAIN_GLINTS_UNDERWATER|`2374acfc10e2856d`|`fd9018fe65219125`|
|PBR_MATERIAL_TERRAIN_GLINTS_GLOBAL_GLINTS|`bb51a45b65f368b0`|`cf9d724bb88153e6`|
|PBR_MATERIAL_TERRAIN_GLINTS_TRANSLUCENCY|`a36c8b6617d1f517`|`8e7bd6d0b2ecdc6f`|
|PBR_MATERIAL_TERRAIN_GLINTS_TRANSLUCENCY_WETNESS|`49e779574d6106dd`|`c27a93c925d7e8ae`|
|PBR_MATERIAL_TERRAIN_GLINTS_TRANSLUCENCY_UNDERWATER|`ea322c5300aa2796`|`2e51149d58cc6777`|
|PBR_MATERIAL_TERRAIN_GLINTS_TRANSLUCENCY_GLOBAL_GLINTS|`bebbced6b695d236`|`b98a0ae5593e6369`|
|PBR_MATERIAL_BLURTRANSMISSION|`0e44bcc54eaebe5f`|`cfa481f13ee33032`|
|PBR_MATERIAL_BLURTRANSMISSION_WETNESS|`0aabf9978d6c1976`|`5257b845b0f23ebc`|
|PBR_MATERIAL_BLURTRANSMISSION_UNDERWATER|`cf56badd6a32cc9d`|`70f21bca39f8ad66`|
|PBR_MATERIAL_BLURTRANSMISSION_GLOBAL_GLINTS|`71996c117964b3e3`|`7e61ded8e3ae2371`|
|PBR_MATERIAL_SKIN|`01999631eaafe981`|`e3bcc5316b65b7b0`|
|PBR_MATERIAL_SKIN_WETNESS|`2c062bc42807dc97`|`7fb750dd116507fe`|
|PBR_MATERIAL_SKIN_UNDERWATER|`a836ba3bd6a5b237`|`60b227610d3c32bc`|
|PBR_MATERIAL_SKIN_GLOBAL_GLINTS|`323b3764101b1296`|`f53ce31234b74ced`|
