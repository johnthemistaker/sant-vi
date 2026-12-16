# Sombras RT locais em blocos de 8×8 · perícia HLSL e DXIL

**Sant-VI Next · sant/v075-full · 102ef1b742eafd389e34928dca80779383a068da**

## Resultado para a coordenação

O teste ao vivo informado pelo usuário isola a dependência do modo de sombra local. Na RTX 5060 Ti, Series S, 1280×720 internos e 1920×1080 de saída, 8 × 1,5 = 12 pixels. A troca de medium para low removeu imediatamente os degraus na mesma cena. É uma boa razão para inspecionar a decisão por tile. Sozinha, a troca não identifica qual produtor, filtro ou consumidor da iluminação executou para aquela luz.

**Há dois defeitos independentes que podem descartar detalhe sub-tile antes de escrever o atlas.** O primeiro tem contraexemplo determinístico e o segundo depende da ordem de execução.

1. **Half e FullAdaptive classificam incorretamente pares de pixels.** O curto-circuito escalar de HLSL 2021 exclui do segundo voto as lanes com pixels diferentes. O DXIL instalado contém os quatro desvios. Um tile com até 31 dos 64 pixels discordantes pode virar uma única constante mesmo com variância alta e espaço livre. A correção deve ser testada nos dois shaders.
2. **Quarter e Eighth têm corrida na redução em groupshared.** Todas as lanes inicializam os mesmos endereços, intercalam atômicas com loads comuns e reutilizam os extremos sem sincronização. Os dois DXIL preservam o problema. Recomendo redução por permutações da wave, respeitando a disposição intercalada de Quarter.
3. **O histórico e o parâmetro do filtro têm múltiplos escritores em quatro produtores.** Há ainda um acesso tipado e outro raw ao mesmo descritor do contador/limiar nos cinco. São problemas distintos que merecem correção ou verificação de binding. Nenhum deles requer alterar a fórmula de variância.
4. **Não encontrei um formato antigo em nenhum dos 35 pontos de decodificação nem nos 17 pontos estáticos de empacotamento.** O mapa de coordenadas dos cinco produtores cobre todos os 64 texels exatamente uma vez por atlas, sob as condições de entrada descritas abaixo. A tabela pode legalmente receber apenas um valor de 0 a 255. Nessa situação o shader ignora todos os stores do bloco.

**Limite da conclusão.** O código prova os defeitos e o mecanismo para produzir blocos. Não há captura de uma célula afetada, dos descritores reais nem do SASS da GPU. Não há fundamento para declarar que uma única dessas falhas explique todas as sombras do poste. A seção final define o teste que separa essas hipóteses.

## Evidência e convenções

Somente leitura de fontes e binários. Nenhuma compilação, abertura do jogo, alteração de build, cache ou repositório. Análise aritmética feita em memória. As referências H, Q, E, A, F, B, C indicam linhas HLSL a partir de 1. D-H, D-Q etc. indicam linhas do stdout completo de `dxc.exe -dumpbin arquivo.compute.dxil`, incluindo comentários e linhas vazias, com o SDK `10.0.26100.0\x64` de `C:\Program Files (x86)\Windows Kits\10\bin`. O diretório dos instalados é `C:\Sant-VI-dev\Sant-VI-Next\bin\shader-replace`. A coluna final é o hash interno impresso pelo DXC, distinto do SHA-256.

| Ref. | Fonte em [shaders/replace](../../src/shaders/replace/) | Grupo / wave | Hash DXIL do dump |
|---|---|---|---|
| H | [002e93a6cc2aa355.compute.hlsl](../../src/shaders/replace/002e93a6cc2aa355.compute.hlsl) · Half | 32 / 32 | 5c41f303469673f30be56699f35334e5 |
| Q | [0e64f14fae060d04.compute.hlsl](../../src/shaders/replace/0e64f14fae060d04.compute.hlsl) · Quarter | 32 / 32 | 394fde2d708c80d4a980c9e1bf01f23c |
| E | [96ccb14ef981fd85.compute.hlsl](../../src/shaders/replace/96ccb14ef981fd85.compute.hlsl) · Eighth | 32 / 32 | bde00ee2f32d8751732ab2e46551dbdf |
| A | [dbdbf36298727135.compute.hlsl](../../src/shaders/replace/dbdbf36298727135.compute.hlsl) · FullAdaptive | 32 / 32 | 6f057a7d8def8c18b371f636a990ebe0 |
| F | [07c93bfb77fecebb.compute.hlsl](../../src/shaders/replace/07c93bfb77fecebb.compute.hlsl) · Full | 64 / 32 | b3ef9295f7679d7b30516a3f6cb46ca3 |
| B | [b1eb5db361c10621.compute.hlsl](../../src/shaders/replace/b1eb5db361c10621.compute.hlsl) · 1 registro | 64 / 32 | 70728cdcb54a13c655792869a8da1e39 |
| C | [c07823591d4c66c0.compute.hlsl](../../src/shaders/replace/c07823591d4c66c0.compute.hlsl) · 2 registros | 64 / 32 | 8b6a5191458e26f119b4b83e066a7f43 |

I designa [trace_shadow_rays.hlsli](../../src/shaders/replace/trace_shadow_rays.hlsli). Os sete SHA-256 calculados conferem com [build.json](C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json). Os cinco produtores também conferem com [new.json](../shadows-fix/new.json) de [compile.py, linha 19](../shadows-fix/compile.py#L19), que invoca `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. Para Q e E, respectivamente, os SHA-256 são `11a4b4eaf90f26e33d3834c4238827ab0f687c7b9e156a7c32878fdd6797abee` e `05c6552e8122994dd100fdb4096ab1f2b83803082714a51203714f00a01ab2cf`. Não inferi flags de compilação dos filtros pelo hash.

O [log da sessão 20261215-221121-319-15548](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-221121-319-15548/play.log.err) identifica o commit na linha 1, 95 substituições utilizáveis e zero recusas na 3. Registra `shader replaced` para B, C, Q, F, E, H e A nas linhas 161, 162, 165, 166, 167, 168 e 231. Isso comprova a seleção das substituições durante a sessão. Um registro de criação do shader não prova dispatch para uma luz específica, frequência, associação ao preset ou conteúdo de UAV.

## 1. Defeito determinístico em Half e FullAdaptive

H 4257–4266 produz o primeiro byte `a=_17485`, o segundo `b=_17487` e as classes `ca=_17483`, `cb=_17480`. A 8217–8223 usa `_33228, _33229, _33231, _33227`. H 4268–4284 e A 8225–8241 fazem primeiro o teste de uniformidade de `a`. Se ele passa, a expressão que deveria testar o par equivale a

```hlsl
// Representação do defeito, também aplicado às classes
same = (b == a) && (WaveActiveBallot(b != WaveReadLaneFirst(b)).x == 0);
```

Em [HLSL 2021](https://devblogs.microsoft.com/directx/announcing-hlsl-2021/), o segundo operando de `&&` só é avaliado onde o primeiro passa. Se todos os `a` são A0, as únicas lanes participantes do segundo voto já satisfazem `b=A0`. O voto vira uma tautologia nesse subconjunto. Lanes excluídas obtêm falso localmente. O líder vê verdadeiro se o par dele é igual. Isso também corrompe a escolha entre limiar do buffer e zero quando apenas o segundo membro da classe varia.

| Caso | Comparação e salto no DXIL instalado | Voto já restrito | Junção |
|---|---|---|---|
| H visibilidade 4274 | D-H 7966–7967, `%6947 = icmp eq i32 %6936, %6935`, `br i1 %6947` | 7970–7978, lê inclusive `%6935` por já saber da igualdade | 7982–7987 |
| H classe 4283 | D-H 8000–8001 | 8004–8012 | 8016–8021 |
| A visibilidade 8231 | D-A 14658–14659 | 14662–14670 | 14674–14675 |
| A classe 8240 | D-A 14692–14693 | 14696–14704 | 14708–14709 |

**Contraexemplo mínimo.** Em todas as lanes, primeiro pixel 0. Segundo pixel 0 exceto lane 1, que vale 255. Classes iguais. A lane 0 sobrevive ao curto-circuito, a 1 sai do voto. A comparação entre as lanes restantes passa. Nas linhas H 4291, 4305, 4310, 4345–4347 ou A 8250, 8264, 8269, 8304–8306 o líder escolhe sentinela por dupla uniformidade. O valor publicado é 0, o único pixel claro some. A variância correta de valores 0/1 é 63/4096 = 0,015380859375. Com limiar zero e vaga, a decisão correta seria alocar. Mesmo com 31 segundos pixels claros fora da lane 0 a falha persiste, embora V = 1023/4096 = 0,249755859375. Inverter luz e sombra produz o caso recíproco. Quando os primeiros pixels já variam, este defeito específico não mascara a variação de visibilidade. Isso limita seu poder de explicar toda a cena.

**Correção exata proposta.** Substituir os blocos H 4267–4284 e A 8224–8241, mantendo a representação booleana de 32 bits. Fazer todas as coletivas fora de condição dependente de lane.

```hlsl
// H
uint refV = WaveReadLaneFirst(_17485);
uint refC = WaveReadLaneFirst(_17483);
uint _17513 = WaveActiveAllTrue((_17485 == refV) && (_17487 == refV)) ? 0xffffffffu : 0u;
uint _17539 = WaveActiveAllTrue((_17483 == refC) && (_17480 == refC)) ? 0xffffffffu : 0u;

// A, em seu próprio arquivo
uint refV = WaveReadLaneFirst(_33228);
uint refC = WaveReadLaneFirst(_33231);
uint _33258 = WaveActiveAllTrue((_33228 == refV) && (_33229 == refV)) ? 0xffffffffu : 0u;
uint _33284 = WaveActiveAllTrue((_33231 == refC) && (_33227 == refC)) ? 0xffffffffu : 0u;
```

Agora o `&&` contém apenas comparações locais. Toda lane ativa chega a cada redução. Testar também a classe variando isoladamente. Se V for zero, o próprio limiar estrito ainda pode deliberadamente rejeitar o bloco. O teste da classe deve inspecionar o predicado, ou usar visibilidade com V positiva menor que o limiar configurado.

## 2. Quarter e Eighth, redução de estatísticas

### Endereços e fases

Q 54 e E 54 declaram 640 uint em memória de grupo. Para t = índice do tile, as quatro células são distintas entre tiles. A colisão ocorre entre lanes **do mesmo tile** e na reutilização das duas últimas células.

| Produtor | Soma de quadrados | Soma | Mínimo v, depois classe | Máximo v, depois classe |
|---|---|---|---|---|
| Q 5566–5588, 5591, 5601 | 512+t | 514+t | 516+t | 518+t |
| E 7088, 7101–7118, 7121, 7131 | 512+t | 516+t | 520+t | 524+t |

Em Q, por exemplo, `_19211 = (2064 + 4t + 8) >> 2 = 518+t = _19222`. O endereço de Max está correto. E usa `_22266 = _22277 = 524+t`. Não existe sobreposição acidental entre dois índices de tile válidos.

| Fase | Q fonte | D-Q instalado | E fonte | D-E instalado |
|---|---|---|---|---|
| Quatro stores comuns por lane | 5582–5588 | 9750–9759 | 7112–7118 | 12836–12844 |
| `atomicrmw umin/umax` de visibilidade | 5590–5593 | 9762, 9765 | 7120–7123 | 12847, 12850 |
| Dois loads comuns | 5594–5595 | 9766–9767 | 7124–7125 | 12851–12852 |
| Reset imediato dos extremos | 5596–5597 | 9768–9769 | 7126–7127 | 12853–12854 |
| `atomicrmw add/add/umin/umax` para momentos e classes | 5599–5605 | 9773, 9777, 9780, 9783 | 7129–7135 | 12858, 12862, 12865, 12868 |
| Loads comuns finais | 5606–5608, 5613 | 9784–9786, 9790 | 7136–7138, 7143 | 12869–12871, 12875 |
| Mínimo e voto de wave posteriores | 5614–5616 | 9807–9809 | 7144–7146 | 12892–12894 |
| Cálculo do limiar e comparação | 5630–5642, 5661 | 9884, 9900–9901, 9925–9927 | 7162–7174, 7194 | 12982, 12997–12998, 13023–13025 |

Os dois módulos têm **zero** chamadas `dx.op.barrier`. D-Q 9762–9769 exemplifica o que ficou em `addrspace(3)`, abreviado só nos metadados.

```llvm
%8568 = atomicrmw umin i32 addrspace(3)* %8559, i32 %8567 seq_cst
%8571 = atomicrmw umax i32 addrspace(3)* %8561, i32 %8570 seq_cst
%8572 = load i32, i32 addrspace(3)* %8559, align 4
%8573 = load i32, i32 addrspace(3)* %8561, align 4
store i32 -1, i32 addrspace(3)* %8559, align 4
store i32 0, i32 addrspace(3)* %8561, align 4
```

Os loads `%11371/%11372` de E usam `%11359/%11361`, imediatamente sobrescritos. `seq_cst` se aplica às atômicas, sem reunir as lanes em uma fase concluída. A [documentação de InterlockedMin](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/interlockedmin) explicita a ausência de barreira implícita. O [guia da NVIDIA sobre Independent Thread Scheduling](https://docs.nvidia.com/cuda/archive/11.0_GA/pdf/CUDA_C_Programming_Guide.pdf#page=131) descreve a execução potencialmente divergente dentro de um warp desde Volta. O contrato HLSL é o que vale aqui. Wave32 e grupo de 32 não garantem a ordem da memória exigida por este algoritmo em Blackwell.

**Execução ilustrativa.** Só uma lane não líder tem quatro valores 1 em Q, as demais têm zeros, todas de classe 0. Se a contribuição dessa lane é apagada pela inicialização atrasada de outras, o líder pode obter extremos 0/0 e somas zero. Mesmo sem perder somas, ler extremos cedo ou depois de misturar classes pode produzir falsa uniformidade. O V correto seria (4/64)(60/64) = 0,05859375. O líder nesse exemplo escreve constante 0. O inverso, ler `0xffffffff/0`, também pode abrir alocações espúrias. São ilustrações do erro de sincronização, sem previsão da ordem realmente escolhida pelo driver. Nem DXIL nem ITS provam que a corrida se manifestou em um dado quadro.

### Correção proposta sem LDS

Q tem máscaras de tile `0x00ff00ff` e `0xff00ff00`. O bit 3 da lane identifica o tile. Em E os bits 3 e 4 identificam o tile, com máscaras `0x000000ff << (8*t)`. Aplicar XOR em bits livres produz uma árvore de redução que nunca troca dados entre tiles. **Usar XOR 16 em Q, nunca XOR 8.** Esta implementação substitui Q 5581–5608 e a leitura 5613, E 7111–7138 e a leitura 7143. Remover declarações e índices LDS que ficarem obsoletos.

```hlsl
// Adicionar ao include. Chamar no fluxo convergente das 32 lanes.
void tile_step(inout uint4 ranges, inout uint2 sums, uint delta)
{
    uint peer = WaveGetLaneIndex() ^ delta;
    uint4 b = WaveReadLaneAt(ranges, peer);
    uint2 m = WaveReadLaneAt(sums, peer);
    ranges = uint4(min(ranges.x,b.x), max(ranges.y,b.y),
                   min(ranges.z,b.z), max(ranges.w,b.w));
    sums += m;
}

// Q, no escopo da redução
uint4 r = uint4(min(_19178,_19167), max(_19182,_19167),
                min(_19203,_19164), max(_19207,_19164));
uint2 m = uint2(uint(_19188),uint(_19195));
tile_step(r,m,1u);
tile_step(r,m,2u);
tile_step(r,m,4u);
tile_step(r,m,16u);
uint _19228=r.x, _19229=r.y, _19242=r.z, _19243=r.w;
uint _19240=m.x;
float _19265=float(m.y);

// E, em arquivo separado
uint4 r = uint4(min(_22221,_22187), max(_22229,_22187),
                min(_22256,_22179), max(_22245,_22179));
uint2 m = uint2(uint(_22247),uint(_22258));
tile_step(r,m,1u);
tile_step(r,m,2u);
tile_step(r,m,4u);
uint _22285=r.x, _22286=r.y, _22297=r.z, _22298=r.w;
uint _22295=m.x;
float _22320=float(m.y);
```

Respeitar os nomes já usados nos escopos e preservar os testes de zero originais se necessário. A transformação supõe valores finitos na faixa contratada e todas as lanes ativas. [WaveReadLaneAt](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/wavereadlaneat) requer fonte ativa. Verifiquei o `case 1: return` em H 3352, Q 3881, E 4177 e F 3434. D-H 5600/5608, D-Q 5704/5722, D-E 5691/5715 e D-F 5598/5606 têm `phi` com **apenas −1 e 0** alimentando o switch. O caso 1 é inalcançável nesses binários. O guard externo é uniforme por CBV. Se uma versão futura introduzir saídas por lane, manter os participantes com contribuições neutras até a redução e bloquear publicação parcial. Uma implementação LDS alternativa teria seis células distintas por tile, inicialização por um líder, [barreira convergente](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/groupmemorybarrierwithgroupsync), seis atômicas e nova barreira antes dos loads. Reutilizar os mesmos extremos exigiria ainda separar leitura, reset e fase seguinte.

### Mistura entre tiles e flags

* Q 5614–5616 e E 7144–7146 calculam a menor razão de distância e o OR de variação sobre a wave inteira. Q 5617–5625 e E 7147–7155 convertem a razão em parâmetro 0–64, com piso condicional 6 ou 12 antes da divisão pela menor classe limitada inferiormente a 1. Um tile de razão 2 pode reduzir o parâmetro de outro com razão 20. O voto Q `_19278` e E `_22333` entra na preparação e emissão do registro de filtro, Q 5647–5659, 5713–5718 e E 7180–7192, 7246–7251. **Nenhum dos dois é a condição primária de alocação.** Com estatísticas válidas, todo tile com variação de visibilidade já vota sim por si mesmo. O OR global não apaga seu voto.
* Existe outra mistura, anterior à reconstrução. Q 4011–4029, 4054 e E 4320–4341, 4374 reduzem um predicado por wave, selecionam o bit 1 e controlam o caminho com histórico. Uma lane de outro tile pode mudar o ramo. Os tiles compartilham luz e registro de entrada. A granularidade da wave pode ser deliberada na tradução da console. Para um experimento isolado, substituir o voto inicial por `(ballot.x & tileMask) != 0u`, o final por `!sameV` já reduzido e calcular o mínimo de distância com os mesmos peers da árvore. Validar separadamente do conserto da corrida.
* H 104–109, 3454–3457, 4431, Q 114–121, 4026–4028, 5750, E 110–113, 4336–4340, 7283 e A 161–167, 4279–4283, 8401 leem, zeram, escrevem e releem o mesmo texel de flags em várias lanes. Não existe barreira UAV nesses DXIL. Os stores de zero persistem em D-H 297, D-Q 310, D-E 276 e D-A 296. Q/E ainda leem o estado inicial individualmente. H 4303, Q 5625, E 7155 e A 8262 também gravam o mesmo parâmetro por todas as lanes do tile. Com valores discordantes, o último escritor não é um critério de seleção válido.
* **Correção.** Ler flags antigas uma vez por líder e distribuir pelo mesmo mapeamento de `WaveReadLaneAt` usado para publicar a entrada. Eliminar limpezas e RMW intermediários. Manter em registrador `(old & 16u) | (vote ? 2u : 0u)`, acrescentar `1u` apenas se emitiu o registro, escrever flags e raio uma vez pelo líder mesmo no fallback. Preservar qualquer saída especial que necessite limpeza. F 3975–3979, 4079, 4092 já concentra a publicação. Em F 110–114 todas as lanes ainda zeram `_79[1154]` antes de uma barreira. Para remover a escrita coincidente, adicionar `SV_GroupIndex` à entrada F 42–45 e propagá-lo em F 4129–4132. Usar um único `SV_GroupIndex == 0` para zerar e manter a barreira fora do if. A barreira existente já separa o zero do contador atômico. Não há evidência de perda de metades em F por esse zero.

## 3. Resolução de raios, reconstrução e cobertura

I 1–5, 64–71, 641–653, 695–700 distinguem a estrutura fixa de uma entrada no heap. Os dois pontos de chamada por traçado são alternativas mutuamente exclusivas. Uma lane pode pular o traçado, por exemplo se a estrutura for inválida ou o intervalo for vazio. `q.Proceed()` percorre candidatos do mesmo raio. O número de chamadas é limite superior, não medição de raios por quadro.

| Passagem | Tiles/grupo e lanes/tile | Consultas máximas por lane e por tile | Sites de traçado HLSL e DXIL | Saída individual por atlas |
|---|---|---|---|---|
| H | 1 × 32 | 1 e 32 | 2471/2903, D-H 2824/4231 | 2×1, duas escritas |
| Q | 2 × 16 | 1 e 16 | 2531/3192, D-Q 2896/4326 | 2×2, quatro escritas |
| E | 4 × 8 | 1 e 8 | 2632/3388, D-E 2901/4311 | 4×2, oito escritas |
| A | 1 × 32 | até 2 e 64 | 2712/3377 e 6890/7037, D-A 2929/4347 e 9863/10753 | 2×1, duas escritas |
| F | 1 × 64 | 1 e 64 | 2551/2984, D-F 2822/4229 | 1×1, uma escrita |

A 4172, 4220–4225, 4250, 4267–4268, 4281–4303 permite saltar o segundo traçado. Para entrar no ramo candidato é necessário `!_17492 && !_17569 && _17688 && (_377 || _17624)`. Há mais testes até as chamadas. Q 4030–4054, 4301–4345, 5554–5564 e E 4342–4374, 7061–7078 mostram a reconstrução de vários valores com trocas em grupos de quatro lanes, ou uso de histórico. Um raio pode contribuir para vários pixels. Cada pixel tem seus próprios operandos de saída, sem garantia de que os valores serão diferentes.

**Prova dos índices.** Enumerei as lanes em memória usando as tabelas literais das linhas Q/E 33. Comparei as listas de pares ordenadas com o produto cartesiano {0,…,7}², incluindo multiplicidade. Passaram todos os tiles lógicos dos cinco produtores, por atlas, para o ramo válido e com todas as lanes presentes.

* H 68–86, 107–112 e A 102–126, 163–170 usam x = lane mod 4 e y = lane div 4. Coluna inicial `2*(2*(y&1)+(x&1))`, linha `(y&6)|((x>>1)&1)`. O segundo store adiciona um à coluna par. O escritor do tile é a lane 0.
* Q/E 72–100 usam x = lane mod 8, y = lane div 8. Seja `c = 4*(y&1) + (x&1) + ((x>>1)&2)`, `r=(x>>1)&1`. Em Q, t = y&1 e j = (c&3) + 4*((y&2)|r). Q 118, 125–133 e a LUT dão origem `(2*(j%4),2*(j/4))` com divisão inteira. Somar (0,0), (1,0), (0,1), (1,1). Lanes de t=0 são 0–7 e 16–23, t=1 usa 8–15 e 24–31. Líderes j=0 em 0 e 8. Os pares visibilidade/classe são `19166/19165`, `19172/19170`, `19171/19173`, `19167/19164` na ordem dos stores.
* E 95–109, 120–133 dão t=y e j=(c&3)+4r. Origem `(4*(j%2),2*(j/2))`. Líderes 0, 8, 16, 24. E 7301–7319, 7338–7344, 7367–7373, 7395–7401, 7423–7439 desenrola quatro colunas por iteração, com `_22656` igual a 0 e 4. A linha relativa é `_22656 >> 2`. Ordem de visibilidades `22183,22185,22181,22180,22193,22196,22189,22187` e classes `22182,22184,22190,22191,22192,22194,22195,22179`. A repetição do primeiro valor em um braço de `_22678` não afeta índice 1, que passa por `_22791`.
* F 110–133 reserva bases 0 e 32 por operação atômica na primeira lane de cada wave e difunde o retorno da lane 0. Cada wave tem 32 posições distintas. Com índice lógico base+lane, usar a mesma fórmula de c e r para x e y em 0–7, produzindo `(c,(y&6)|r)`. F 74–91, 3952–3964 combina os dois conjuntos de estatísticas por memória compartilhada. F 4093–4106 publica a entrada entre waves com barreira. D-F tem barreiras em 98, 1716, 5674, 5837, 7043, 7488 e 7490. Não substituí essa comunicação por uma leitura de wave.

## 4. Quando o tile vira constante

Para os cinco produtores, em aritmética finita, seja U a uniformidade dos bytes de visibilidade, K a das classes, T o limiar float lido no elemento lógico 3 do descritor de controle. A intenção dos desvios equivale a

```text
V = soma(v²)/64 − (soma(v)/64)²
pede = !(U && K) && (V > (K ? T : 0))
aloca = pede && slot < capacidade
entradaV = aloca ? 256 + slot : byteV_do_primeiro_pixel_do_líder
entradaK = aloca ? 256 + slot : classe_do_primeiro_pixel_do_líder
escreveAtlas = entradaV > 255 && (entradaV − 256) < capacidade
```

F testa a rejeição com `<=` em 4011. Não inferir equivalência para NaN. Em H/A as variáveis U e K calculadas podem divergir da intenção pela falha da seção 1. Em Q/E os loads podem divergir pela seção 2. A constante de fallback **é a amostra do líder**, inclusive quando falha a reserva ou o limiar. Não há média dos 64 como fallback. Uma coleção de amostras intermediárias assim selecionadas produz cinzas uniformes independentes por tile.

| Ref. | Redução, limiar, decisão | Reserva e limite | Publicação da tabela e obtenção da entrada | Guarda e pares de stores nos dois atlas |
|---|---|---|---|---|
| H | 4285–4295, 4305–4316, 4340–4347 | 4370–4379, `_826` de 482–483 | 4438–4446, `_17861` ou fallback `_17485/_17483` | 4453–4455, 4467–4471, 4489–4493 |
| Q | 5566–5616, 5627–5642, 5661–5666 | 5670–5704, `_984` de 569–570 | 5757–5767, `_19544`, `_19166/_19165` | 5772–5776, 5788–5792, 5810–5814, 5832–5836, 5854–5858 |
| E | 7080–7146, 7159–7174, 7194–7199 | 7203–7236, `_22391` de 7156–7157 | 7290–7300, `_22614`, `_22183/_22182` | 7312–7326, 7338–7342, 7367–7371, 7395–7399, 7423–7427 em duas linhas |
| A | 8242–8254, 8264–8279, 8299–8306 | 8330–8339, `_963` de 560 | 8408–8416, `_33649`, `_33228/_33231` | 8423–8425, 8439–8443, 8463–8467 |
| F | 3958–3967, 3975–3992, 4011–4018 | 4035–4050, `_823` de 525–526 | 4089–4105, `_15146`, `_14790/_14767` | 4105–4107, 4118–4122 |

H/A/F usam 0,015625 = 1/64. Q e E acumulam por lane soma e soma de quadrados escaladas por 8388608 = 2²³, convertidas a uint. Multiplicam por 1,86264514923095703125×10⁻⁹ = 2⁻²⁹, ou seja, 2²³/2²⁹ = 1/64. Para v em [0,1], o acumulador máximo é 64×2²³ = 536870912, abaixo de 2³². O erro apenas da truncagem para inteiro por momento normalizado é menor que 16/2²⁹ em Q e 8/2²⁹ em E. Há também arredondamento de float. **Dividir por 16 ou 8 seria incorreto.** Um T ≥ 0,25 pode rejeitar todos os tiles com K verdadeiro dentro do modelo ideal. T=0,02 já rejeita 1 pixel binário discordante em 64 se K for verdadeiro. Para K falso e V=0 a comparação estrita também descarta a diferença de classes. Não há valor de T medido para a cena. Não recomendo zerar T no produto nem eliminar o limite de capacidade.

A tabela 1 dos produtores usa deslocamentos em bytes de descritor, cada entrada ocupando 32 bytes no lado do título. A lista host usa um dword por entrada. `+384` (0x180) é controle, `+480` (0x1e0) o identificador de 9 bits ligado ao registro da luz, `+512` (0x200) o parâmetro do filtro, `+544` (0x220) entradaK, `+576/+608` (0x240/0x260) os dois destinos de bytes, `+640` (0x280) entradaV e `+672` (0x2a0) flags. Os dois registros de trabalho `+416/+448` trocam de função conforme o produtor. H 80/4425 e E 85/7277 consomem +448 e emitem em +416. Q 84/5744, A 116/8391 e F 128/4074 fazem o inverso. Não trocar offsets globalmente.

A constante de tabela 0 em +5696, linha 5, contém N = número de blocos por linha em x e capacidade em y (+80/+84). O bit baixo em +136 seleciona a largura. H 76–78, Q/E 79–82, A 112–114 e F 121–125 só executam o corpo com bit 0 limpo. Assim `4 + (4 & ~(flag << 2))` vale 8 nesses stores. Para N válido, as sequências de recíproco inteiro e até duas correções implementam quociente e resto, com alvo `(8*(slot%N)+x,8*(slot/N)+y)`. A entrada modular `4294967040u + entrada` é `entrada - 256` em uint32. A negação dupla H 4454–4455 permite o store para `entrada=256, capacidade>0`. Q D-Q 10169–10184, 10222–10244 preserva a seleção, bitcast, store, ballot, leitura e comparações unsigned. Em E a leitura está em D-E 13337. I 29–39 usa a lane líder se ativa, senão devolve zero. O líder que escreve a tabela coincide com o lido nos quatro casos. O acesso ao atlas parte desse registrador ou de LDS em F, sem reler a UAV recém-escrita. Uma view de tabela incorreta poderia portanto esconder do consumidor um bloco que o produtor gravou corretamente.

Os ballots de reserva em Q 5670–5698 e E 7203–7231 têm finalidade diferente do voto de variação. Apenas os líderes elegíveis participam. Um `InterlockedAdd(popcount(mask))` reserva a faixa e cada escritor soma o número de bits anteriores. Por exemplo, máscara 0x101 em Q produz slots base e base+1. Se só a lane 8 participa, o primeiro bit é 8 e o prefixo é zero. A reserva acontece antes do teste de limite e o contador pode ultrapassá-lo. Uma fila saturada gera constantes legítimas mesmo em tiles muito variados. Os argumentos do filtro aparecem depois da reserva, condicionados também pelo bit 4 anterior e pelo bit 21 da luz. H 4394–4399, Q 5713–5718, E 7246–7251, A 8357–8362 e F 4054–4056. Ausência de registro de filtro não impede a escrita inicial nos dois atlas.

## 5. Auditoria do byte, histórico e filtros

O produtor arredonda primeiro a visibilidade para byte q e usa `v=q/255` nos stores finais. Nos filtros a entrada pode ser o resultado contínuo da filtragem. Para operandos válidos, o codec encontrado é

```text
s = floor(63*sqrt(v) + 0.5)
p = (s << 2) | min(classe_arredondada,3)
v_lido = ((p >> 2)/63)²
classe_lida = p & 3
```

A máscara extra `& 255` depois do shift é inócua para bytes. Todos os pontos abaixo têm separação por 2 bits, divisão por 63, quadrado e classe baixa. Os índices de leitura indicam a linha do shift. A carga e a extração de classe estão adjacentes. Verifiquei os pares com o mesmo operando. Em particular as 17 leituras dos produtores vêm da reconstrução com histórico. Os 18 outros casos são centros e taps dos dois filtros.

| Ref. | Decodificação | Empacotamento |
|---|---|---|
| H | 3796, 4083 | 4469, 4491 |
| Q | 4505, 4813, 5096, 5378 | 5790, 5812, 5834, 5856 |
| E | 4896, 5182, 5465, 5750, 6034, 6314, 6596, 6884 | 7324, 7369, 7397, 7425, duas iterações |
| A | 7687, 8011 | 8441, 8465 |
| F | 3775 | 4120 |
| B | 211, 525, 656, 782, 908, 1035, 1163, 1287, 1408 | 413, 1558 |
| C | 214, 529, 660, 786, 912, 1038, 1166, 1290, 1412 | 418, 1562 |

Testei a identidade matemática de reempacotar os 256 bytes após decodificação. Todos retornaram ao byte inicial. Para v=0 e classe 3 sai 3, antes seria 192. Para v=1 saem 252–255. Os comentários históricos B 11–13 e C 12–14 descrevem a ordem antiga da console, substituída explicitamente em B 97–101 e C 99–103. As instruções executáveis já usam a nova. O [código de tradução por hash](../../src/crates/larp-shader/src/emit/by_hash/code.rs#L1607) 1607–1636, 1662 em diante cobre ainda dois outros escritores fora dos sete.

**Discrepância residual de interpretação.** Esse comentário documenta um consumidor de iluminação que lê `p/255`, em alguns modos dois nibbles. No modo de byte, `|p/255 − s/63| ≤ 3/255`. A estimativa “3/255 de sqrt(v)” da linha 1614 não inclui o arredondamento de s. O limite em relação a `sqrt(v)` é `3/255 + 0,5/63`. Enumerei q=0…255 e classes 0…3 e obtive máximo 0,0193243151 para q=243 e classe 0. Mais importante, uma constante q=64 dá 64/255 ≈ 0,251, enquanto o atlas dá 128–131 sobre 255 ≈ 0,502–0,514 se o consumidor ler em domínio linear sem compensação. O filtro interno decodifica 32²/63² ≈ 0,258. **Há uma diferença potencial entre um tile constante e um com atlas mesmo para o mesmo q.** Verificar a permutação de iluminação real e o domínio esperado antes de corrigir. Se espera v linear, transformar somente o ramo que lê atlas em `square(float(p>>2)/63)` e preservar o caminho das constantes, dos sentinelas e de dois nibbles. Se espera raiz, compatibilizar o consumidor das constantes nesse ponto. Não voltar ao layout antigo. Essa diferença pode acentuar bordas e não demonstra sozinha a ausência de detalhe.

### Endereçamento e casos de borda

* Na reconstrução Q 4429–4455, 4467–4479, 4491–4517, a entrada anterior vem de +320, classe constante de +352 e byte anterior de +224. A coordenada inclui transformação de histórico. Os 17 acessos usam a forma `largura*resto + (7 & xLocal), 8*quociente + yLocal`. O destino atual pertence a outras entradas. É indevido inferir alias entre temporal e atual apenas pela fórmula. As dimensões reais e os valores reprojetados exigem captura.
* B 129–146, 168–224 cobre 8×8, um registro de 12 bytes por grupo. C 131–159, 171–225 cobre dois registros `2*g + (x>>2)`, cada um com 4 colunas e 8 linhas, pixel de tela relativo `2*(x&3)`. No centro de C o OR com `(x&3)` equivale à soma porque as bases são múltiplas de 4. Os stores rápidos e finais de B 413–425, 1558–1562 e C 415–430, 1562–1566 são exclusivos. Os dumps têm só dois sites por filtro, D-B 975/4650 e D-C 979/4651. Há uma barreira antes dos oito acessos à memória de grupo, B 1477–1478 e C 1481–1482, D-B 4487 e D-C 4488.
* Os slots dos **filtros** são outra tabela. +192 é a célula principal, +32 a classe constante, +128 o atlas lido, +160 o parâmetro, +256 registros e +288 o atlas escrito. B 172–194, 219–224 e C 175–197, 222–235 também podem substituir o valor central por +96 com classe de +224 quando o valor alternativo é menor que 256 e o bit 2 de +64 está ativo. O bit 2 aqui não pode ser identificado com o bit 1 dos produtores sem o mapa real dos recursos. B 254, 374–390 e C 256, 376–393 selecionam store rápido se o parâmetro inteiro é zero. Isso ainda empacota o pixel. Um raio zero por si só não força constante.
* **Pré-condição dos registros.** O centro calculado para escrita usa `c-256` mesmo se c for constante ou inválido. B 179–192, 202–210, 417–423 e C 184–195, 205–213, 421–427 não têm verificação independente do slot de saída. O desenho depende de receber apenas registros alocados e válidos. Os cinco emissores inspecionados fazem a checagem antes de enfileirar. Se a fila tiver lixo, contador errado ou segundo registro ausente em C, verificar limite e sentinela explicitamente. Para endurecer, condicionar os dois stores a `c>=256 && c!=0xffffffff && c-256<cap && N!=0` com capacidade validada e proteger o acesso ao segundo registro. Manter todas as threads na barreira.
* **Ponto concreto de C para investigar separadamente.** O registro é escolhido em x=0–3 ou 4–7, mas os vizinhos de `xch` são limitados em 0–7. C 419, 423–424, 1466–1493 e seguintes permitem, com classe 0 e parâmetro >10, que a coluna 3 do registro 0 leia a 5 do registro 1. Também C 467–480, 493–497, 527 usa módulo 8 no tap. Com largura física 4, coluna local 3 e deslocamento +1, a coluna calculada 4 pode cair no bloco físico seguinte sem atualizar a célula. A aritmética é demonstrável. C 33–53 descreve explicitamente o comportamento de leitura da console. O pareamento intencional ou a ocorrência desse modo na cena não está provado. Se os registros forem independentes e a largura for 4, limitar os vizinhos de troca a `base=(x&4)`, `base+clamp(int(x&3)+dx,0,3)` e normalizar taps com divisão euclidiana pela largura física, convertendo primeiro o deslocamento para unidades do atlas. Não aplicar às cegas. Os cinco produtores desta análise só gravam no ramo de largura 8. Também não se deve aplicar C como se fossem duas saídas 8×8 completas.
* Em B 1441–1450, 1462–1478, 1558 e C 1445–1454, 1466–1482, 1562 existe soma dos vizinhos na rota especial. O empacotamento não satura explicitamente v a 1. Se a soma sair de [0,1], s pode ultrapassar 63. Por exemplo, v=4 dá 126. Medir o intervalo antes do pack. Se o contrato for visibilidade limitada, aplicar `saturate(v)` antes da raiz. Não há prova de ocorrência desse valor na partida.

## 6. Tipos HLSL, DXIL e views efetivas

I 72–79 declara `Texture2D<float4>`, `RWTexture2D<float>`, `RWTexture2D<float4>`, buffers raw e `RWBuffer<float>`. A 68–75 declara os próprios handles, inclusive `RWBuffer<float4>`. B 109–112 e C 111–114 usam texturas float4. As leituras de inteiros usam `asuint(.x)` e as escritas de palavras usam `asfloat(word)` com replicação. [asfloat](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/asfloat) reinterpreta bits. Não normaliza nem converte numericamente um inteiro.

D-Q 10169–10184 escolhe `slot+256` ou `%8530`, faz `%8889 = bitcast i32 %8888 to float`, anota `RWTexture2D<4xF32>` e chama `textureStore.f32`. D-Q 10313–10322 empacota com OR, faz `%9020 = bitcast i32 %9019 to float` e grava a mesma palavra em quatro componentes, máscara 15. A segunda cópia está em 10330. Também há `textureStore.f32` em D-H 8451/8465 e 8589/8597, D-E 13283/13297 e 13434/13442, D-A 15146/15160 e 15286/15294, D-F 7457/7471 e 7579/7591, além dos quatro stores dos filtros. Nenhuma dessas instruções contém uma divisão automática por 255 ou conversão numérica de tile_entry para float. O tipo anotado do handle não revela o DXGI_FORMAT do descritor.

### Caminho host

Em [descriptor/host.rs](../../src/crates/larp-gpu/src/descriptor/host.rs) 3084–3104, srv_desc e uav_desc reconstroem a descrição usando a palavra de formato. [resource.rs](../../src/crates/larp-gpu/src/resource.rs#L257) 257–264 remapeia apenas 118, 119 e 120 nesse passo. Para `View::Unordered`, host.rs 4549–4612 resolve recurso ou buffer, escolhe twin quando cabível, passa por `fits`, valida subrecursos e chama `CreateUnorderedAccessView` 4603–4608. A SRV segue 4490–4540. `fits` 4203–4263 verifica flags/família, lineariza sRGB em UAV e pode impor o formato do recurso tipado em 4253–4261. Com recurso typeless pode manter uma view específica. Logo é preciso capturar o formato **depois** de `fits` ou o formato efetivo padrão se desc for nula. A criação da view não é dirigida pelo nome do shader ou por `asfloat`.

O formato da UAV determina a conversão tipada, conforme a [especificação funcional, seção 22.4.9](https://microsoft.github.io/DirectX-Specs/d3d/archive/D3D11_3_FunctionalSpec.htm#inst_store_uav_typed). Os fontes e o log de substituição consultados não fixam as views encontradas no frame. Não há base para afirmar que uma UAV UINT foi automaticamente zerada pela NVIDIA. Também não se deve depender de uma declaração float para um contrato de inteiros. [lower.rs 16831–16842](../../src/crates/larp-shader/src/emit/lower.rs#L16831) documenta o risco em Vulkan/vkd3d e usa i32 para certos loads traduzidos. Essa heurística não reescreve os DXIL HLSL pré-compilados aqui inspecionados.

| View real a confirmar | Consequência e ajuste exato |
|---|---|
| R32_UINT ou R16_UINT em tabela | Usar `RWTexture2D<uint>` e `Texture2D<uint>` para os acessos inteiros confirmados. Gravar e ler a palavra diretamente. R16 comporta slots 0…65279 se 65535 for válido, ou 0…65278 se 65535 for reservado. Confirmar convenção da sentinela. R16_UINT lido sem extensão de sinal não devolve 0xffffffff para 0xffff. |
| R8_UINT ou R8_UNORM em tabela de slots | Não comporta 256 + slot. Nenhuma troca isolada de cast resolve. Usar view/recurso de largura adequada em produtores e consumidores ou localizar binding incorreto. |
| R8_UINT em atlas | `RWTexture2D<uint>[xy] = p` e `Texture2D<uint>.Load(int3(xy,0))` em handles específicos. Preservar exatamente o byte e o codec. |
| R8_UNORM em atlas | Gravar numericamente `float(p)/255.0f` e ler `uint(round(saturate(f)*255.0f))`. Para p=255, `asfloat(255u)` é aproximadamente 3,57×10⁻⁴³ e quantiza a zero em uma conversão UNORM normal. `asuint(1.0f)` é 0x3f800000, não 255. Se a view for realmente UNORM esse caminho está errado. |
| R32_FLOAT usado como transporte de bits | Verificar round trip sem aritmética, inclusive subnormais e sentinelas. Não converter todos os helpers para uint, pois também atendem profundidade, histórico e outras leituras float. |

### O descritor +384 merece prioridade

H 4316/4370, Q 5637/5689, E 7169/7222, A 8275/8330 e F 3987/4035 leem T via buffer tipado em índice 3 e usam no mesmo slot um `RWByteAddressBuffer` para a reserva. D-H 8148–8149, D-Q 9900–9901, D-E 12997–12998, D-A 14842–14843 e D-F 7169–7170 confirmam `bufferLoad.f32(...,3,...)`. D-Q 9973–9980 confirma `RWByteAddressBuffer` e `atomicBinOp` com deslocamento. A 8275 ainda declara vetor de quatro floats e lê .x. Um único descritor não pode ser simultaneamente uma view raw e uma view tipada nativa. A inconsistência está no código. O resultado efetivo depende da view e do driver.

I 57–63 documenta deslocamentos de 0,4,8,12 bytes. host.rs 4002–4105 realinha janelas raw e guarda shift. host.rs 4403–4429 permite forçar uma view de buffer raw e [draw.rs 8666–8682](../../src/crates/larp-gpu/src/draw.rs#L8666) prevê recriação para certos acessos promovidos. Isto não comprova a promoção de +384 nesta execução. Se o slot for raw e o campo for o quarto dword, o endereço é `base+shift+12`, enquanto o índice 3 escalar sem shift corresponderia a `base+12` numa interpretação linear de 4 bytes. Com shift 4/8/12 isso desloca a leitura para os dwords lógicos 2/1/0. Com shift zero ainda existe incompatibilidade de anotação. A consequência pode ser T diferente, sem direção garantida. Um T alto só interfere em K verdadeiro.

**Correção a validar.** Vincular +384 como raw em todos os usos desses produtores, validar a estrutura do controle e substituir a leitura por `uint thresholdBits = heap_uav_raw(slot).Load<uint>(shifted(slot,12u))`. Manter a reinterpretação final via `asfloat(thresholdBits)`. Em A, usar `heap_RWByteAddressBuffer` e o mesmo deslocamento de I 63. Se a view de título tiver que permanecer tipada, criar um alias raw separado e atualizar a lista usada pelo replacement. Não fazer a troca isolada sem garantir qual view o host fornece.

## 7. Como fechar a causa na mesma cena

1. **Regressões offline após eventual patch.** Alimentar H/A com os 64 padrões de um pixel discordante, com o inverso e com pares trocados, depois classe variável e visibilidade quase uniforme. Com T=0 e vaga, todos os casos binários mistos devem pedir atlas. Em Q/E testar um único tile misto por vez, os outros constantes opostos, especialmente lanes 16–23 de Q. Em F testar uma metade clara e a outra escura. Confirmar V=0,25 no último. Verificar no DXIL a ausência de salto por lane antes do voto de uniformidade e a remoção das atômicas de LDS da redução Q/E.
2. **Primeira captura discriminante.** Em uma célula da borda, registrar hash/dispatch, coordenada, 64 bytes antes de reduzir, U/K observados e recalculados, soma, soma dos quadrados dos valores individuais, V, T bruto/float, shift de +384, N, capacidade, contador anterior, slot, entradaV/K, flags, parâmetro e motivo da recusa. Capturar os recursos, subrecursos, formatos finais e índices de heap +384…+672 e dos SRV/UAV do filtro. Ler a tabela após o pass e ambos os blocos antes/depois do filtro. Conferir a leitura da iluminação. Usar dados GPU existentes ou uma futura build instrumentada sem depender de observação por log de criação de PSO.
3. **Interpretação.** Se U/K observado divergir do recálculo, identificar H/A por padrão de pares ou Q/E por redução. Se os 64 valores já vierem iguais, ir à entrada do traçado e à escolha de reconstrução/histórico. Se V reprovar, distinguir T válido de endereço errado. Se a reserva exceder capacidade, medir ocupação e quais passes consumiram as vagas. Se entrada em registrador ≥256 reaparecer ≤255 na tabela, verificar binding e formato primeiro. Se entrada e bloco pré-filtro tiverem detalhe, seguir os dois atlas até a iluminação. Se apenas o pós-filtro perder detalhe, verificar registros, flags e seleção de B/C.
4. **Experimentos isolados.** Primeiro corrigir o voto de H/A e a redução de Q/E com comparações separadas, mantendo política, filtros e limite. Depois concentrar flags e raio por líder. Em teste diagnóstico separado, para tiles com mínimo e máximo distintos, solicitar atlas independentemente de T, preservando o limite e contando rejeições. Nunca forçar entrada sem reserva ou ultrapassar capacidade. Comparar a mesma cena medium com as mesmas condições de câmera, luz e histórico. Low permanece controle visual.

**Entrega.** As correções acima são propostas de código ainda sem compilação ou teste em GPU. Nenhum shader foi modificado. O achado de maior força causal demonstrável offline é o curto-circuito H/A, porque produz uma constante errada com valores definidos sem depender de corrida, formato ou driver. O risco Q/E é concreto e independente. Saber qual deles atingiu a sombra do poste requer identificar a passagem e os dados daquela célula.
