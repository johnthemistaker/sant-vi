# Sant-VI | Candidata para validação real

**Entrega privada de 11/12/2026, sem promoção.** Branch local `sant/runtime` em `3ebf188afbcecbce7f0cce92e796d2a3874000ef`. A build incorpora o trabalho de PSOs e três mudanças independentes para descritores, posições auxiliares do ray tracing e uso dos heaps DEFAULT. A versão de uso e o Vereda permanecem como estavam. O empacotamento não inclui jogo, saves ou caches. Nenhum boot, preload ou aquecimento do título foi executado.

[Executável](C:/Sant-VI-dev/runtime-20261211/candidata/bin/vodka.exe) · [Manifesto privado e opções](C:/Sant-VI-dev/runtime-20261211/candidata/manifest.json) · [Auditoria](evidence/audit.json) · [Diff do runtime sobre PSOs](runtime.patch) · [Diff completo sobre a Vodka](sant-vi.patch) · [Fontes](src) · [Reprodução](reproduce.ps1)

SHA-256 da release `BCB9D90FD6D254D0CA1E802DF93D7E76CB5C63E5D76A43B6BD5114D98EEBAD5E`. Base Vodka 0.5.2 `9ce1d887eb00ee79cb7f100540f69634b7e74a04`. A etapa [PSOs](../pso-20261211/FECHAMENTO.md) permanece em `8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57` com os próprios controles e compilação. O novo clone em S: tem target separado. Os ensaios usam executáveis de teste em C: e um dispositivo D3D12 independente na RTX 5060 Ti. Não houve chamada à rotina de inicialização do jogo.

## Conclusão

[M] O intervalo da preparação até a fence de uma lista sintética com tabelas, posições e leitura de volta passou de **5,167 para 0,573 ms**, com queda nos oito pares alternados. O maior efeito nesse ensaio veio das escritas de tabelas. O custo de GPU da parte de RT caiu e o contador local DXGI ficou 128 MiB abaixo do controle nessa carga. Em um teste de realocação com duas cópias grandes coexistindo, a queda foi 256 MiB. Os dois valores de memória pertencem a ensaios distintos e não se somam.

[H] Ainda estão em aberto os FPS base sustentados, o p95 e p99 de gameplay, a qualidade visual, a latência, o uso de memória no save e uma missão longa com XeSS-SR e XeSS-FG 2×. Não há estimativa confiável de FPS da candidata. Em particular, as tabelas reais incluem trabalho entre as reservas, várias threads que podem se sobrepor, reutilização de tabelas e custos que o teste não representa. A quantidade de geometrias que satisfaz os critérios de indexação em movimento continua desconhecida.

## Diagnóstico histórico e decisões

[M] No [log de confirmação da 0.5.2](C:/Sant-VI-dev/vodka-20261210/profunda-capturas/20261210-210158-447-migracao-vodka052-off-confirmacao/play.err:597), as cinco linhas de GPU 510, 528, 549, 570 e 597 dão 4,247 / 4,295 / 4,236 / 4,262 / 4,253 ms por quadro na zona de cópia de posições. É uma zona entre timestamps, sujeita a dependências e interferência da fila. A família de pixels `19acd330dacc8f32` aparece com 1,997 ms no último bloco. O perfil também tem 8.828 draws, 16.194 tabelas transitórias construídas, 99 persistentes, 120.012 entradas e 659 reconstruções sem alterar palavra no último bloco (linhas 596–601). A divisão antecipada de listas não separou nenhuma das 865 chamadas do resumo da linha 537. A linha 560 situa o pico local em 7.540 MiB para um orçamento de 7.021 MiB, com 250 MiB livres nos heaps de peças e 182 MiB livres no texheap. Folga interna não equivale a blocos inteiros liberáveis.

[M/I] Na janela de confirmação, 655 intervalos em 29,864 s davam 21,93 FPS. Descontar integralmente a interseção de 3,626 s das esperas de pipeline com pausas longas deixaria 24,96 FPS. Seriam necessários cerca de 6,72 ms adicionais por quadro médio desse recorte para chegar a 33,33 ms. A [análise de migração](../vodka-20261210/migracao-052/RELATORIO.md) mostra medianas de 8,8 ms de preparo, 31,95 ms gráficos e 8,84 ms de lacuna pré-envio. Não é válido somar as medianas nem subtrair os resultados sintéticos delas. O problema de Streamline com retorno 39 não diagnostica o XeSS-FG.

[R] O processo do título chega a [queue.rs](src/crates/larp-gpu/src/queue.rs:263), grava as tabelas de cada estágio em [draw.rs](src/crates/larp-gpu/src/draw.rs:5977), prepara e fecha listas e passa pela [submissão](src/crates/larp-gpu/src/host.rs:9899). As cópias do heap alimentado passam pela drenagem antes e depois da preparação, com publicação e espera da fence da fila de cópia. O contador de aproximadamente 700 cópias em 12–13 envios é por quadro no conjunto. A [implementação](src/crates/larp-gpu/src/heapfeed.rs:2944) divide os dois contadores pelos quadros. Multiplicá-los superestimaria a carga. Não portei o planner anterior de baixa incidência nem tentei mover waits ou antecipar sinais sem prova de independência. O histórico inclui uma remoção de dispositivo em outro porte de CPU. O caminho de maior frequência com contrato local era a escrita das tabelas em memória mapeada.

[R] A [investigação independente de memória](VRAM-investigacao.md) orientou o teste de fragmentação. Mantive o pool esparso de posições de 512 MiB virtuais, a política de mips, o pager, o limite de streaming e as escolhas de qualidade da base. Os 2.800 MiB são o argumento do perfil histórico da Vodka, que escala metas por categoria. O corte anterior do teto gerou recusas e churn. A retenção de chunks segue a aposentadoria por fila anterior. Nada foi migrado deliberadamente para memória compartilhada.

### Comparação das origens

[R] Consultei também as revisões públicas acessíveis na rodada e mantive os objetos Git em repositórios bare locais, sem executar material de terceiros. Todas declaram GPL-3.0-or-later. [SHAs consultados](evidence/upstreams.txt)

| Origem | Revisão conferida | O que orientou a decisão |
|---|---|---|
| [Vodka](https://github.com/skuza-oss/vodka/tree/8c65543e1b02bdb7c3c84e28a6f285f5685c7121) | `8c65543e`, 0.5.5 | O manifesto de aquecimento e as correções do tradutor têm efeitos próprios sobre compilação e cache. A cópia de posições continua em 36 bytes por triângulo, rt.rs linha 536. Mantive o controle da 0.5.2 e a seleção explícita por ambiente de XeSS. |
| [Clancy](https://github.com/ka1qux/clancy-larp/tree/2aa506608376654619949958b078ce25d08c8c35) | `2aa50660`, 1.7.6 | Tem uma classe CardTiles em heaps.rs linhas 101–112. A representação de posições continua expandida na linha 495 de rt.rs. Preferi uma arena comum com duas direções de crescimento para evitar uma reserva mínima ociosa por classe. |
| [LarpCity](https://git.larpcity.xyz/larpcity/larp/commit/c2f2cc1216ba84116b5934745893b9a4e866099f) | `c2f2cc12` | Consultei por Git. Blocos de 128 MiB e formato expandido, heaps.rs linha 64 e rt.rs linha 529. Os contadores de cache de partida não resolvem essa movimentação recorrente. |

Não trouxe blobs, código de forks novos, micromaps experimentais ou novos modos do tradutor para o comparativo. Uma atualização de base mudaria simultaneamente o cache, as correções visuais e o controle. Mantive o cálculo original de vértices e a tradução geral de DXIL. Os seis leitores novos são os HLSLs de substituição da própria base, compilados com o DXC local.

## Intervenções reversíveis

### CPU e submissão

- `12cb487` introduz [páginas por gravação](src/crates/larp-gpu/src/host/table_page.rs). Para listas de palavras pequenas, uma reserva de até 1.024 bytes no chunk atual substitui várias entradas no mutex do scratch. A reserva adicional só ocorre depois de encontrar espaço para o pedido original. As subalocações respeitam 16 bytes. [State::place](src/crates/larp-gpu/src/draw.rs:6858) só publica o restante quando já há uma view. O identificador da gravação e o heap precisam coincidir. Reset, replay e devolução de tabelas invalidam a página.
- `f95addc` acrescenta o modo `staged`. O cartão continua lendo os mesmos offsets. As escritas pequenas são reunidas em memória normal da CPU. [prepare_close](src/crates/larp-gpu/src/host.rs:11126) as publica em blocos antes de estacionar uma lista ou fechá-la imediatamente. O espelho usa até 64 KiB de payload por lista, retém até 8 KiB ocioso, além dos metadados. Se exceder a capacidade, a página escreve direto no destino mapeado. A preparação paga uma cópia adicional. O ciclo de vida da alocação GPU continua com a lista até a última submissão.
- [I] A diferença entre reserva simples e publicação agrupada cresceu com operações atômicas intercaladas. Isso é compatível com esvaziamentos frequentes de escritas combinadas. Não medi contadores de hardware que provem essa causa. O teste substitui a seção crítica por um mutex local e usa efetivamente as funções de páginas e publicação. Não executa as rotinas de preenchimento do título ou o Host completo.

### GPU e estruturas de RT

- `4aebc06` introduz [posições indexadas](src/crates/larp-gpu/src/rt.rs:578). A geometria com T triângulos e V vértices passa de 36T bytes de dados a 8T + 12V, além dos cabeçalhos. Um pacote contém três índices e a distância até os vértices em unidades de oito bytes. Nenhum FP32 é quantizado. A conversão e a transformação originais são compartilhadas com o caminho expandido em [vertex.hlsli](src/crates/larp-gpu/src/rt/vertex.hlsli). A cópia pode se deslocar sem correção de ponteiros.
- `21a4d1f` mantém a expansão quando a média do BLAS é inferior a 512 triângulos por geometria. Também ficam na base descrições incompatíveis, geometrias úteis sem índices, mais de 65.535 triângulos ou 65.536 vértices por geometria e economia inferior a 25% após alinhamento. As listas continuam retendo os intervalos. Um intervalo maior já retido pode continuar maior quando uma atualização couber nele. Não inferir VRAM devolvida a partir do tráfego de gravação evitado.
- O [leitor comum](src/shaders/replace/rt_positions.hlsli) conhece os dois formatos. Na inicialização, [compatible_readers](src/crates/larp-gpu/src/shader_replace.rs:622) exige os digests dos seis leitores carregados e as declarações de posições. Uma pasta antiga, mista, incompleta ou um compilador que mudar o digest mantém a produção expandida. Se a criação do pass novo falhar, existe a mesma saída. Na troca de pass os argumentos raiz são reaplicados. A [identidade do PSO](src/crates/larp-gpu/src/pipeline/host.rs:1128) inclui o bytecode efetivo. Os seis shaders novos podem gerar misses legítimos e uma pausa no primeiro uso. A rodada offline não estimou esse custo no save.
- Uma troca de topologia ou um rebuild incompatível pode exigir um intervalo novo. O TLAS anterior mantém a referência à cópia anterior até ser reconstruído, como na base. A nova distribuição de tamanhos pode alterar quando isso ocorre. Confirmar sombras, normais, água e geometria em movimento. O teste não reproduz um jogo completo de BLAS/TLAS, materiais, iluminação temporal ou o caminho de um ray query real.
- Na coleta por `LARP_CARD_TIMES`, [layout_line](src/crates/larp-gpu/src/rt.rs:566) separa os bytes de dados do intervalo, os bytes vivos, o máximo do pool, tiles retidos, recusas acumuladas e os buracos nos heaps. Os campos são contadores amostrados e podem mudar entre leituras.

### Heaps de buffers

`ec8f13e` muda a colocação em [heaps.rs](src/crates/larp-gpu/src/heaps.rs:173). Tiles esparsos avançam a partir do início do heap e os buffers placed são alocados a partir da extremidade alta. Os dois podem usar a capacidade inteira e continuam compartilhando uma única reserva vazia. A lógica de devolução continua nos proprietários anteriores. Uma peça placed retorna na destruição do recurso através da private data. Tiles retornam somente depois da retirada do mapeamento e aposentadoria. Não alterei flags, prioridades, o teto de 32 MiB por peça ou a ordem de GRAPHICS, COMPUTE e COPY. As variantes de 64 MiB foram avaliadas isoladamente. A candidata conserva 128 MiB por bloco.

## Resultados de release

As medidas abaixo são [M] sintéticas. Cada braço usa os mesmos dados lógicos dentro da comparação. O ensaio de tabelas altera os conteúdos entre passagens de forma determinística para detectar resíduos. Cada saída é conferida com o respectivo valor esperado. Os tempos de CPU de gravação são intervalos de parede do produtor. O tempo de GPU é a diferença de timestamps na fila direta, com a frequência consultada no dispositivo. O intervalo até a fence inclui gravação, envio, trabalho, cópia de leitura e espera. Não somar essas colunas.

### Combinação contra o comportamento original dos subsistemas

[Oito pares](evidence/run-Pairs-20261211-185226-701/pairs.json) alternam AB e BA em processos novos, quatro de cada ordem. Em cada processo o ensaio percorre seis variantes, girando e invertendo a ordem, com uma passagem de preparação sintética descartada e 18 amostras por variante. Cada ponto do par é a mediana das 18 amostras da variante selecionada. A tabela mostra mediana ± desvio absoluto mediano entre processos. A usa heap misto 128, reservas individuais e posições expandidas. B usa duas extremidades 128, publicação agrupada e posições indexadas. O caminho dos PSOs foi validado separadamente. O controle aqui é o caminho original exercitado pelo mesmo harness com as opções desligadas. Não é um boot da tag. [Log](logs/run-Pairs-20261211-185226-701-20261211-185226.log:16) · [Cálculo](paired.py)

| Medida | A | B | B − A | Variação |
|---|---:|---:|---:|---:|
| Tabelas, µs | 4.596,43 ± 56,98 | 212,38 ± 1,98 | −4.384,05 | −95,38% |
| Reservas sob mutex | 16.194 | 553 | −15.641 | −96,59% |
| Scratch reservado, KiB | 537,66 | 553,00 | +15,34 | +2,85% |
| Gravação CPU, µs | 4.656,18 ± 62,47 | 271,95 ± 3,13 | −4.384,23 | −94,16% |
| GPU no trecho RT, µs | 120,90 ± 0,29 | 22,17 ± 0,19 | −98,74 | −81,66% |
| Até fence, µs | 5.166,93 ± 65,28 | 573,48 ± 13,90 | −4.593,45 | −88,90% |
| DXGI local, MiB | 541,03 | 413,03 | −128,00 | −23,66% |
| DXGI não local, MiB | 28,04 | 28,04 | 0,00 | 0,00% |

A carga combina 16.194 tabelas de 1 a 16 palavras, memória GPU_UPLOAD, uma operação atômica a cada duas tabelas, 128 geometrias de 4.096 triângulos, 16.384 consultas, 24 leases de 1 MiB que sobrevivem a temporários de 15 MiB e a reutilização do heap. O ensaio de composição conserva os leases sem mapeá-los. O teste de heaps e o de realocação fazem os mapeamentos reais. A tabela modela uma sequência serial densa. O mutex, as operações entre reservas e o agrupamento a cada 176 tabelas são sintéticos. As tabelas são verificadas por shader e readback, palavra por palavra. Não extrapolar a economia para um quadro real. A pior mediana de processo até a fence foi 5.234,6 µs em A e 606,25 µs em B. Os percentis de oito pontos praticamente só identificam o extremo.

### Efeitos isolados e adversos

A [matriz de composição](logs/runtime-qa1-20261211-184912.log:874) contém 972 passagens registradas, 3 configurações de heap × 3 contextos de escrita × 6 variantes × 18 repetições. Todos os valores abaixo usam o heap de duas extremidades de 128 MiB e GPU_UPLOAD com uma atômica a cada duas tabelas. O tempo de GPU indicado cobre apenas o segmento de RT. [Código](src/crates/larp-gpu/src/rt/composed.rs)

| Variante | Tabelas, µs | GPU RT, µs | Até fence, µs |
|---|---:|---:|---:|
| Densa original | 4.390,20 | 119,79 | 4.841,90 |
| Apenas RT | 4.409,30 | 23,01 | 4.779,40 |
| Apenas páginas | 3.364,45 | 120,38 | 3.813,90 |
| Páginas e RT | 3.434,45 | 23,65 | 3.823,25 |
| Páginas com publicação agrupada | 209,40 | 119,34 | 642,20 |
| Publicação agrupada e RT | 209,40 | 21,25 | 545,55 |

Ganhos isolados não são aditivos. O efeito de apenas RT até a fence é menor que a dispersão do controle. O caso intercalado sem agrupamento manteve custo elevado. O teste com memória UPLOAD comum também foi executado, além do caso GPU_UPLOAD sem a atômica adicional. Os resultados completos e os extremos estão no CSV.

### Posições, formatos e realocação

| Carga | Repetições | GPU escrita + leitura, µs | Leitura isolada, µs | Até fence, µs |
|---|---:|---:|---:|---:|
| 1.024 × 128 triângulos, indexação forçada para diagnóstico | 24 | 42,85 → 42,34 | 1,82 → 2,02 | 458,55 → 471,85 |
| 512 × 512 | 16 | 41,90 → 25,15 | 2,03 → 2,24 | 319,90 → 312,00 |
| 128 × 8.192 | 24 | 279,86 → 145,23 | 10,96 → 10,29 | 497,10 → 364,70 |
| 32 × 32.768 | 24 | 276,98 → 124,83 | 10,03 → 10,37 | 468,80 → 325,35 |
| 64 × 4.096 e leitura de todos os triângulos | 12 | 123,60 → 107,90 | 56,13 → 82,24 | 1.114,50 → 1.047,80 |

[M] A última linha piorou **46,5%** na leitura. O agregado da GPU caiu 12,7%, com oito de doze repetições favoráveis. Uma cena que reler intensamente uma estrutura sem regravá-la pode ficar mais lenta. Nos casos comuns deste teste o leitor amostra 1/64 dos triângulos, em ordem sequencial. A versão inicial com 128 triângulos por geometria também apresentou regressão na escrita. O [limiar de 512](src/crates/larp-gpu/src/rt.rs:554) foi escolhido com a própria varredura, sem garantia de ótimo em jogo. A bateria de 456 passagens mede separadamente o leitor antigo, o novo com dados expandidos e o novo com dados indexados. Ela cobre formatos, offsets, limites, transformações e índices fora da faixa. O formato 16 já entra decodificado na etapa testada. [Fonte](src/crates/larp-gpu/src/rt/gpu_test.rs:302)

[M] No [ensaio esparso](src/crates/larp-gpu/src/rt/residency.rs), 192 geometrias com 32.768 triângulos e 17.000 vértices cada reutilizam um buffer sintético com deslocamentos diferentes. A alta reutilização favorece o caso indexado. São 6.291.456 triângulos e amostras de 512 primitivas por geometria, verificadas contra a CPU antes e depois de copiar o intervalo para outro endereço. Oito pares alternados, pool reservado de 512 MiB, chunks de 1 MiB, ambas as variantes sob o mesmo alocador de 128 MiB.

| Medida | Expandido | Indexado |
|---|---:|---:|
| Payload por cópia, bytes | 226.493.192 | 89.501.188 |
| Tiles por cópia, MiB | 217 | 86 |
| Heaps com uma cópia, MiB | 256 | 128 |
| DXGI local com uma cópia, MiB | 273,09 | 145,09 |
| Heaps com duas cópias, MiB | 512 | 256 |
| DXGI local com duas cópias, MiB | 529,09 | 273,09 |
| DXGI não local, MiB | 29,73 | 29,73 |
| Escrita GPU original, µs | 1.597,50 | 184,80 |
| Cópia GPU para outro endereço, µs | 1.143,89 | 432,43 |

Após o unmap e a fence, o alocador reteve o mesmo spare de 128 MiB em ambos os braços. O teste não reduz o tempo de carência do gerenciador da aplicação. A reserva de heaps e os snapshots DXGI foram medidos. O teste usa o shader de publicação, o carregamento de posições e o shader de realocação, sem construção real de BLAS ou travessia de raios.

### Fragmentação

[M] [Matriz final](logs/run-Heaps-20261211-185525-588-20261211-185525.log) com oito rodadas alternadas por política, cinco padrões, seis ciclos de reuso e verificação de sentinelas após a fence. Reserva em MiB na fase de reuso.

| Padrão | Misto 128 | Misto 64 | Extremidades 128 | Extremidades 64 |
|---|---:|---:|---:|---:|
| 16 × temporário de 31 MiB e tile de 1 MiB, depois 8 × 32 MiB | 768 | 768 | 512 | 512 |
| Denso, temporários e tiles de 4 MiB | 512 | 512 | 512 | 512 |
| Pequenos, 256 pares de 64 KiB | 128 | 64 | 128 | 64 |
| Mistura de tamanhos | 512 | 512 | 384 | 448 |
| Predomínio de tiles | 640 | 576 | 640 | 576 |

O primeiro padrão derrubou o tempo de reserva de 3.112,7 para 39,0 µs porque os buracos passaram a acomodar os temporários seguintes. No padrão misto, 113,5 → 98,5 µs. Os extremos são importantes. No padrão pequeno, a mediana caiu de 867,3 para 842,7 µs mas o máximo subiu de 1.215,4 para 1.706,2 µs. No denso, 199,8 → 200,6 µs, sem ganho. Em três padrões a configuração escolhida não economizou memória. Blocos de 64 MiB venceram em dois deles e ficaram 64 MiB acima dos de 128 na mistura. Mantive o tamanho original para evitar aumentar a frequência de criações e isolar a política de colocação. A segunda matriz reproduziu a mesma reserva, uso, spare e maior buraco da primeira. Não são traces das alocações individuais do jogo.

## Verificação e reprodução

- [Build release](logs/run-Build-20261211-185026-005-20261211-185026.log:19) com Rust 1.98.1 MSVC x64, ThinLTO, seis jobs, Cargo offline locked e DXC do SDK 10.0.26100.0. [GPU](logs/runtime-qa1-20261211-184912.log:351) com 282 aprovados e 19 ignorados no comando geral. Tradutor com 141 aprovados e sete ignorados. Os ensaios marcados como opcionais foram executados à parte conforme os logs. A nova prova de disputa de PSO usou seis solicitantes, 12 objetos e o mesmo resultado com previsão desligada e ligada. Não usei o seu tempo para atualizar os 68 pares da etapa independente.
- [Auditoria de código](source_audit.py) reconstrói as 146 leituras de 18 grupos de acesso dos seis arquivos em relação a `8edf6cd` e compara o escritor expandido com a fonte original. [Auditoria da entrega](audit.py) verifica SHA dos 190 arquivos, arquitetura do PE, módulos da lista de dependências, marcadores de produção e ausência dos testes. Compara via DXC os recursos e os 32 × 1 × 1 threads dos seis shaders antigos e novos. Exercita-se a rejeição de arquivo ausente, alterado e versão legada em [teste de contrato](logs/run-Package-20261211-185345-895-20261211-185345.log). Os módulos de XeSS, DLSS, FG, mips, pager, tradutor geral e os PSOs da primeira etapa permanecem intactos. As três DLLs Intel mantêm os hashes verificados. Não houve certificação visual.
- [Revisão de concorrência](src/crates/larp-gpu/src/host/table_page.rs:54). A listagem de páginas pertence à gravação, usa memória estável e tem fallback direto após 64 reservas. O contador da lista muda antes de devolver os chunks. O espelho publica dados antes do fechamento diferido. A integração com gravações interrompidas, gravação e envio do título em várias filas e perda de dispositivo ainda não foi executada no jogo. O teste de vídeos, input e FG também fica pendente.
- [Resultados completos](evidence/results.csv) e [JSON](evidence/results.json) contêm mediana, MAD, p95, p99, extremos, variação absoluta e relativa. Em amostras pequenas os quantis altos coincidem com o máximo. As linhas de reuso de heap agrupam seis ciclos por processo. Cada grupo de 48 pontos contém oito processos. Na matriz de composição, os grupos de 18 são repetições dentro do processo. Use [paired.json](evidence/run-Pairs-20261211-185226-701/paired.json) para a conclusão entre processos. Os campos de tempo são microssegundos salvo indicação explícita. O índice de braço da composição é 0 original, 1 RT, 2 páginas, 3 páginas e RT, 4 publicação agrupada, 5 agrupada e RT. Nas linhas RT, 0 é a base, 1 o leitor novo sobre a base expandida, 2 o formato indexado.
- O efeito indevido de perfil no laboratório anterior e sua reversão pontual estão documentados na [etapa de PSOs](../pso-20261211/RELATORIO.md). O hash do banco DRS ativo após aquela reversão era `FEA00170C6F3CA7C12CACDFFA8AE911B4934FA88C58781F8C5F6F6B853749CA0` e continuou igual nesta etapa. Não toquei no perfil nesta retomada. A release conserva a rotina original do upstream ao iniciar. A abertura de um caminho novo requer conferir a associação primeiro, sem gravar configurações.

No PowerShell, os modos abaixo usam a fila pesada instalada e não iniciam o runtime. Audit confere os registros existentes. Checks recompila a suíte da biblioteca e verifica o pacote. AB, Heaps e Pairs usam o executável de ensaio com hash fixado. Build escreve outra release em S: sem substituir a entregue. Cada execução pesada ganha novo registro. Para recalcular o CSV de outra série, passar ao script os caminhos do novo log AB e do log Heaps nessa ordem.

~~~powershell
Set-Location -LiteralPath 'S:\Sant-VI-dev\runtime-20261211'
pwsh -NoProfile -File .\reproduce.ps1 -Mode Audit
pwsh -NoProfile -File .\reproduce.ps1 -Mode Checks
pwsh -NoProfile -File .\reproduce.ps1 -Mode AB
pwsh -NoProfile -File .\reproduce.ps1 -Mode Heaps
pwsh -NoProfile -File .\reproduce.ps1 -Mode Pairs
pwsh -NoProfile -File .\reproduce.ps1 -Mode Build
python -X utf8 -B .\results.py
~~~

**Reversão.** A instalação anterior continua intacta. Para isolar a segunda etapa, usar o pacote anterior de PSOs. A configuração `off` no manifesto aponta também para o diretório de shaders antigos e desliga a previsão. Só desligar `LARP_RT_INDEXED` não retira o leitor novo. Para controle exato, usar o binário da revisão correspondente. Os modos da candidata exigem explicitamente as variáveis de `common` e `candidateOnly` do manifesto. O arquivo é um registro de laboratório, não um instalador. Não há atalho ou integração ao Vereda.

**Primeira comparação útil, após “pode abrir”.** Duas passagens de 60 s em movimento no save de 70%, mesma câmera e trajeto, cópias físicas privadas de save e cache no SSD, após conferir espaço e ausência de escritores. Usar o controle instrumentado da base e a candidata no mesmo perfil Series X, 1080p, Full, RT, DLSS Qualidade K, Reflex Boost e FG desligado. Repetir em ordem inversa se o trajeto for comparável. Conferir tempos do título, p50/p95/p99, 1% low, lacunas de submissão, engasgos, memória e orçamento, cobertura da indexação, recusas, mips e imagens. Comparar contra a versão de uso antes de qualquer promoção. Confirmar em XeSS-SR sem FG, depois XeSS-FG 2×, FPS reais e exibidos separados. Só uma missão longa pode estabelecer margem e estabilidade. A referência histórica é 6.400 MiB locais no save sem FG.
