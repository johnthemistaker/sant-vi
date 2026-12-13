# P0 experimental • evidências e decisões

Commit `eab701c519f6dc429ec7e5ef2e75bb7615fa4dd9`, branch `sant/fase3-p0`, baseada na release `ee54fe9`. Todo o trabalho de desenvolvimento e a compilação nesta retomada ficaram em S:. Nenhuma sessão de jogo, preload, geração de entrada ou bancada D3D12 foi iniciada. Os ensaios são de CPU e leitura de metadados. São úteis para excluir hipóteses e verificar equivalência. Não estimam FPS ou VRAM da revisão experimental.

## 1. Limite urbano e submissão

As passagens 07 e 08 da versão jogável totalizaram 4.503 intervalos em 202,018242 s. Um quadro levou em média 44,863 ms. Para 30 FPS faltam 11,530 ms por quadro, uma redução de 25,7% do tempo. O custo mediano da GPU nos blocos ficou em 31,40 e 30,26 ms, perto de 33,33 ms. A margem para aumentar o trabalho gráfico é pequena.

A [análise com ligação por chamada](linked.py) percorreu 72.854.789 eventos de três timelines anteriores, sem perda registrada. [Resultados completos](evidence/p0-link-summary.json). Cada recorte estável exclui intervalos maiores que 100 ms ou sobrepostos às esperas de PSO conhecidas para estudar o custo contínuo. Essa filtragem não é usada para as médias de gameplay. O alinhamento usa os relógios dos eventos de intervalo do título, a faixa de tempo do grupo de envio e a duração medida pelo clock da GPU. Há incerteza sobre o instante exato de envio dentro de cada grupo.

| Recorte e quadros estáveis | Lacuna sem envio, ms | Tradução em qualquer lista, ms | Tradução da mesma chamada, ms | Mesma chamada fora de execute, ms |
|---|---:|---:|---:|---:|
| [confirm40](evidence/s3-confirm40-linked.json), 1.963 | 11,54–12,13 | 5,57–5,72 | 2,87–2,94 | 2,02–2,07 |
| [diag](evidence/s3-diag-linked.json), 2.168 | 12,10–12,65 | 6,23–6,38 | 2,80–2,87 | 2,13–2,18 |
| [rua](evidence/s3-rua-linked.json), 2.118 | 11,99–12,55 | 6,08–6,22 | 2,84–2,90 | 2,09–2,14 |

Os limites correspondem aos dois posicionamentos temporais da lacuna. A coluna de qualquer lista é o resíduo após descontar a união das demais zonas na ordem do script. As duas últimas colunas usam uma interseção independente entre os blocos fechados, o vínculo de thin_back ao identificador de chamada e a lacuna. Não se somam as colunas. A ligação por identidade reduz o erro de atribuir trabalho de listas futuras à fila parada. Ainda pode haver espera do título, dependências legítimas, bloqueio de driver e pacing. Não há número positivo de milissegundos recuperáveis demonstrado em jogo.

No extremo conservador das três análises, submit_ask cobre 0,739–0,785 ms, submit_slots 0,405–0,421 ms, copy_send 0,558–0,571 ms e heapfeed 0,197–0,241 ms por quadro após as exclusões do script. A observação de 12 ms sem envio não autoriza retirar fences nem permite inferir que todo esse tempo pode ser convertido em desempenho. As janelas medidas também não justificam supor que uma única otimização de tradução alcance 30 FPS.

## 2. Mudanças e salvaguardas

- **Preparação de PSOs.** O [journal](p0/crates/larp-gpu/src/pipeline/make/feedback.rs) é ativado por um epoch hexadecimal de 64 caracteres. Usa S3C1 com BLAKE3, no máximo 4.096 identidades e 512 KiB. O maior valor entre espera, Create com blob e Create sem blob evita somar intervalos sobrepostos. O peso cresce com recorrência e decai para registros não observados quando é produzida uma nova geração. Um evento tardio mais caro pode substituir o menor valor em um mapa cheio. Cada checkpoint parte do histórico inicial imutável. Uma mesma sessão não soma recorrência a cada gravação.
- **Confirmação de demanda.** Uma criação anterior ao primeiro uso tem custo provisório. A demanda só o confirma se houve publicação com sucesso. O caminho que encontra o objeto pronto e os diferentes tipos de espera passam pela confirmação. A variante quad tem identidade distinta da base. A fila de demanda mantém prioridade. Os limites de RAM, esperas de desenho e sincronização permanecem.
- **Falha e concorrência.** O handle exclusivo do arquivo de proprietário em Windows bloqueia um segundo escritor da mesma campanha enquanto o primeiro processo está vivo. Cada tentativa de gravação usa temporário exclusivo. Erros mantêm o original e rearmam a gravação. O teste travou o destino para forçar falha real de rename no Windows, conferiu o arquivo anterior, desbloqueou e repetiu com sucesso.
- **Seleção.** A priorização reserva até 96 posições para custo medido e contabiliza bases implícitas de quad. A base recebe o menor rank aplicável. Famílias opcionais exigem shaders idênticos e grupos de até oito descrições, limite de 32 trabalhos, exclusão de histórico já conhecido e prioridade após o plano e uso observado. Bake e cull não entram por inferência. Famílias não têm reserva própria de objetos em RAM. A hipótese é a materialização prévia de blob. Ainda pode haver Create caro na primeira utilização.
- **CPU.** O [índice de conflitos](p0/crates/larp-gpu/src/heapfeed/components.rs) agrupa intervalos estritamente sobrepostos e preserva a ordem cronológica dos conflitos. A via rápida de cópias exige pelo menos 32 intervalos não vazios, prova disjunção após ordenar por destino e usa o planejador completo na sobreposição. A faixa de destino irrepresentável provoca falha explícita em vez de permitir aritmética circular. O [agrupador de bindings](p0/crates/larp-gpu/src/list/thin/bindings.rs) confere localmente o tamanho do payload, respeita os pontos de abandono e interrompe o grupo antes de operações diferentes. A reutilização incondicional de vetores COM foi retirada.
- **Envio.** A [varredura de páginas](p0/crates/larp-gpu/src/watch/sweep.rs) mantém a borda direita da cobertura durante uma passagem ordenada e só consolida novamente no fim. Abaixo de 32 peças continua pelo algoritmo original. A etapa altera o custo de manter a união, preservando os argumentos e a ordem de cada chamada ao kernel. A Timeline V2 pode registrar watch_batch e watch_singletons. O último indica a via efetiva.

## 3. Ensaios de CPU em release

O [log](logs/checks-eab701c.log) e os [valores individuais](evidence/checks-eab701c-metrics.json) incluem ambos os braços. As durações são tempo decorrido de rotinas em CPU, sob prioridade baixa e afinidade limitada. Não são tempos de GPU, uso agregado de todos os núcleos ou frametimes. Os casos com repetição alternaram a ordem dos braços. O número de pares não mede a variabilidade entre máquinas ou cenários.

| Trabalho por lote | Controle, µs | Experimental, µs | Variação | Vitórias |
|---|---:|---:|---:|---:|
| Cópias já ordenadas | 0,0997 | 0,0995 | −0,2% | 4/6 |
| Cópias disjuntas fora de ordem, 16 destinos | 1,7763 | 1,4759 | −16,9% | 5/6 |
| Cópias com sobreposição | 2,0356 | 1,9677 | −3,3% | 5/6 |
| Cadeia adversa, 322 escritas | 1.846,0 | 6,3 | −99,7% | 10/10 |
| Conflito denso, 322 | 8,65 | 13,95 | **+61,3%** | 0/10 |
| Endereços mistos, 322 | 60,0 | 14,9 | −75,2% | 10/10 |
| Conjuntos separados, 322 | 5,45 | 5,45 | ~0% | 5/10 |
| 16 bindings consecutivos | 0,0628 | 0,1157 | **+84,3%** | 0/12 |
| 128 intervalos, sucessos e falhas alternados | 45,874 | 1,583 | −96,5% | 12/12 |
| 128 intervalos, todas as consultas falham | 0,219 | 0,222 | **+1,5%** | 4/12 |

**Cópias.** Foram usados os 177.939 tamanhos de lotes observados nas três timelines. Apenas 40.886 tinham ao menos 32 entradas, antes de filtrar ordem, tamanho nulo e interseção. A topologia de destinos e endereços foi sintetizada em três padrões. Foram seis pares por padrão e 6.405.804 lotes nos dois braços em conjunto. O checksum dos comandos emitidos coincidiu. O p99 mediano no padrão disjunto caiu de 51,75 para 42,05 µs. Não se conhece a fração real de endereços beneficiada. Um teste independente reconstruiu o último escritor por byte em 120 cenários, incluindo 31/32/33 cópias e zeros.

**Conflitos.** O teste diferencial original cobre 1.400 sementes. Outros 360 casos com 63/64/65/322 pequenas escritas e 7/8/9 grandes compararam bytes, limites cronológicos e blocos coalescidos. O benchmark inclui o filtro por área do algoritmo original. A cadeia reversa é um caso extremo. Há regressão em lotes densos pequenos e médios. A opção fica desligada.

**Bindings.** O agrupamento perdeu em todas as 48 comparações de largura 1, 2, 6 e 16. O ensaio compara o decoder agrupado com chamadas escalares diretas a um estado protegido. Não reproduz toda a gravação D3D12, as chamadas externas nem os custos de contenção de uma partida. Mantive a implementação experimental desligada. Os testes comparam descrição, handle, layout transitório, constantes vazias, pares e ímpares, e limites de abandono.

**Write watch.** As 4.096 sequências geradas com sobreposições, adjacências, repetição e falhas preservaram a ordem de consultas e a união final. O ensaio mede o processamento dos intervalos com uma função simulada. Não inclui a latência do GetWriteWatch. As 12 repetições por caso indicam uma oportunidade em lotes grandes com sucessos frequentes. A distribuição real de sucessos e falhas ainda depende da nova telemetria.

**Catálogo.** A cópia de teste em S: resolveu 3.926 pares em 83.560 registros e validou a disponibilidade dos contêineres necessários em 19.046 entradas de shader. As identidades `10199eec0965590cb71d34fc058c4b13` e `b281512e131e4f4fba657bf70ab0bc49` ocuparam os ranks medidos 0 e 1 no ensaio do diário. Foi testada a recuperação de um irmão retido propositalmente fora da seleção. O teste usou dados conhecidos. Não é uma previsão independente de acerto numa rua nova. O plano de 3.926 adiciona uma identidade ao de 3.925, sem copiar o blob da pausa nem executar o título.

## 4. Reprodutibilidade e promoção

Os [cinco commits](patches-p0/eab701c/commits.txt) podem ser reaplicados em ordem com a [série](patches-p0/eab701c/serie.mbox) ou pelo [patch cumulativo](patches-p0/eab701c/changes.patch). A auditoria aplica o patch a um índice Git privado, compara a árvore resultante ao HEAD e testa a reversão. [Reproduzir-P0.ps1](Reproduzir-P0.ps1) roda os testes de CPU em diretório novo. A opção `-Recompilar` também refaz os builds com um job em S:. A execução exige as dependências Cargo locais e usa o caminho de teste fixado pela bancada. Não inicia partidas.

No material de engenharia, `LARP_S3_BIND_RUNS`, `LARP_S3_FEED_INDEX`, `LARP_S3_COPY_ORDER`, `LARP_S3_WATCH_SWEEP` e `LARP_S3_FAMILIES` estão desligados. `LARP_S3_COST_EPOCH` fica ausente até existir uma campanha privada controlada. O diário é separado por diretório e epoch. Não use o mesmo diretório em testes concorrentes. A identidade do driver é uma entrada do protocolo, sem detecção automática dentro do journal. A persistência em uso real, a publicação de recursos D3D12, a paridade visual e a cauda das opções combinadas continuam pendentes.

Não se promove um ganho por microssegundos de um kernel se o tempo total de envio, a abertura, a pressão de memória ou a estabilidade piorarem. O [protocolo](PROTOCOLO.md) define a comparação futura. O plano ampliado é a primeira variável a isolar.

## 5. O que o histórico teria previsto

No [teste cronológico](evidence/p0-temporal.json), cada passagem só pôde consultar criações gráficas bem-sucedidas, sem antecipação, de pelo menos 500 ms observadas nas passagens anteriores. A ordem foi diag, rua, rua2, confirm40, replay04, replay07 e replay08. Houve 22 ocorrências distintas por passagem e variante. Nenhuma estava no plano estático daquela execução. O índice de comparação de 83.510 registros reconheceu 15. Nenhuma dessas 15 compartilhou a sequência exata de shaders de uma ocorrência anterior com metadados conhecidos. Sete ocorrências ficaram sem classificação de família.

O conjunto observado é selecionado por falha da antecipação anterior. Os planos mudaram, portanto acertos já antecipados não aparecem nesse grupo. O teste mede o desafio residual, sem estimar a taxa de sucesso global. O [script](previsao_p0.py) usa apenas os misses caros e não simula todo o journal. A família de b281512e tinha quatro descrições, mas nenhum caso anterior desse subconjunto a apontou. A expansão permanece desligada. A inclusão de b281512e no plano experimental corrige a lacuna de seleção conhecida e ainda precisa provar criação e retenção antes da primeira demanda.
