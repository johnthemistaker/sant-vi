# Sant-VI eab701c | 12/12/2026 | 14h10 | Otimizado 04

## Conclusão

O driver confirmou consumo baixo mesmo com uso alto. O teto de potência não foi atingido. A sessão mostra demora no envio de comandos em parte dos trechos e custo alto da própria fila gráfica em outros. Os congelamentos mais longos coincidiram com a criação de pipelines gráficos. Uma partida não quantifica ganho de FPS disponível nem identifica sozinha uma instrução de shader culpada.

## Integridade e janela de análise

- Series X, DLSS Qualidade K, saída 1920×1080, entrada de até 1280×720, FG desligado, alvo 40 FPS, RT indexado. Perfil de aprendizado 02, COPY_ORDER e WATCH_SWEEP ligados. RTX 5060 Ti, driver 621.40. Processo de 14h10min39s até 14h15min27s, saída normal 0, perfis DRS inalterados. 1.152 leituras, nenhuma marcada parcial, gpu-errors.log vazio.
- Usei os 44 blocos completos após a transição inicial, de 14h11min37,65s a 14h15min23,62s. Cada um tem mais de 3 mil draws por quadro. Excluí os primeiros dez blocos, inclusive o bloco de transição com uso mediano de 10%. O log não permite saber a posição do personagem, a câmera ou se ele andou o tempo todo. Não atribuir este recorte a uma rota específica.
- 225,96 segundos, 6.021 intervalos de apresentação do título, 26,65 FPS efetivos. p50/p95/p99 de 35,27 / 51,61 / 70,05 ms. 22 intervalos acima de 100 ms, quatro acima de 500 ms e um acima de um segundo. Ao excluir os dois blocos com qualquer amostra sem foco, restam 214,98 s, 5.886 intervalos, 27,38 FPS e pior intervalo de 777,73 ms. O episódio de 4,82 s coincide com perda parcial de foco e PSO. O foco sozinho não explica a espera registrada.
- FPS calculado por contagem dividida pelo tempo dos intervalos brutos, sem média de FPS. Sensores do dispositivo inteiro a cada ~250 ms, agrupados pelo relógio UTC de end_unix_us. O tempo de CPU é do processo e indica núcleos lógicos equivalentes. A medição não fornece ocupação por shader nem uma timeline por lista.

## Potência

Das 904 leituras no recorte, 886 em primeiro plano e 700 em primeiro plano com uso geral de pelo menos 80%. Nas 700, as medianas foram 94% de uso, 81,68 W na potência média móvel, 83,11 W na instantânea, 3.007 MHz e 62 °C. Máximos de 93,94 W instantâneos, 92,25 W na média móvel e 65 °C. O contador acumulado de energia indica 76,06 W no recorte inteiro, contra 78,25 W pela média das leituras móveis desse mesmo recorte. São medições diferentes, compatíveis com consumo bem abaixo de 100 W. Não excluem picos mais curtos entre amostras.

O limite aplicado ficou em 198 W. O único bit observado foi 0x400, política de confiabilidade do clock. Também aparece em telas leves. Não houve bit de limite de potência ou térmico nas leituras. O bit isolado não comprova defeito, instabilidade ou perda de desempenho por overclock.

Nas mesmas 700 amostras, 62,70% de atividade dos SMs, 12,02% de ocupação de warps, 7,27% de uso da largura de banda DRAM, 3,16% FP32. As métricas têm denominadores diferentes. A baixa ocupação é pista para investigar paralelismo, latência e limites de recursos. Não significa que 88% da placa estejam disponíveis. Considerar também estágios gráficos fixos, RT e outras operações não representadas pelo contador de FP32. Definições no [cabeçalho da NVML](https://github.com/NVIDIA/go-nvml/blob/main/pkg/nvml/nvml.h) e na [documentação da NVIDIA](https://docs.nvidia.com/deploy/nvidia-smi/index.html).

Memória dedicada do dispositivo inteiro chegou a 8.053,7 MiB. Das 27 amostras de orçamento DXGI do processo, nenhuma registrou estouro. A menor folga foi 104 MB, com 6.506 de 6.610 MB. O sensor global e o orçamento do processo medem coisas diferentes. A cadência de ~10 s do orçamento pode perder picos. Tráfego de entrada PCIe em primeiro plano com mediana de 2.064 MiB/s. Não há demonstração de saturação de banda ou de paginação como causa.

## Congelamentos

11 dos 22 intervalos acima de 100 ms sobrepõem espera de PSO registrada. Somam 9,04 dos 10,65 segundos nesses intervalos. Os quatro acima de 500 ms estão nesse grupo. Reconstrução pelo intervalo bruto e pelo instante de término de cada espera menos sua duração. Não somar esperas paralelas. O maior intervalo teve 4.815,94 ms, espera de 4.806 ms, dos quais 4.737,5 ms de criação a frio da chave e765117d… . O maior sem PSO foi 357,32 ms às 14h13min31s, com 304,8 ms em preparação. O log agregado não localiza a operação interna responsável.

15 objetos criados em pelo menos 100 ms na janela, todos gráficos, sob demanda, cached_us=0, cold_us positivo e rejected=0. Cada um foi cruzado por (base, quad) com resident.s3 e o diário do perfil no fim da partida. Nenhum dos 15 pares exatos estava no plano estático de 3.926 pares. Dois tinham a base simples no plano, sem a variante quad. Não há snapshot do diário anterior para provar ineditismo absoluto. O runtime informou matched=3955 e missing=0 no carregamento, o que não cobre toda a demanda futura.

Reproduzi a ordenação de crates/larp-gpu/src/pipeline/make/feedback.rs, funções Cost::score e rank, com o diário final. Entram 8 dos 15, inclusive todas as 7 criações acima de 500 ms. A primeira é a de 4,8 s. Dos 96 candidatos, 62 já estavam no plano estático. Sobram 59 unidades do orçamento adicional porque take(EXTRA) ocorre antes da deduplicação e do débito. Oportunidade de testar preencher as vagas com novos pares elegíveis, preservando prioridade dos já residentes e contabilizando a base implícita. Medir tempo de boot, memória e trabalho do driver. Ver também resident.rs e o caminho alternativo para pipelines já desenhados. A projeção não garante que os objetos ficarão prontos a tempo. A próxima execução também terá cache aquecido.

## Gargalo sustentado

28 blocos inteiramente em primeiro plano sem registro de stall de PSO no bloco nem intervalo maior que 100 ms. Total de 142,49 s e 4.020 quadros, 28,21 FPS, com 22 blocos abaixo de 30. A fila gráfica por si só passou de 25 ms em 23 dos 28 blocos. Abaixo, FPS efetivo por grupo, tempos medianos dos blocos em ms por quadro e sensores medianos. Os dois recortes são ilustrativos e não cobrem todos os blocos.

| Recorte | Blocos | FPS | Fila gráfica | Lacunas | notSent | Espera atrás da cópia | ExecuteCommandLists | Uso | W |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| notSent ≥ 5 ms | 13 | 25,67 | 30,31 | 9,30 | 7,27 | 1,08 | 20,24 | 83% | 75,34 |
| notSent < 2 ms e FPS < 30 | 6 | 28,10 | 32,78 | 2,86 | 0,98 | 0,81 | 16,02 | 97% | 83,46 |

notSent está dentro das lacunas. ExecuteCommandLists é tempo de CPU e pode se sobrepor à GPU. Os tempos agregados de cardzones.rs têm fronteiras de amostragem próprias. Não somar medianas como se fossem cronologia de um quadro. As cenas têm cargas diferentes, sem inferência de ganho causal.

## Prioridades

1. Conferir se os PSOs exatos de pso-lentos.csv chegam prontos na próxima passagem. Comparar a política de prioridade com a mesma cópia inicial de cache e diário em cada braço. Repetir uma rota em movimento, sem usar telas leves na média.
2. Capturar um trecho com muitas chamadas e notSent alto, investigando preparação, tradução e envio de listas. Separar o pico de preparação de 304,8 ms das travadas por PSO. No grupo de notSent alto, mediana de 8.141 draws por quadro.
3. No trecho ocupado e com poucos vazios, perfilar as chamadas mesh/pixel df4b2c7798c14c90/d9fcb8a4425fc59b, a6a6702e5c2a8ba9/43fc2af1f70920f1 e adc5c689b0552cc2/64ea0f3428db6a24 que aparecem entre as mais caras. Medir registradores, ocupação por passe, esperas, tráfego e estágios fixos antes de alterar tradutor, RT ou qualidade. Manter perfil visual e limite de potência.

A pasta logs é uma cópia dos registros originais. O plano e o diário usados no cruzamento foram preservados ao lado deste documento. Nenhum arquivo operacional foi modificado.