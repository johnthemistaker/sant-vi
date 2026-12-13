# Sant-VI | Filas e orçamento de 30 FPS base

**Prioridade.** Medir quando o produtor entrega o último trecho necessário e quando a chamada do título pode entrar em `Execute`. A maior parcela demonstrada nas duas coletas vinculadas ocorre antes dessa entrada, inclusive quando a primeira lista na GPU tem ID zero. Dentro de `Host::submit`, investigar a preparação que antecede o primeiro envio. A espera medida para pegar o mutex e as dependências iniciais são pequenas nesse recorte. Preservar as fences. A evidência não sustenta que removê-las entregue 30 FPS estáveis.

Examinei a árvore limpa de `01-cpu-r2/src`, HEAD `ed6e32966383067ad6b8753065082a1a40dc76cf`. Os caminhos Rust abaixo partem de `crates/larp-gpu/src`. Os caminhos das evidências partem de `S:/Sant-VI-dev/engenharia`. Entre `0175fa2` e este HEAD o diff nessa pasta Rust só toca `descriptor/host.rs` e `descriptor/stage.rs`. Há duas populações diferentes. A 3.2 é de `0175fa2` no recorte usado. Os dois rastros S3 anteriores pertencem a outra revisão (`01-cpu-r2/RELATORIO.md:27`). Nenhuma das medições é uma execução de ed6e329. Fiz leitura e cálculos em memória, sem build, jogo, GPU ou novo ensaio de slots.

## Orçamento e incidência na 3.2

Recalculei `auditoria-32-20261212/blocos.csv` com `clean=True` e sessões B, UI2, UIW, U e I, como em `ANALISE-32.md:9,29`. Para cada bloco casei os dois relatórios de `cardzones` em `<sessão>/play.err` pelo fim mais próximo, distância inferior a 2 s, mesmo número de quadros e mesmo notSent no relatório principal. Usei o relatório detalhado de esperas para não depender da lista das 40 maiores zonas. Médias ponderadas por quadros, em ms por quadro, contagens arredondadas na origem.

| Recorte | Blocos | Quadros | Quadro | GRAPHICS | Entre listas | notSent | Já enviado | Dentro do envio | Com marca COPY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Limpo | 138 | 19.200 | 36,605 | 27,673 | 8,823 | 6,813 | 1,144 | 0,865 | 1,010 |
| Abaixo de 30 | 114 | 15.236 | 38,125 | 28,608 | 9,406 | 7,360 | 1,166 | 0,881 | 1,033 |
| Pelo menos 30 | 24 | 3.964 | 30,761 | 24,080 | 6,580 | 4,713 | 1,061 | 0,805 | 0,919 |
| 8.000 a 9.999 draws | 71 | 9.551 | 37,895 | 28,216 | 9,567 | 7,486 | 1,205 | 0,876 | 1,064 |

COPY está dentro de “já enviado”. Os três componentes de “entre listas” fecham a soma com arredondamento. As janelas de apresentação e GPU não fecham exatamente, com diferença absoluta média de 0,109 ms e máxima de 0,241. O estrato de draws cruza os anteriores. Os blocos lentos têm 8.775 draws em média e os rápidos 6.053. A diferença de duração entre populações não estima o efeito de uma intervenção.

- Para 30 na média faltam **3,271 ms**, ou 48% do notSent, mantido o resto. Nos blocos lentos faltam **4,792 ms**. Por bloco calculei `déficit = 1000 × s / frames − 1000 / 30`. Em 83 dos 114 lentos, metade do notSent seria insuficiente. Em **18**, nem sua remoção integral bastaria. Em 12 desses 18 o déficit excede notSent em mais de 0,25 ms. Em 106 dos 114 nem apagar todo o intervalo já enviado bastaria. É uma conta estática, sem redistribuição de trabalho. Um bloco de cerca de cinco segundos acima de 30 tampouco garante cadência por quadro.
- Em B/85, 43,254 ms por quadro, 34,78 de fila gráfica e 6,359 sem envio. Mesmo zerando notSent sobrariam 36,895 ms (`blocos.csv:252`, `B/play.err:4693`). Em U/165, a fila fica em 32,97 e a mesma conta deixa 35,051 ms (`blocos.csv:673`, `U/play.err:3960`). Há demanda por redução de custo gráfico mantendo a imagem e por controle das demais lacunas.
- Ocorrem 1,47 trechos notSent por quadro. Em 26 blocos houve pelo menos um acima de 33,33 ms. Em paralelo, `01-cpu-r2/evidence/blocking.json` mede 0,378 ms de espera de evento por quadro, 0,029 sem seis extremos, com 6,733 ainda sem envio. O custo de CPU de 18,303 ms em Execute cobre a chamada do título, inclusive a tradução e o preparo. Somá-lo ao tempo gráfico ou tratá-lo como duração da chamada nativa duplicaria trabalho. Os blocos limpos excluem as pausas de PSO que também inviabilizam estabilidade no trajeto completo (`ANALISE-32.md:9`).

## O que notSent mede

`cardzones.rs:497–535,668–709,839–887` e `host.rs:9613–9619,9646–9649,9684–9705`. Por fila e em ordem de início das listas medidas, `reach` conserva o maior fim visto. Se a próxima começa depois e é de outro envio com relógio válido, vale

```text
notSent = clamp(clock, reach, start) − reach
já enviado = start − clamp(clock, reach, start)
```

O relógio vem de GetClockCalibration antes do primeiro Execute nativo instrumentado. A marca `Sending.submission` é uma sequência própria, distinta da submissão do contexto da timeline. O mesmo envio cai em “dentro” e relógio ausente em “desconhecido”. Os grupos seguintes compartilham a primeira marca. Não há evento `gap` individual para essas duas categorias. Envios síncronos descartam as zonas ao terminar (`cardzones.rs:595–605`). A métrica é válida como intervalo entre marcas anteriores à entrega observada na fila gráfica. Não prova ociosidade de toda a GPU, bloqueio por CPU, prontidão anterior do próximo lote nem economia recuperável.

Há três assimetrias relevantes.

1. `residency.rs:151–187` ainda pode inserir espera de residência entre a amostra e a chamada nativa. O tempo do driver também entra do lado já enviado. Para auxiliares imediatas, `cardzones.rs:434–448` pode amostrar no fechamento. O flush separado cria outra marca em `cardzones.rs:568–577` e `host.rs:8406–8423`. A janela de `send_groups` só serve de referência temporal quando contém a marca pertinente.
2. `cardzones.rs:455–481,499–529,948–965` acumula bits desde o envio anterior. COPY, outra fila e fetch indicam uma espera inserida. A marca não mede quando a fence foi satisfeita e pode atravessar uma submissão sem listas. Na Rua, 986 chamadas nomeadas com janela anterior tinham o bit COPY e só 953 tinham evento `copy_wait` na própria submissão. Contagens não são durações de DMA.
3. `cardzones.rs:340–352,694–701,969–971` resolve timestamps e mede uma segunda leitura em uma de oito listas, extrapolando por oito. Estimativa de 0,846 ms por quadro no recorte, próxima dos 0,865 internos. É indício de perturbação da medição. Essa estimativa cruza os intervalos e não pode ser somada ou subtraída como economia certa. Conferir cadência com a sonda desligada.

## ID zero e nova conferência dos rastros

`host.rs:597–604,7004,11592,12990` atribui IDs positivos por geração. `cardzones.rs:585–592,611–619,660–664` passa literalmente zero para as auxiliares e o ID real para a lista do título. Há uploads, scatter, cópias e present (`host.rs:7282,7437,7734,8149,8560,14895`). Zero sozinho não informa o tipo. Na rota gráfica assíncrona sem `own`, a coalescência padrão antepõe auxiliares, desloca os finais dos grupos e pode usar o sinal do primeiro grupo para `sends_at` (`host.rs:6689–6696,6733–6745,10305–10312,10692–10698,10754–10761,10791–10794`). Uma auxiliar pode assim ser a primeira lista de um pacote que só pôde sair depois das listas do título.

**Conferência nova.** Reli os dois `01-cpu/temp/s3-*/timeline.tsv` completos, 15.164.789 e 25.153.043 eventos. Parti dos pares distintos (call, submission) com tempo positivo anterior à entrada em Execute em `01-cpu-r2/evidence/s3-*-pre.csv`. Para cada par houve um único gap gráfico elegível e uma única sequência GPU observada, `prepared.ends = 0`, perdas zero nas linhas selecionadas. Exigi para classificar zero com vínculo forte que um `gpu_list` positivo estivesse nos eventos `list` daquela submissão e compartilhasse fila, relógio e sequência com o zero imediatamente anterior ao gap. Exigi também contagem de listas GPU dessa marca igual à de `prepared`. A sequência comum sem cortes sustenta usar o intervalo de `send_groups` no subconjunto. Não individualiza a auxiliar nem prova dependência de cada recurso.

| Janela anterior a Execute | Diagnóstico, 2.168 quadros | Rua, 2.118 quadros |
|---|---:|---:|
| ID positivo, chamadas e ms/quadro | 1.265 · 2,681 | 1.193 · 2,620 |
| ID zero total, chamadas e ms/quadro | 1.711 · 5,460 | 1.656 · 5,418 |
| Zero com positivo na mesma marca | 1.565 · 5,044 | 1.464 · 4,905 |
| Zero com vínculo forte, incluindo contagem | **1.562 · 5,033** | **1.461 · 4,884** |
| Zero restante, excluído da atribuição forte | 149 · 0,427 | 195 · 0,534 |
| Dentre os fortes, com tradução do próprio lote | 1,212 | 1,183 |
| Dentre os fortes, só posteriores ou outras junto às posteriores, sem o próprio lote | 2,924 | 2,691 |
| Dentre os fortes, seis ou mais posteriores sem o próprio lote | 0,638 | 0,556 |

As três últimas linhas cruzam `s3-*-competition.csv` por chamada. A última é subconjunto da anterior. Na Rua, **90,1% do tempo anterior de ID zero** tem vínculo forte. Somando os positivos, 7,504 dos 8,038 ms anteriores estão associados ao lote por esses critérios. Para o diagnóstico são 7,714 de 8,141. A concorrência é retrospectiva. O trecho pode estar suspenso e a próxima parte do lote ainda nem ter sido entregue pelo produtor.

Exemplo reproduzível em Rua, `s3-rua-pre.csv:1195`. Chamada 105973, submissão 67138. Em `01-cpu/temp/s3-rua/timeline.tsv:11611050,11611130,11611149,11611186`, a lista 2315649 integra o lote preparado de 18 listas, sem corte. Em `:11767390–11767394`, a sequência 63613 começa com três zeros e inclui 2315649 no mesmo relógio. O gap sem envio de 6.429,024 µs e a janela de envio de 163 µs deixam 6.266,024 µs comuns. Desses, 4.736,024 µs precedem Execute. A marca COPY acompanha 608 µs **após** o envio. Atribuir os 4.736 µs à espera por COPY inverteria a ordem observada.
## Onde existe serialização e quanto ela cobre

`queue.rs:791–818` inicia a medição da chamada do título antes de `thin_submitted` e `submit_cut`. `list/thin.rs:825–919` resolve pendências. Em `queue.rs:232–278,505–545,915–965` esperas do título podem reter trabalho. Com `LARP_SUBMIT_AHEAD=0` nos cinco perfis (`config.json:33`), a rota imediata testa sendprep, destaca as listas e chama `execute_late`. O modo opcional desloca o preparo depois do destaque e mantém a ordem de Signal/Wait, com drenagens inclusive no present (`submitahead.rs:1–29`). Não antecipa a chamada do título que ainda não ocorreu.

Para medir exposição, reconstruí o intervalo comum `[fim(send_groups) − gap_us, início(send_groups)]` do método em `01-cpu/trace.py:47–55,87–109`, recortado pelos mesmos quadros estáveis de `01-cpu-r2/producer.py:21–35,87–118`. Cruzei com `submit` e suas fases pelos mesmos dois IDs. Não houve sobreposição entre janelas selecionadas. A tabela inclui só chamadas com parcela pré-Execute positiva. Por isso o total difere da soma de gaps de todas as chamadas completas em `s3-*-producer.json`. Tempos expostos em ms por quadro, sem inferência de ganho.

| Parte da janela | Diagnóstico | Rua | Só zero forte na Rua |
|---|---:|---:|---:|
| Janela completa selecionada | 11,028 | 10,918 | 6,363 |
| Antes de Execute | 8,141 | 8,038 | 4,884 |
| Entrada de Execute até entrada em submit, incluindo thin | 0,721 | 0,808 | 0,325 |
| Entrada de submit até início de send_groups | 2,166 | 2,073 | 1,154 |
| Dentro de submit, aquisição medida do mutex | 0,00060 | 0,00058 | 0,00034 |
| Dentro de submit, submit_dependencies | 0,00098 | 0,00101 | 0,00058 |
| Dentro de submit, submit_order | 0,709 | 0,625 | 0,346 |
| Dentro de submit, submit_ask | 0,646 | 0,604 | 0,368 |
| Dentro de submit, submit_uploads | 0,462 | 0,482 | 0,261 |

**Mutex.** `host.rs:10190–10227,10566–10595` serializa snapshots e estado de escrita compartilhados e pode esperar por dependências ou capacidade. `timeline.rs:223–242` expõe entrada e aquisição. Esse delta não inclui a trava já adquirida pelo planejador em `host/sendprep.rs:464–470,515–524`, a retenção até publicar o voo ou o limite de listas em `host.rs:9985–10006,10013–10066`. Baixa espera direta não exclui serialização no produtor, na fila retida ou após o envio. Destravar snapshots globalmente arriscaria ler a geração errada.

**Preparação.** `submit_order` já inclui o primeiro dreno de heap, pieces e pequenos uploads seguido de Signal de COPY (`host.rs:10270,10348–10366`). `submit_ask` cobre mais que a consulta, inclusive flush e snapshots (`10366–10597`). O segundo dreno acolhe escritas tardias e sinaliza antes do mapeamento e de card_before (`10601–10685`). Não somar tempos aninhados de copy_send ou heapfeed. Oportunidade testável é adiantar preparo puro de um prefixo comprovadamente fechado, preservando a captura final das alterações. Antecipar indiscriminadamente o primeiro dreno repetiria uma otimização existente.

**Dois tipos de divisão.** sendprep corta chamadas elegíveis por peso e dependências antes de submit (`host/sendprep.rs:27–35,366–388,446–470,515–529`). Nas 565 linhas periódicas “last” das cinco sessões completas, 1.096 de 300.901 chamadas foram divididas (0,36%). As janelas desse contador têm outro relógio de relatório e incluem carregamento. Já `send_groups` preserva sinais de escritas no fim de listas dentro de uma submissão. Marcas coincidentes já são reaproveitadas (`host.rs:9672–9705,10824–10828,16708–16724`). Fundir sinais ou diminuir o limiar indiscriminadamente não tem suporte no recorte.

## Fences e teste decisivo

- **GRAPHICS ↔ COMPUTE.** `queues.rs:122–139` escolhe a fila por tipo. `host.rs:9582–9598,9756–9768,9776–9784,9862–9938,10285–10304` evita waits já satisfeitos, cobre ordens explícitas e setup, recursos comuns e leituras indiretas desconhecidas. O caminho compute toma o maior valor necessário e pode ainda esperar o fetch do relay (`9950–9969,10746–10753`). A coalescência pode atrasar a marca vista por compute até o primeiro grupo gráfico. A configuração registra async compute habilitado (`B/play.err:41`), mas **138/138** blocos têm zero tipos medidos na fila compute e nenhum relatório detalhado aponta outra fila, fetch ou combinação. Não há custo crítico demonstrado para relaxar essas dependências. Dispatch na fila gráfica conta em GRAPHICS.
- **COPY.** `host.rs:7537–7577,7584–7627,10762–10771` sinaliza trabalho pendente, descarta valores cobertos ou concluídos e coloca Wait na fila consumidora. A espera protege leitura e vida de alocadores, destinos e staging, inclusive em present próprio. Há dependências inversas para tiles e scatter (`9826–9841,3333–3357`). `LARP_S3_COPY_ORDER` simplifica o planejamento de cópias disjuntas (`host/copy_stream.rs:176–179`, `host.rs:435–444`), sem remover fences. Nos 138 blocos o tempo já enviado com marca COPY foi 1,010 ms em 8,05 trechos por quadro, dos quais 0,558 ms em 1,64 trechos com envio menos de 1 ms antes do fim anterior ou depois. Restam 0,451 ms com antecedência maior. Outros 0,135 ms não têm marca de espera. Exemplo em `B/play.err:3944,3950`. Nem 1,010 nem 0,451 medem a duração efetivamente bloqueada pela fence.

**Teste proposto, sem execução nesta investigação.**

1. Em coleta autorizada na mesma revisão, registrar geração da lista, último trecho entregue, enfileiramento e início real por thread, `for_external` e sua espera (`list/thin.rs:792–802`), fechamento do produtor, Execute, entrada e saída de held, aquisição anterior no planejador e publicação do voo. Para cada auxiliar registrar tipo, ordinal, envio separado ou anexado, grupo físico e clocks imediatamente antes e depois da chamada nativa. Vincular cada Wait ao Signal, valor, conclusão observada, primeiro consumidor e momento seguro de reciclagem. Separar o que a CPU aguardou do que apenas enfileirou.
2. Calcular uniões por quadro para o caminho até o primeiro lote consumível. Se o trecho necessário não estava entregue, investigar a gravação do produtor e as esperas externas. Se estava pronto e sem serviço, testar prioridade só para trabalho pronto do lote necessário. Se domina a preparação após Execute, comparar o controle com preparo antecipado apenas de metadados imutáveis. O modo submit-ahead já disponível serve de controle de sobreposição, com drenagens e mudanças de rota contabilizadas. Medir COPY apenas onde o consumidor chegou antes da conclusão e não havia outro predecessor pendente. Rejeitar ganho aparente que migre para o envio seguinte, present, relay ou recuperação de memória.
3. Alternar A/B e B/A no mesmo trecho, câmera, cache, resolução, DLSS, RT, draws e estado de streaming comparáveis, FG desligado. Repetir sem CARD_TIMES para quantificar perturbação. Conferir tempo de quadro base, p95/p99, fração acima de 33,33 ms, sequências de atrasos, pausas com PSO separadas e trajeto integral. Exigir mesma ordem observável, sem leituras antigas, reciclagem prematura, falhas de dispositivo ou regressão visual em capturas pareadas. O critério é redução sustentada do tempo real e das caudas. Queda isolada de notSent não valida 30 FPS.
