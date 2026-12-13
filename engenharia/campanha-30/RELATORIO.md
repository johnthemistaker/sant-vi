# Sant-VI · primeira bateria urbana de 13/12/2026

**Decisão de coordenação.** Manter o controle de 6 tradutores e a imagem original. Preservar f8ebe4b por correções funcionais, sem anunciar ganho de FPS ou promover sobre a instalação pessoal. Quatro tradutores merecem nova comparação junto de uma prova de escalonamento. Reduzir resolução não resolveu o problema. Medir o caminho crítico CPU ↔ GPU e a distribuição de custo por passe antes de investir em outra família de shaders. O desempenho medido nesta rua está longe de 30 estáveis.

## Comparação reproduzida

- RTX 5060 Ti, driver 621.40. Jogo em janela local, entrada e capturas somente do título em primeiro plano. Controle A 0175fa2, B cumulativa f8ebe4b, T igual a B com 4 em vez de 6 tradutores, G igual a B com 960×544 em vez de 1280×720 internos. Saída 1080p, DLSS K, Series X, RT ligado e geração de quadros desligada. O modo G só é diagnóstico. Conferidos o executável, o log de tradutores, a criação DLSS e a mesma origem de cache e dados privados. DRS lido antes/depois em cada processo, sem alteração.
- Cada sessão recebeu nova cópia de 30.903 entradas da bancada. Não reaproveitamos as escritas privadas da sessão anterior. Os caches do driver e do sistema operacional persistiram. Ordem dos oito resultados ABTGGTBA. Há aquecimento e efeito de ordem por executável. Repetir as comparações com o mesmo binário para atribuir ganho a uma flag.
- 17 inicializações ao todo. Dois encerramentos no menu por foco, uma vista inicial divergente, três obstáculos na garagem, um obstáculo na saída, uma perda de progresso visual e uma passagem G com falha de leitura dentro da medição. O supervisor pediu o fechamento dos processos, registrados com reason=close e código 1 esperado pelo kit. Não houve término forçado. O primeiro A válido teve uma amostra DRAM parcial no menu, antes da janela. Foi reprocessado com o mesmo algoritmo. Nenhuma parcial nos trechos pontuados.
- O replay longo falhou no piloto depois de NW3. Antes da bateria pontuada, fixei três marcos para todas as passagens, da caixa elétrica às palmeiras e à NW 3rd Ave. O algoritmo exigiu movimento, correspondências intermediárias, ordem e duração, além de rejeitar perda de foco. Todos os oito resultados atingiram as referências 50, 59 e 69. Sem validação da extensão por pilares e curva nem direção em veículo. Não extrapolar a toda a cidade. O trecho atual tem cerca de 12 mil desenhos por quadro. A média histórica de 27,32 FPS era de blocos selecionados sob outra distribuição de carga.
- As comparações usam todos os intervalos completos entre fotos dos marcos inicial e final. Para cada braço, unir os intervalos das duas passagens para p95/p99 e percentual fora do prazo, sem tirar a média dos percentis. FPS é número de quadros dividido pelo tempo. A janela móvel conta apresentações em 1 s a cada 100 ms. Tempos de fila e notSent são médias das duas medianas por passagem de telemetria em blocos próximos de 5 s. Não são duração exclusiva de cada quadro.

| Seq. | Braço | FPS | >33⅓ ms | p95 ms | p99 ms | GPU ms | Sem envio ms | Folga mínima DXGI (MB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | A | 21,50 | 98,58% | 56,87 | 61,81 | 31,96 | 12,12 | 14 |
| 2 | B | 21,03 | 97,17% | 60,28 | 69,51 | 33,93 | 11,05 | −3 |
| 3 | T | 22,18 | 93,55% | 58,84 | 67,92 | 31,84 | 10,70 | 180 |
| 4 | G | 20,96 | 99,34% | 57,18 | 64,52 | 31,17 | 14,19 | 139 |
| 5 | G | 22,23 | 98,42% | 54,41 | 63,32 | 30,34 | 12,46 | 173 |
| 6 | T | 21,88 | 97,01% | 56,56 | 64,60 | 32,53 | 9,72 | 90 |
| 7 | B | 21,75 | 97,95% | 56,41 | 64,59 | 31,01 | 12,04 | 33 |
| 8 | A | 21,49 | 98,68% | 56,02 | 59,81 | 31,88 | 11,36 | 36 |

| Braço | Quadros | Tempo s | FPS | >33⅓ ms | p95 / p99 ms |
|---|---:|---:|---:|---:|---:|
| A | 1.826 | 84,95 | 21,50 | 98,63% | 56,36 / 61,34 |
| B | 1.848 | 86,41 | 21,39 | 97,56% | 58,40 / 69,14 |
| T | 1.850 | 83,97 | 22,03 | 95,24% | 57,84 / 67,86 |
| G | 1.867 | 86,48 | 21,59 | 98,88% | 56,33 / 64,51 |

7.391 intervalos. Todas as janelas móveis ficaram abaixo de 30. Zero pausas >100, >500 ou >1.000 ms entre marcos. Pior quadro de 92,82 ms. Na parte que começa após a criação DLSS e segue até NW3 houve 25 pausas >100 ms, todas antes da caixa, maior de 466 ms e nenhuma acima de 500 ms. Não houve sobreposição registrada de S3 wait nessas 25. Em separado, o próprio intervalo de transição que contém a criação do DLSS durou 1,61–1,95 s e teve espera de tradução alta. Não atribuir automaticamente a criação DLSS ou PSO. Os arquivos de captura e as tentativas inválidas permanecem no S.

## O que mudou na hipótese

B não venceu de maneira consistente. A diferença contra A foi −0,47 FPS na ida e +0,26 na volta. T superou B em +1,15 e +0,13, com variação de 0,72 no próprio B. O ganho agrupado de 0,65 FPS, cerca de 3%, e a redução de 1,34 ms em notSent são pistas. A mediana de Execute na CPU aumentou de 20,54 para 22,70 ms. O p99 de T não venceu na segunda comparação. Não promover T com dois pares. Em 03A, dos 7,58 e 7,44 ms médios de janela anterior nos pares positivos, seis tradutores estiveram simultaneamente em tradução por 1,64 e 1,68 ms. Zero tradutores por 1,32 e 1,31 ms. A parte com os seis em trabalho futuro foi 0,80 e 0,82 ms. Contagem de intervalos de tradução não equivale ao escalonamento do SO nem demonstra lista já pronta. Justifica testar menor competição, não prova excesso ou falta de workers.

G removeu 43,33% dos pixels internos. G perdeu 0,07 e ganhou 0,48 FPS contra B. A fila caiu cerca de 1,72 ms, enquanto o tempo sem envio cresceu 1,78 ms. Os sinais são compatíveis com o esgotamento antecipado da fila. Não há evidência de que baixar a resolução leve a 30. A GPU ainda custa perto de 32 ms na qualidade atual. Não descartar RT, geometria, passes fixos nem dependência CPU↔GPU. No controle, quadro médio de 46,52 ms exige recuperar 13,19 ms para 30 e 21,52 para 40. Mesmo removendo por hipótese os 11,74 ms medianos sem envio, a conta aproximada não garante 30. A diferença de estatísticas impede tratar isso como previsão exata.

## Decisões seguintes

1. Usar a sonda 03A em uma rodada curta, separada dos resultados principais. Identificar gravações disponíveis e sem serviço, chamadas aguardando produção e dependência efetiva de fence. Escolher intervenção reversível a partir dessa distinção, sem mudar flags de sincronização às cegas. Retestar T contra B em ordem invertida com o mesmo cache global já aquecido. Se uma lista pronta fica muito tempo sem worker disponível, fazer o contraste com oito. Se o produtor é preterido, testar prioridade limitada durante a gravação. Separar uma prova de Reflex Low Latency desligado para medir a troca entre latência e alimentação. Não misturar com Frame Warp.
2. Em outra janela, capturar com PIX as chamadas, barreiras, ociosidade e filas. Preferir Nsight Graphics GPU Trace e Shader Profiler para ocupação de warps, latências e stalls por shader. Comparar com execução sem profiler e confirmar caminhos de cache. Não usar FPS capturado como resultado. O runtime seleciona blobs-pix sob PIX. Um resumo agregado sem o limite de 40 zonas vale mais que continuar escolhendo três hashes às cegas.
3. Para os congelamentos, separar entrada no mundo, aproximação, trecho e exploração nova. A liberação do menu do primeiro processo A levou 126,21 s, com 65 criações antecipadas com blob >1 s. O A pontuado já estava aquecido e ficou em 19,75/21,27 s. O primeiro B levou 97,67 s, com 18 casos, e depois 19,30 s. Não comparar a primeira abertura de um executável com a oitava global como se os caches fossem iguais. Não há prova de eliminação dos PSOs inéditos.
4. Reproduzir em D3D12 isolado as quatro chaves críticas e as de blob lento, distinguindo tempo de CPU do criador, espera de fila, driver, primeira associação e primeira execução. Variar concorrência, origem dos blobs e ordem, sem limpar caches globais. Validar a prontidão antes de demanda e o custo para entrar no mundo. Separar o plano histórico de 3.960 pares de uma comparação prospectiva em rua reservada. Testar FRONTIER desligado, atual e pré-aquecimento por custo mutuamente exclusivo, com o mesmo catálogo e orçamento. Não aprovar se apenas empurrar a travada ao menu ou trocar stutter por pressão de memória. Se nenhuma política antecipar a criação inédita, atacar os shaders e estados que multiplicam o tempo de compilação e a contenção real.
5. Para reduzir intervenção, manter o replay com verificação visual. Uma fita sem correção não garantiria posição, velocidade, colisão ou trânsito. Avaliar LARP_INPUT_SCRIPT apenas como mecanismo de entrada, pareado aos marcos. Não há motivo para pedir outra gravação agora. Guardar em um só fluxo as tentativas e razões de rejeição, o resumo automático e o alarme no final. O custo de acompanhamento veio sobretudo de depuração de foco, câmera, validação e leitura de logs. Não houve medição contábil de tokens por etapa.

## Operação e integridade

Janela autorizada a partir de aproximadamente 10h58. Última passagem e arquivamento automático encerrados às 12h32min54s. A automação de foco e acompanhamento foi encerrada. Os dados de partida estavam exclusivamente no C durante cada replay. Não foi necessário excluir material anterior. Foram removidas cópias temporárias de cache idênticas à seed e dados descartáveis de DirectStorage depois da conferência no S. Essa reciclagem acumulada foi 39.063.830.962 bytes lógicos em 17 inicializações, não aumento líquido de espaço. A bancada permanece no C com cerca de 3,58 GB lógicos. Ações de limpeza limitadas ao próprio ensaio. Automações e arquivos auxiliares são privados, com prazo já fixado. Não executar novamente sem nova janela e preparação de destino exclusivo.

Evidências em [resultados.csv](resultados.csv), [tentativas.csv](tentativas.csv), [revisao.txt](revisao.txt), [espaco.json](espaco.json) e resultados/ por sessão. Usar campanha.py como registro da versão final do orquestrador, não bateria.py, que era a preparação inicial. conferir.py e resumo.py recalculam métricas. Os logs originais foram comparados com as cópias no S. Os dois arquivos DRS atuais correspondem aos hashes de entrada e saída da execução. O protocolo não valida paridade visual de todos os frames.

