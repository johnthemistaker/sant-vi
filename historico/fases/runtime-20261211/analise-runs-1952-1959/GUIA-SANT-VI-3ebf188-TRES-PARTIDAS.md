# Sant-VI 3ebf188 · guia de decisão após três partidas reais

**Referência de engenharia de 11/12/2026 · RTX 5060 Ti 8 GB · Ryzen 5 8400F · Windows · horários de Brasília (UTC−3)**

**Decisão recomendada.** Preservar a candidata e seu cache como controle experimental. Dar prioridade à criação de PSOs antes do primeiro uso e à redução da memória física exigida na cidade. Em seguida, investigar a fila gráfica ociosa antes do envio e os picos de RT. Manter FG desligado até obter estabilidade. Nenhuma destas capturas demonstra mais de 30 FPS base sustentados.

**Três conclusões que mudam a próxima etapa**

1. Na terceira partida, **16 de 16 intervalos acima de 1 s** coincidiram com espera por PSO. A união temporal das esperas cobriu 59,35 dos 60,09 s desses intervalos. Os 23 eventos de criação de pelo menos 1 s dentro do recorte coincidiram com 23 arquivos novos. O catálogo inicial já continha as 2.682 descrições compute encontradas após R3. A oportunidade é selecionar e preparar antecipadamente as descrições caras.
2. **8.121 MiB de uso local para 7.042 MiB de orçamento.** No pico, os 484 MiB livres dentro dos heaps cobririam menos da metade do excesso. Mais tarde, 864 MiB livres nos heaps de buffers coexistiam com um maior intervalo contínuo de apenas 100 MiB. A solução precisa reduzir recursos simultaneamente vivos e permitir a devolução de blocos inteiros.
3. **O jogo pediu 33,333 ms nas três sessões.** O perfil atingiu 30 FPS em trechos leves. Em cinco blocos densos consecutivos do DLSS sem espera registrada nem intervalo acima de 100 ms, entregou 24,74 FPS. O caminho até superar 30 passa pelo ritmo solicitado pelo título, pelo envio de trabalho e pelo custo gráfico.

Neste guia, **medido** significa leitura dos registros ou cálculo reproduzível sobre eles. **Indício** sinaliza associação sem identificação causal. **Proposta** indica trabalho futuro. Esta auditoria só leu evidências e fontes. Não houve nova execução do título, preload, build, alteração de scripts, caches, saves, perfis ou instalação.

**Como usar o guia.** A seção 1 define a comparação. As seções 2 e 3 fundamentam os dois P0. As seções 4 e 5 separam travadas e limite sustentado. As seções 6 e 7 localizam as funções e definem os ensaios. As seções 8 e 9 preservam as referências e a lista de candidatos para correlação.

## 1. O que foi comparado

| Sessão | Evidências originais | Reconstrução da imagem | Recorte principal | Blocos |
|---|---|---|---|---:|
| R1 · 195237-073 | [configuração](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/config.json) · [console](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.log:4) · [telemetria](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:477) | XeSS Ultra Quality | 19:54:21,265–19:58:25,159 | 43 |
| R2 · 195930-905 | [configuração](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/config.json) · [console](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.log:4) · [telemetria](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:773) | XeSS Ultra Quality | 20:02:00,762–20:08:05,632 | 60 |
| R3 · 202456-485 | [configuração](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/config.json) · [console](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.log:4) · [telemetria](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:499) | DLSS Qualidade K + RCAS | 20:26:29,285–20:33:16,347 | 72 |

As três usam `3ebf188afbcecbce7f0cce92e796d2a3874000ef`, `sant/runtime`, derivada da Vodka 0.5.2. Revalidei os 190 arquivos contra o [manifesto](C:/Sant-VI-dev/runtime-20261211/candidata/manifest.json) e o executável contra a [auditoria da release](S:/Sant-VI-dev/runtime-20261211/evidence/audit.json). R1 e R2 têm configurações idênticas. Trocar o valor de `LARP_UPSCALER` de `xess` para `dlss` em R1 reproduz o texto integral da configuração de R3. As partidas compartilharam a mesma pasta privada de cache e dados.

**Perfil confirmado.** Xbox Series X escolhido por argumento e lido de volta pelo [runtime](S:/Sant-VI-dev/runtime-20261211/src/apps/larp/src/run.rs:81). A identificação do dispositivo distingue [X de S](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-hle/src/modules/xsystem.rs:163). Saída 1920×1080, escala 2/3, texturas Full, iluminação alta, reflexos médios, motion blur desligado, RR e FG desligados. A aplicação de parâmetros altera os valores originais do console, inclusive a saída proposta de 3840×2160. A disponibilidade de Streamline e os valores antigos do INI não demonstram FG ativo. Ver [configuração efetiva](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.log:15) e [primeira aplicação](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.log:24).

- R1/R2 registram XeSS, máximo de 1280×720 para 1920×1080, [preset Ultra Quality](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/xess.rs:319). R3 registra [criação de DLSS](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:499) em 1280×720, `perf_quality=2`, `preset="K"` e `ray_reconstruction=false`. As zonas de GPU confirmam a execução. R3 também registra [AMD RCAS](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:497) com força 0,2 e alvo intermediário de 16 MiB. A comparação abrange os dois caminhos completos.
- Nas três, as listas diferidas usaram seis threads, o pool de PSOs iniciou nove workers, o limite de compilação em segundo plano durante o jogo foi de dois workers e houve duas vagas de antecipação. As páginas de descritores foram publicadas em lote, os leitores de posições FP32 passaram pela verificação e os heaps DEFAULT usaram `ends128`. Ver [inicialização](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:50), [tabelas](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:75) e [RT e heaps](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:151).

### 1.1 Métricas comparáveis · 18.927 intervalos de Present

| Métrica | R1 · XeSS | R2 · XeSS | R3 · DLSS K |
|---|---:|---:|---:|
| Intervalos | 4.314 | 6.230 | 8.383 |
| Segundos somados | 243,892 | 364,866 | 407,058 |
| **FPS efetivos com pausas** | **17,69** | **17,07** | **20,59** |
| FPS otimistas retirando a união PSO | 27,48 | 23,91 | 25,59 |
| Melhor janela de cerca de 5 s | 29,90 | 30,01 | 30,00 |
| Melhor trecho contínuo de pelo menos 60 s¹ | 24,37 | 27,35 | 27,75 |
| p50 / p95 / p99 em ms | 34,81 / 64,43 / 350,03 | 36,57 / 76,95 / 327,24 | 34,16 / 65,33 / 165,84 |
| Maior intervalo em s | 13,664 | 17,667 | 14,617 |
| >100 ms · total (com / sem PSO) | 115 (103 / 12) | 168 (101 / 67) | 136 (71 / 65) |
| >500 ms · total (com / sem PSO) | 32 (32 / 0) | 39 (36 / 3) | 32 (28 / 4) |
| >1 s · total (com / sem PSO) | 16 (16 / 0) | 15 (15 / 0) | 16 (16 / 0) |
| >100 ms por minuto · com / sem PSO | 25,34 / 2,95 | 16,61 / 11,02 | 10,47 / 9,58 |
| >1 s por minuto | 3,94 | 2,47 | 2,36 |
| Tempo com PSO / tempo total nos intervalos >100 ms | 85,15 / 91,72 s | 102,93 / 120,00 s | 78,30 / 93,13 s |
| Tempo com PSO / tempo total nos intervalos >1 s | 59,23 / 60,90 s | 75,03 / 76,74 s | 59,35 / 60,09 s |
| Tempo dos intervalos >100 ms sem PSO detectado | 1,67 s | 12,46 s | 12,54 s |
| União PSO em todo o recorte | 86,90 s | 104,27 s | 79,49 s |
| Parcela dessa união coberta por compute | 39,72 s | 59,33 s | 37,16 s |

¹ Para cada início de intervalo, o primeiro fim que completa pelo menos 60 s. Melhores trechos a partir de 19:55:54,227, 20:04:21,681 e 20:29:44,541. Incluem possíveis menus e transições. R3 tem um trecho de carga muito leve dentro desse minuto.

**Fração do tempo total sobreposta a esperas de PSO** · cada bloco vale cerca de 2 pontos percentuais

| R1 | R2 | R3 |
|---|---|---|
| ██████████████████ 35,63% | ██████████████ 28,58% | ██████████ 19,53% |

**Leitura crítica.** R3 melhorou a média e o p99. A frequência das pausas de mais de um segundo quase empatou com R2. De R2 para R3 o tempo médio caiu de 58,57 para 48,56 ms por intervalo. A parcela sobreposta a PSO caiu de 16,74 para 9,48 ms, explicando contabilmente 7,25 dos 10,01 ms de diferença. O restante passou de 41,83 para 39,08 ms. R1 tinha 36,39 ms residuais. A sequência de caches, os percursos e o tempo em cenas leves mudaram. Não é possível atribuir os 3,52 FPS adicionais sobre R2 ao DLSS.

**Sensibilidade à duração.** Limitando cada sessão aos intervalos completos terminados nos primeiros 240 s do respectivo recorte, resultam 17,75 / 18,87 / 22,31 FPS e 27,49 / 24,35 / 26,67 na conta otimista. R3 ainda lidera na taxa efetiva, mas esse corte também deixa de fora seu pior trecho final. Nem igualar a duração nem eliminar aritmeticamente as esperas iguala a carga das cenas.

### 1.2 Regra do recorte e encerramentos

Reproduzi os [critérios da auditoria anterior](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/analisar.py) e conferi todos os intervalos de R1 e R2 com [a primeira série](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/frames-1.csv) e [a segunda](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/frames-2.csv), inclusive as interseções de PSO e compute. Para R3 usei a criação efetiva da feature DLSS como marco análogo à inicialização do XeSS. Somente blocos inteiros com início posterior ao marco e fim anterior ao pedido de fechamento entram. R1 termina no último bloco completo disponível. Amostras de memória até 100 ms após o último bloco. O maior desvio de continuidade entre blocos foi 76 µs.

Cada lista `samples_us` foi alinhada ao `end_unix_us` do [retorno de Present](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:13923). FPS efetivo = número de intervalos dividido pelos segundos acumulados. Percentis pelo posto superior. Para cada espera registrada, subtraí a duração em ms do instante final, uni os intervalos simultâneos e interseccionei com cada Present. Qualquer sobreposição conta como “com PSO”. Deslocar o alinhamento em ±1 ou ±5 ms preservou todas as contagens com PSO acima de 100 ms e 1 s. O [log de espera](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:539) só emite eventos a partir de 50 ms. “Sem PSO” significa **sem espera registrada que se sobreponha**. O cenário otimista subtrai a união, mantendo todo o restante fixo. Trabalhos podem se sobrepor e mudar de ordem, então não é uma previsão de desempenho.

| Run | Fora do recorte principal | Encerramento e Windows |
|---|---|---|
| R1 | [Transição de 26,046 s](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:3280), 25,644 s com PSO. Depois do último bloco, [frame 6306](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:5067) com compute de 7,146 s e esperas simultâneas. | AppHangTransient 19:57:51, AppHangB1 19:58:38, Application Hang 1002 às 19:58:41. Código informado −805306369. Sem encerramento normal registrado. |
| R2 | [Bloco de transição](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:805) inclui 2,164 s e 1,098 s. [Bloco final](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:2600) inclui 4,935 s. | AppHangTransient 20:03:14. [Janela fechada](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:2596) às 20:08:11, [suspensão excedeu o prazo](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:2613) às 20:08:12. |
| R3 | [Transição do frame 2100](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:537) de 12,113 s, dos quais 11,080 s com PSO. [Bloco final](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2463) inclui 2,922 s e 2,893 s com PSO. | AppHangTransient 20:26:58. [Janela fechada](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2460) às 20:33:21,407, [suspensão excedeu o prazo](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2474) às 20:33:22,416. |

Conferi Application e System entre 19:52 e 20:35. Eventos 40233–40235, 40237 e 40241, o último identificado como `vodka.exe`. O evento transitório de R3 veio cerca de 4 s depois da pausa do frame 2358. R2/R3 registram fechamento da janela, sem prova de crash nem de quem solicitou o fechamento. Nenhum registro consultado confirmou remoção do dispositivo, falha fatal de alocação ou reinício do driver como causa.

## 2. P0 · Por que o cache aquecido ainda deixa a partida congelar

### 2.1 O que existia antes e o que apareceu durante a execução

A [origem privada](C:/Sant-VI-dev/runtime-20261211/partida/origem.json) foi clonada da Vodka 0.5.2. O [inventário congelado às 20:19](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/inventario-cache.json) guarda os nomes da referência e os nomes com horários após R2. Comparei esses dados com os [blobs privados](C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines/blobs) após R3. Na coluna intermediária, atribuí arquivos pelo horário de modificação dentro de cada sessão.

| Conjunto | Antes | Novos antes do recorte / dentro / depois | Depois | Natureza do dado |
|---|---:|---:|---:|---|
| R1 | 2.588 | 91 / 140 / 5 | 2.824 | Limite de R1 reconstruído por horário, sem foto intermediária |
| R2 | 2.824 | 70 / 258 / 7 | 3.159 | Estado final de R2 preservado no inventário |
| R3 | 3.159 | 219 / 149 / 2 | 3.529 | Diferença direta entre dois inventários |

Os 3.159 nomes anteriores continuam presentes, com os mesmos horários de modificação em µs. Os 370 novos somam 36.696.616 bytes, cerca de 35 MiB. Todos apresentam cabeçalho `VICBLOB1` e comprimento declarado consistente. O inventário anterior não contém hashes dos conteúdos. A verificação de metadados não garante identidade byte a byte nem aceitação pelo driver.

**Método de correlação.** Para cada evento `made_here=true`, procurei a última modificação de cada blob na vizinhança de ±5 ms do término da criação. As linhas `made_here=false` entram na união temporal de esperas, sem contar como outra criação. O gravador é assíncrono. Um arquivo novo exclusivo e temporalmente próximo é evidência forte de uma criação sem blob local reutilizável, mas o log INFO omite a chave. Também pode haver uma gravação concorrente. Nenhuma associação abaixo identifica sozinha o shader do título.

| Criações do recorte | R1 | R2 | R3 |
|---|---:|---:|---:|
| ≥1 s com um único arquivo novo / total | 20 / 20 | 23 / 23 | 23 / 23 |
| Composição das ≥1 s · compute / graphics_depth | 4 / 16 | 11 / 12 | 9 / 14 |
| ≥500 ms com um único arquivo novo / total | 36 / 48 | 45 / 45 | 41 / 41 |

Os 66 candidatos de pelo menos 1 s são distintos. Em R3, o maior desvio entre esses 23 términos e os arquivos foi 1,176 ms. O casamento único sobreviveu desde ±1,5 até ±50 ms. No arquivo integral de R3 são 27 de 28. A exceção é o [frame 43](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:145), na abertura. Dos 110 eventos de R3 com `made_here=true` e ≥100 ms no recorte, 98 deram um único arquivo novo, quatro deram múltiplos e oito ficaram sem candidato. Os oito são as linhas 907, 910, 1043, 1162, 1168, 1314, 1364 e 2297. Ausência de gravação próxima não comprova acerto em disco.

### 2.2 As criações críticas de PSOs compute em R3

Cada linha apresenta a criação pelo próprio solicitante. Δ é o horário do arquivo menos o horário final do evento. Os identificadores são nomes de blobs do host, impróprios para uso direto como sementes do título.

| Frame | Fim local | ms | Δ µs | Nome novo no cache |
|---|---|---:|---:|---|
| [2100](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:522) | 20:26:23,066 | 4.658 | +835 | `08b150f20e8733dac848e394f6d4b4e8` |
| [2100](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:530) | 20:26:28,962 | 5.496 | +825 | `5aca9338fd15daa59ee7469e0168556b` |
| [2358](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:606) | 20:26:43,750 | 3.841 | +917 | `0543cbd781bda20caa5299a79b3aab7d` |
| [2358](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:611) | 20:26:47,123 | 3.336 | +1.065 | `940bb63493ee2e85c8f5ccc8c4652b41` |
| [2358](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:615) | 20:26:50,866 | 3.716 | +997 | `5a99610db253220a55ee555c9772082f` |
| [2358](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:619) | 20:26:54,418 | 3.516 | +706 | `12709ea05d807408fb16b1fe9b048223` |
| [10016](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2244) | 20:32:32,480 | 6.645 | +668 | `dbe99f9ae5bc27b60a0d64ea4d05f505` |
| [10016](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2245) | 20:32:38,158 | 5.676 | +557 | `b1fd19e1c4302cfece076fb63863ef3b` |
| [10268](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2363) | 20:32:57,060 | 1.183 | +956 | `5d63863f4355348d203a7f54c4a00313` |
| [10268](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2370) | 20:33:00,590 | 4.714 | +532 | `ba2943368abf8f92dcd5265ecd2e9d3f` |
| [10268](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2376) | 20:33:05,082 | 4.490 | +677 | `7bdcc602636ff189f7976c9168072b55` |

- **2100** pertence à transição inicial excluída do comparativo. Somar todas as linhas daria 60,099 s para uma união de 11,080 s. Os dois eventos principais terminam antes do teto de 90 s. O [checkpoint seguinte](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:533) ainda mostra `expired=0`.
- **2358** está no recorte. Os quatro maiores trabalhos ocupam 14,409 s dentro de um [Present de 14,617 s](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:628). As criações menores de 660 e 793 ms se sobrepõem. [O registro de 64 vencimentos](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:623) saiu cerca de 32 ms após o último compute. O limite de 90 s contado desde [20:25:04,055](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:55) já havia passado às 20:26:34,055. O fechamento da admissão e a limpeza da lista podem ocorrer em momentos diferentes. A linha de memória seguinte indicou 7.007 / 7.084 MiB. Mesmo com orçamento local ainda disponível na amostra, a pausa ocorreu.
- **10016 e 10268** produziram intervalos de 12,361 e 9,262 s, com 12,322 e 9,204 s de sobreposição compute. Em 10268, a criação de 1,183 s correu junto com trabalho maior. Com 2358, esses três intervalos somam 36,239 s, 60,3% do tempo de todas as pausas acima de 1 s de R3. Uma política limitada à entrada do mundo deixa os dois últimos casos expostos.

### 2.3 Separação entre história, disco e objeto em RAM

| Último estado observado | R1 | R2 | R3 |
|---|---:|---:|---:|
| Chaves aprendidas na entrada / distintas com semente | 0 / 3.117 | 3.155 / 3.155 | 3.258 / 3.258 |
| Pedidos base observados (`asks`) | 2.219 | 2.561 | 2.701 |
| Tentativas / nomes encontrados no índice ou na fila de escrita | 2.056 / 1.964 | 1.687 / 1.617 | 3.023 / 2.804 |
| Construídas / falhas | 92 / 0 | 70 / 0 | 219 / 0 |
| Objetos tomados diretamente / vencidos registrados | 6 / 58 | 0 / 64 | 0 / 64 |
| Pré-leituras tentadas / consumidas / restantes ao expirar | 128 / 87 / 40 | 128 / 3 / 125 | 128 / 81 / 46 |

Fontes dos estados finais [R1](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:4962), [R2](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:2615), [R3](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2476) e dos descartes [R1](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:3275), [R2](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:681), [R3](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:623). R1 foi interrompida, portanto seu último estado não cobre todo o trecho. `expired` é local a cada gravação. Os zeros posteriores não desfazem o descarte.

**História do título.** O [catálogo anterior](S:/Sant-VI-dev/pso-20261211/metadata/created-pipelines.bin) de 83.494 registros é prefixo byte a byte do [catálogo privado após R3](C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines/created-pipelines.bin) de 83.510. Os 16 registros acrescentados são gráficos. As 2.682 descrições compute já estavam lá. A fronteira observada após R2, 51.726.756 bytes, corresponde a 83.504 registros. O [arquivo de contêineres](C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines/created-shaders.bin) tinha sua última escrita às 19:57:31. Isso torna plausível preparar muitos desses PSOs antes de o título recriá-los. Uma descrição anterior ainda pode exigir tradução e uma compilação nova para o host.

O [histórico após R3](C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines/first-use-v1.txt) contém 3.360 chaves distintas, incluindo todas as 3.117 da [semente](C:/Sant-VI-dev/runtime-20261211/candidata/first-use-seed.txt). Com [deduplicação por chave](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:927) e [histórico recente primeiro](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:116), o crescimento de 3.258 para 3.360 implica 102 chaves base adicionais. Das 2.701 solicitações base de R3, 2.599 já pertenciam ao conjunto inicial e 2.515 à semente. A cobertura de nomes de cerca de 96,2% não garante prontidão. Variantes quad são aprendidas à parte.

**Blob já em disco.** Cruzei as 2.701 primeiras chaves do histórico com o [catálogo de chaves](S:/Sant-VI-dev/pso-20261211/metadata/catalog.tsv) e os mapeamentos históricos [compute](S:/Sant-VI-dev/pso-20261211/evidence/compute-join.csv) e [gráficos](S:/Sant-VI-dev/pso-20261211/evidence/graphics-join.csv). Restringindo a blobs presentes antes de R3 e relações únicas nos dois sentidos, 1.518 chaves têm candidato anterior, 899 compute e 619 gráficos. São candidatos históricos, sem confirmação de aceitação neste binário. As três assinaturas compute do [primeiro bloco de GPU](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:177), `052a2316a03b9ba1`, `a133bf0a24aff410` e `4c0ac499ad613809`, tinham candidatos antigos. O frame 43, com 1.364 ms e sem gravação próxima, é um bom teste de carregamento com blob existente. Não é possível escolher entre os três pelo log.

**Objeto pronto.** `on_disk` apenas evita a criação especulativa quando o índice ou a fila já tem o nome. [A leitura real](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs.rs:504) ainda valida os bytes e [a criação](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs.rs:621) pede o PSO ao driver, com nova tentativa se o blob falhar. [A pré-leitura](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs/stage.rs:15) limita 128 tentativas, 16 MiB acumulados e 1 MiB por arquivo. `hits=81` conta 81 retiradas de blobs pré-lidos. Não significa 81 objetos já criados. O contador de tentativas avança antes de validar e inserir.

A [antecipação](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:349) mantém até 64 objetos. Em R3, 64 objetos prontos foram soltos sem consumo direto e outros 155 sucessos não se traduziram em retirada do conjunto retido. A estrutura de retenção guarda referências mesmo após `take`, até o próximo descarte. Não há lista de chaves expiradas. O trabalho dos dois executores somou 150,02 s de tempo decorrido em chamadas de preparação em R3. A soma inclui paralelismo e não equivale a tempo de CPU, tempo bloqueado nem ganho de jogo. Não se pode afirmar que os seis compute de 2100 e 2358 foram descartados. A associação a seis blobs novos favorece falta de preparação útil para esses pedidos. O mesmo número 219 para arquivos pré-recorte e sucessos de antecipação é uma coincidência de totais, pois houve criações sob demanda antes do recorte.

### 2.4 Redesenho de PSOs

1. **Registrar a ligação por evento.** Em [`key_of` e `ready`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:256), [`wait_for`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:539) e [`HostPipeline::new`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/host.rs:787), ligar chave do título, base/quad, estágio, frame, hash do [blob do host](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs.rs:290), primeira oferta, início e fim da produção, primeiro pedido e motivo de descarte. Os hashes usam insumos diferentes. Separar fila, tradução, assinatura raiz, I/O, validação, `Create*PipelineState` com e sem blob, recusa e publicação. O [resumo existente](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs.rs:1105) está em DEBUG e agrega por tipo.
2. **Preparar uma seleção pequena do catálogo antes da criação ao vivo.** Hoje [`created`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:957) em modo lazy chama `attach/offer` só quando o título cria o objeto. Reaproveitar a reconstrução de [`listed`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:990), [`list`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/created.rs:519), [`containers` e `quads`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/created.rs:366) filtrando por custo evitável, prazo e frequência da rota. Priorizar compute de vários segundos e graphics_depth caros. Não enfileirar o catálogo inteiro. Compartilhar a mesma instância sob demanda, validar configuração, adaptador, driver, shader e estado, preservar o fallback.
3. **Separar admissão, retenção e gravação.** [`open/stop`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:219) encerram a admissão por tempo, por pressão ou pela [detecção de mundo](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:13993) de 3.000 draws/quadro. [`save`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:407) também esvazia objetos quando a janela fecha. Em R2, o descarte às 20:01:39 precedeu a inicialização XeSS às 20:01:56. Testar retenção até primeira demanda com limites de bytes, fase e custo, reciclando slots consumidos. Preservar o limite de comprometimento de RAM e o [controle de espaço](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:331). Comparar com carregamento seletivo de objetos comprovadamente lentos mesmo quando há blob.
4. **Preservar prioridade e correção.** [`next`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:1414), [`note`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:238), [`Pending::make`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:121) e [`wait_for`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:539) precisam garantir uma publicação por chave, retomada após falha e demanda antes de especulação. Medir acertos prontos a tempo e milissegundos poupados. Não desligar as esperas para esconder custo, pois isso muda a cobertura gráfica e a ativação da própria antecipação.

## 3. P0 · VRAM na cidade

### 3.1 O que o medidor está contando

O [relatório de memória](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/hostmem.rs:414) divide bytes por 2²⁰, mesmo quando imprime “MB”. As tabelas usam MiB. Uso local e orçamento são a leitura do processo via DXGI naquele instante. O orçamento muda e não é a capacidade física nominal de 8 GiB. `shared` é memória do sistema contabilizada pelo DXGI. Não mede diretamente quanto foi paginado.

[`Account::total`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/hostmem.rs:317) inclui os pools e as folgas de seus heaps. [`now`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/hostmem.rs:334) incorpora ao total livre o espaço de texturas `texFree`. Portanto, a folga dos buffers é `free − texFree`. Em R3, a diferença para o `heap_free` direto de [`card_pieces`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps.rs:554) foi inferior a 1 MiB nas 40 leituras pareadas. `no pool` é o resíduo entre uso DXGI e conta local da camada. Já inclui custos não atribuídos do runtime, driver, pipelines, swap chain e SDKs. Não somar as folgas duas vezes nem somar `held` ao RT.

| Medida local em MiB | R1 | R2 | R3 |
|---|---:|---:|---:|
| Amostras acima do orçamento / total | 20/23 | 31/32 | 34/40 |
| Amostras acima do alvo interno | 20/23 | 31/32 | 39/40 |
| Uso mediano / pico | 7.212 / 7.235 | 7.718 / 7.871 | 7.873 / **8.121** |
| Orçamento observado mín.–máx. | 6.852–7.090 | 6.781–7.082 | 7.033–7.084 |
| Excesso mediano / máximo simultâneo | 173 / 196 | 697,5 / 873 | 831 / **1.079** |
| Maior distância ao alvo interno | 636 | 1.307 | **1.520** |
| Livre total mediano / máximo | 564 / 702 | 828 / 1.123 | 570 / 1.184 |
| Folga de buffers mediana / máxima | 225 / 281 | 555 / 674 | 241 / 864 |
| `texFree` mediano / máximo | 348 / 429 | 312,5 / 510 | 314 / 467 |
| `no pool` mediano / máximo | 816 / 848 | 904 / 959 | 979,5 / 1.023 |
| Compartilhada mediana / máxima | 1.285 / 1.414 | 1.294 / 1.298 | 1.263 / 1.270 |

As leituras são periódicas, também disparadas ao cruzar o orçamento. As frações de amostras não são frações exatas do tempo. Medianas e máximos de colunas diferentes podem ocorrer em horários diferentes. Em R2 o [maior excesso](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1435) ocorreu antes do [maior uso](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1746). R1 teve [pico de 7.235 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:4467).

**Leituras no pico de uso de cada sessão, em MiB** · cada linha usa uma única amostra

| Pico | Geometria | Streaming | Outros objetos de textura | Cópias | Alias | RT | Folga DEFAULT / texturas | Sem pool |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [R1 · 19:56:40](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:4467) | 1.352 | 1.092 | 1.131 | 733 | 569 | 560 | 225 / 419 | 821 |
| [R2 · 20:05:27](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1746) | 1.448 | 1.179 | 1.129 | 750 | 569 | 543 | 658 / 348 | 911 |
| [R3 · 20:30:59](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1817) | 1.836 | 1.286 | 1.125 | 822 | 569 | 633 | 179 / 305 | 995 |

Entre os picos de R2 e R3, a geometria aumentou 388 MiB e a folga nos buffers caiu 479 MiB. Os alvos e a memória de alias ficaram parecidos. O aumento de 250 MiB no uso total inclui todas essas variações. Não é uma medida isolada do custo de DLSS.

### 3.2 Três estados da fase de maior pressão

Não há coordenadas nem marcador de bairro. Uso “cidade” para a fase de maior demanda relatada pelo jogador, aproximada pelo crescimento da geometria e dos heaps a partir de 20:28:50. Nas 25 leituras de 20:28:54 até o fim, todas acima do orçamento, o uso mediano foi 7.947 MiB, com excesso mediano de 905 MiB. Antes, entre 20:27:32 e 20:28:13, o excesso oscilou entre 5 e 28 MiB.

| R3 em MiB | [20:30:59 · pico local](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1817) | [20:31:20 · pico de RT](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1908) | [20:33:15 · folga máxima](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2435) |
|---|---:|---:|---:|
| Uso / orçamento / alvo interno | 8.121 / 7.042 / 6.601 | 8.050 / 7.042 / 6.601 | 8.046 / 7.033 / 6.594 |
| **Excesso sobre o orçamento** | **1.079** | **1.008** | **1.013** |
| Geometria | 1.836 | 1.756 | 1.308 |
| Texturas de streaming ocupadas | 1.286 | 1.260 | 1.207 |
| Objetos de textura, alvos e cópias auxiliares | 1.125 | 1.129 | 1.143 |
| Cópias de memória do título | 822 | 819 | 764 |
| Alias compartilhado | 569 | 569 | 569 |
| RT total, incluindo posições | 633 | 768 | 476 |
| Tabelas e scratch / heap gráfico / RCAS | 176 / 174 / 16 | 176 / 174 / 16 | 178 / 174 / 16 |
| Livre em DEFAULT / `texFree` | 179 / 305 | 124 / 259 | 864 / 320 |
| `no pool` | 995 | 995 | 1.023 |
| **Excesso restante se todo espaço livre voltasse ao SO** | **595** | **625** | **−171** |
| Déficit para o alvo interno sob a mesma hipótese | 1.036 | 1.066 | 268 |

Itens são arredondados para baixo individualmente. O volume classificado como ocupado inclui reservas internas, recursos em trânsito e memória ainda referenciada. Nem todo byte ocupado é carga útil da cena. No pico, a decomposição por classes do próprio runtime dá 484 de cache, 998 de recursos que admitem escolha de memória, 3.122 de streaming e 3.515 obrigatórios. É uma segunda vista do mesmo total.

**O que cresceu.** R3 começou com 718–733 MiB em cópias, atingiu 822 e terminou com 764. O alias permaneceu fixo em 569. Entre 20:31:20 e [20:31:30](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1954), geometria e RT juntos caíram 533 MiB. A folga DEFAULT subiu de 124 para 658 MiB. O uso DXGI caiu somente 63 MiB. O volume vivo diminuiu, mas os heaps físicos permaneceram alocados.

**Fragmentação comprovada nas amostras.** O total reservado em heaps DEFAULT chegou a 2.688 MiB, 21 heaps de 128, às [20:30:55](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1798) e não recuou nas leituras restantes. No [pico local](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1819), havia 179 MiB livres e o maior buraco era 21 MiB. No [pico de RT](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1910), 124,56 e 83 MiB. Nas 77 leituras de RT a partir de 20:31:30, a folga variou de 657,88 a 864,19 MiB com maior buraco de no máximo 100 MiB. **Nenhuma dessas leituras mostrou um heap inteiramente vazio.** Na [última leitura pareada](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2437), até seis heaps, 768 MiB, caberiam aritmeticamente em uma compactação ideal. O teto no pico local era um heap e no pico de RT era zero. Não há garantia de movimentação segura ou desse retorno físico.

**Texturas.** No pico havia 128 blocos de streaming com 1.592 MiB reservados, 305 livres. `texFree` pode estar espalhado entre recursos e classes incompatíveis. O bloco superior é [32 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:59), com cinco pools no [alocador](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/d3d12ma/shim.cpp:32). Os mips retidos tinham mediana zero nas três sessões. Em R3, as linhas de memória do recorte somam 23.355 MiB descartados do conjunto de texturas retidas. É fluxo acumulado, com possíveis descartes repetidos e arredondamento, sem equivalência com uma economia simultânea. Houve 65 colocações em heap criado acima do alvo e zero em heap individual segundo esses contadores. O [caminho de emergência](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/d3d12ma/shim.cpp:143) ainda admite crescimento para atender a textura visível. A sonda histórica [sobre blocos e pressão](S:/Sant-VI-dev/runtime-20261211/VRAM-investigacao.md:18) já encontrou folga com zero blocos devolvíveis.

**Orçamento.** `--stream-budget 2800` muda metas de categorias. O [pool nativo permanece em 6.236 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:54). [`Figures::target`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardmem.rs:122) reserva o maior entre 1/16 do orçamento e 256 MiB. A decisão de crescer texturas em [`may_grow`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardmem.rs:238), o descarte de [`Store::trim`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/mips.rs:1783) e a admissão de cópias em [`may_place`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardmem.rs:251) não constituem um teto global. A meta interna pode usar uma leitura de orçamento ligeiramente defasada. Reduzir somente o streaming arrisca aumentar descartes e recriações.

**DLSS, XeSS e `no pool`.** Antes da reconstrução da imagem, os últimos resíduos eram 395, 395 e 391 MiB. Perto de 120 s de cada recorte, foram [816](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:4362), [890](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1341) e [957 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1143). A diferença mediana R3−R2 é 75,5 MiB. As próprias sessões XeSS diferem 88 MiB na mediana. Mais PSOs retidos, duração, cena, descritores e alocações internas do driver interferem. A única parcela extra de pós-processamento claramente individualizada em R3 é o scratch RCAS de 16 MiB, já fora do resíduo. O custo isolado de VRAM do DLSS permanece indeterminado.

### 3.3 O ganho demonstrável de `LARP_RT_INDEXED`

| Contador do recorte | R1 | R2 | R3 |
|---|---:|---:|---:|
| Cópias indexadas / total | 43.525 / 165.603 | 43.631 / 147.843 | 109.372 / 272.736 |
| Volume expandido equivalente → payload selecionado, GiB acumulados | 18,65 → 11,43 | 28,10 → 17,57 | 42,68 → 25,81 |
| Redução lógica de bytes | 38,75% | 37,48% | **39,53%** |
| Máximo do contador de uso do pool / maior `held` amostrado, MiB | 179,81 / 189 | 234,72 / 241 | 239,01 / 243 |

[`write_copies`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt.rs:4168) contabiliza os bytes lógicos que seriam necessários no formato expandido e o payload escolhido para as cópias efetuadas. Os 16,87 GiB de diferença acumulada de R3 não medem tráfego real de barramento, nem VRAM simultânea. No pico local, o intervalo de RT indicou 58,48 MiB a menos de payload, cerca de 195,7 MiB vivos em posições e 216 MiB de chunks de posições mantidos. Esses 216 já pertencem aos 633 MiB de RT. O [pool de 512 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:152) é virtual. `refused=0` em todas as leituras se refere especificamente à [classe Positions](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/sparse.rs:682).

Manter a precisão FP32, a verificação dos [seis leitores](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/shader_replace.rs:622) e as condições de [`production_plan/copy_plan`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt.rs:554). Ainda falta medir a diferença em DXGI, o custo de leitura e a duração total com a mesma rota em modo expandido. O [ensaio adverso anterior](S:/Sant-VI-dev/runtime-20261211/RELATORIO.md) registrou leitura 46,5% mais cara quando todos os triângulos eram consultados. Não creditar o ganho atual uma segunda vez.

### 3.4 Quanto é recuperável sem cortar qualidade

**Conta de necessidade.** Mantendo o orçamento do pico, recuperar 1.024 MiB deixaria 7.097 MiB, ainda 55 acima do limite. Recuperar 1.280 deixaria 6.841, com 201 de margem e 240 acima do alvo interno. Recuperar 1.536 deixaria 6.585, apenas 16 abaixo do alvo. A reserva para FG requer outro teste.

**Proposta de divisão da meta, em MiB líquidos simultâneos.** Estes são tamanhos de redução que justificariam cada frente. Só os limites de folga foram medidos. A viabilidade de cada parcela precisa ser demonstrada.

| Frente e unidade de aceitação | Cenário de 1 GiB | Cenário de 1,5 GiB | Como procurar sem reduzir qualidade |
|---|---:|---:|---|
| Backing DEFAULT, incluindo geometria, RT e fragmentação | 512 | 768 | Liberar 4 ou 6 blocos equivalentes. Separar ciclos de vida, ocupar chunks já mapeados e evitar reter tiles esparsos em muitos heaps. |
| Texturas de streaming, blocos físicos | 128 | 192 | Mapear ocupação por pool e tempo de vida. Reutilizar lacunas compatíveis e permitir esvaziamento de blocos frios. Preservar mips visíveis e medir faltas e recriações. |
| Cópias do título fora da parcela DEFAULT acima | 192 | 288 | Encontrar sobreposições, cópias redundantes e janelas frias com tamanho conhecido. Publicar substituições mantendo referências antigas até a fence. |
| Objetos de textura fora dos grupos anteriores | 192 | 288 | Inventariar alvos simultâneos, twins de profundidade, temporários e duplicações. Reutilizar somente com prova de vida útil e barreiras corretas. |
| Alias já compartilhado e `no pool` | 0 | 0 | Não há evidência para prometer economia aqui. Medir o resíduo por componente antes de atribuir uma meta. |
| **Total a provar em DXGI** | **1.024** | **1.536** | Cada byte físico entra uma só vez. |

No pico de RT, retirar quatro heaps exigiria reduzir a ocupação DEFAULT em pelo menos 387,44 MiB, mesmo com compactação perfeita. Para seis, pelo menos 643,44 MiB. O valor ocupado inclui tiles, scratch e recursos aguardando conclusão. Se a telemetria mostrar pouca sobra nesses grupos ou se as cópias candidatas já estiverem contabilizadas nos heaps, a proposta não fecha. Não há evidência hoje para prometer 1,5 GiB sem perda visual. A meta de 1 GiB também exige intervenção no volume vivo.

## 4. P1 · Travadas fora das esperas de PSO

**Separação mais conservadora.** Nos 65 intervalos de R3 acima de 100 ms sem sobreposição, 25 duraram ao todo 3,36 s dentro de blocos que também tiveram outros PSOs lentos. Os outros **40 somaram 9,18 s em dez blocos inteiros sem espera registrada**. Aplicando o mesmo filtro, R1 teve zero nesses blocos puros e 12 em blocos mistos. R2 teve 21 em blocos puros e 46 em mistos. Essa distinção evita atribuir a um intervalo curto o máximo de PSO de outro quadro.

Três dos dez blocos puros de R3 concentram 28 travadas, todos os quatro intervalos sem PSO acima de 500 ms e 7,05 s dos 12,54 s sem PSO. Cada máximo abaixo pertence ao bloco inteiro, em milissegundos. As colunas podem refletir fatos simultâneos ou quadros distintos. A linha inicial de cada link contém os intervalos de Present, seguida pelas medições das filas e das chamadas.

| R3 · janelas separadas | >100 ms / pior Present | ExecuteCommandLists máx. | Fence máx. | Antes do envio máx. | Atrás de COPY máx. | Construção RT / posições máx. |
|---|---:|---:|---:|---:|---:|---:|
| [20:30:51,557–57,334](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1803) | 11 / 569,59 | 458,52 | 571,27 | 460,80 | 6,61 | 139,57 / 314,50 |
| [20:31:12,555–17,882](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1894) | 13 / 370,53 | 222,34 | 372,34 | 177,52 | 121,53 | 208,25 / 5,60 |
| [20:31:17,882–23,433](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1918) | 4 / 739,01 | 637,98 | 757,20 | 350,22 | 104,31 | 92,34 / 323,80 |

**O que a telemetria permite concluir**

- A [medição de ExecuteCommandLists](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/queue.rs:708) começa antes da resolução das listas diferidas. Engloba trabalho da camada, espera por tradutores, cortes nas filas e envio ao host. O máximo de 637,98 ms não isola o driver. A fence mede do sinal do título até o valor ser atingido. Não somar esses tempos ao Present.
- A espera atrás de COPY aparece em dois dos três picos, mas no primeiro seu máximo é somente 6,61 ms. [`cardzones`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardzones.rs:45) não toma timestamps diretos nas listas COPY. A associação é feita pela espera colocada antes da submissão. A fila de cópia pode depender de mapeamentos de tiles já enfileirados na gráfica. Instrumentar ambas as direções da dependência.
- Ponderando pelo número de quadros, a média dos três blocos foi 32,65 ms de fila gráfica, dos quais 7,48 ms em builds RT e 4,23 ms em posições. Outros 26,09 ms ficaram entre listas, 21,78 ms antes do envio e 3,16 ms atrás de COPY. O pico de 323,80 ms em posições justifica medir residência, barreiras e duração por lote. O timestamp engloba outras esperas ocorridas dentro da zona e não prova uma regressão do formato indexado.
- O [aviso de heapfeed](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:672) de 4,9554 ms aconteceu no intervalo de 39,065 ms, às 20:27:01,607. Em R1 e R2 os avisos foram 2,4819 e 4,2431 ms. [`waited_long`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heapfeed.rs:1592) só avisa uma vez acima do limiar de 2 ms. Medianas das linhas de cópias por quadro nos três blocos críticos foram aproximadamente 173, 195 e 195. No trecho denso estável houve blocos com mais de 1.200 cópias por quadro. O número de cópias sozinho é insuficiente.
- [`drivercache::run`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/drivercache.rs:50) roda em thread IDLE. O primeiro levantamento de R3, [8.516 ms](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:477), terminou às 20:26:13,921, antes da criação da feature. Só ele registrou remoção de uma nova vista do conjunto de trabalho. Os quatro seguintes duraram 7.735, 5.741, 4.272 e 7.175 ms, todos com zero vistas novas. Seus cerca de 24,92 s de execução não interceptaram nenhum dos 65 intervalos sem PSO acima de 100 ms. Em R1 houve uma interseção e em R2 nenhuma. 8.192 MiB mapeados são extensão virtual do cache de driver, sem equivalência com VRAM ou RAM física liberada. Investigar influência indireta apenas em A/B restrito.
- Associando cada fim de Present à leitura DXGI mais próxima, 59 de 65 intervalos sem PSO de R3 caíram com excesso, 30 com excesso ≥1.000 MiB. Esses 30 somaram 6,17 s. A defasagem das amostras chegou a 5,38 s nesse conjunto de 65. Há correlação com pressão, sem medição direta de page faults ou evicções. Às [20:31:02](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1827), entre dois dos blocos críticos, ocorreram 153 intervalos, 30,00 FPS e máximo de 36 ms, também sob pressão. Excesso sozinho não prediz a duração da pausa.

**Alerta de integridade visual.** R3 registrou dois erros de janela de memória de 4 MiB sobreposta a buffers que a GPU possui, nos [frames 4420](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1086) e [8934](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1959). Os pedidos eram de 92 e 1.412 bytes, vindos de [`buffer_copy_watched`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/descriptor/host.rs:2432) e [`buffer_srv`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/descriptor/host.rs:2784). Os intervalos de Present que contêm os avisos foram 31,42 e 24,98 ms. Tratar como risco de leitura incoerente antes de reduzir cópias. Não há prova de artefato visível nem de causa dessas travadas. Ver [`shadow::loose`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/shadow.rs:5220) e [`regions::window_over_taken`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/regions.rs:1595).

## 5. P1 · O que limita os 30 FPS base

### 5.1 Primeiro separar o limite configurado da capacidade de renderizar

**O pedido efetivo foi de 30 FPS.** Todos os 17 registros de intervalo, 5 / 7 / 5 por sessão, marcaram 33,333 ms. [R1](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err:119) · [R2](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1710) · [R3](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:149). `desired_fps=40` é um [campo experimental diferente](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-game/src/settings.rs:646), sem leitor identificado no código. A opção [`frame_rate`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-game/src/settings.rs:338) controla o intervalo solicitado e o passo mínimo do relógio do jogo. Nenhuma das três configurações fixou `LARP_FRAME_RATE`. [`applying`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-hle/src/settings.rs:743) escreve as opções do título. [`set_interval`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/frame.rs:80), [`next_tick`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/frame.rs:138) e [`wait`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/frame.rs:160) convertem o pedido em cadência. Uma janela rápida pode incluir retornos individuais menores que 33,333 ms.

A sequência entre [20:29:49,500](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1527) e [20:30:15,000](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1619) entregou 765 intervalos em 25,499 s, p99 de 33,674 ms. A fila gráfica consumiu 4,21 ms por quadro e as esperas de evento, 30,99 ms. O ritmo está sendo limitado em carga leve. Esses tempos se sobrepõem. Para avaliar margem futura, testar separadamente um pedido oficial de 40 FPS e confirmar 25,000 ms nos logs. Se necessário, repetir a 60 com cerca de 16,667 ms e verificar simulação, física, temporização e áudio. Manter o mesmo limite dos dois lados de qualquer A/B.

### 5.2 Comparação com carga gráfica semelhante

**Seleção reproduzível.** Sem posição do jogador, usei como indicador de carga densa pelo menos 15.000 preenchimentos por quadro em [`tablefill::report`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/tablefill.rs:578) e 1.200 tipos de zona gráfica no bloco. É um filtro de trabalho, não um mapa da cidade. O `draws/frame` ao lado do FPS de console usa o intervalo curto de [`Meter::frame`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:13965), enquanto os vetores de Present e [`cardzones::report`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardzones.rs:872) acumulam blocos maiores. Usei as contagens do bloco inteiro.

| Filtro | R1 | R2 | R3 |
|---|---:|---:|---:|
| Todos os blocos densos · blocos / FPS efetivo / otimista | 37 / 19,26 / 27,46 | 40 / 16,58 / 22,94 | 39 / 18,25 / 24,57 |
| Densos sem espera de PSO · blocos / FPS | 5 / 28,81 | 14 / 24,39 | 11 / 25,66 |
| Densos estáveis e alinhados · blocos / intervalos | 5 / 735 | 10 / 1.329 | 10 / 1.294 |
| **FPS destes blocos estáveis** | **28,81** | **26,04** | **25,42** |
| p50 / p95 / p99 em ms | 33,98 / 49,75 / 58,85 | 36,52 / 60,28 / 68,65 | 38,30 / 61,94 / 71,53 |

Para decompor, também exigi ausência de intervalo >100 ms e diferença ≤1,5 ms entre período médio de Present e soma de fila gráfica com lacunas. Isso removeu um bloco de R3, [linha 1074](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1074), com diferença de 9,26 ms. Variar o limiar de preenchimentos de 13 mil para 18 mil dá 25,95 a 25,15 FPS em R3 e 26,37 a 25,84 em R2. R1 fica sem blocos elegíveis em 18 mil. Esses números são condicionais e não controlam o caminho percorrido.

**Médias ponderadas pelo número de quadros, em ms por quadro**

| Medição | R1 estável | R2 estável | R3 estável | R3 · 20:30:20–45 |
|---|---:|---:|---:|---:|
| Período de Present | 34,71 | 38,40 | 39,34 | **40,42** |
| Fila gráfica instrumentada | 26,66 | 30,79 | 29,17 | **30,87** |
| Lacunas entre listas | 7,92 | 7,49 | 10,09 | **9,44** |
| ↳ `notSent`, antes do envio | 5,88 | 5,43 | 7,56 | **6,98** |
| ↳ Enviada, ainda sem início | 1,27 | 1,28 | 1,69 | 1,60 |
| ↳ Dentro da mesma submissão | 0,77 | 0,78 | 0,84 | 0,86 |
| Parte já incluída nas enviadas atrás de COPY | 1,14 | 1,10 | 1,52 | 1,45 |
| Parte da fila gráfica identificada como upscaler | 0,909 | 0,918 | 0,867 | 0,866 |
| Tempo em ExecuteCommandLists, CPU | 18,83 | 21,14 | 22,65 | 23,12 |
| Esperas de evento do título | 1,97 | 3,32 | 1,16 | 1,01 |

**Blocos usados na decomposição.** Linhas iniciais das séries `samples_us` de R1, 4338, 4419, 4492, 4633 e 4704. De R2, 1063, 1298, 1321, 1344, 1691, 2240, 2263, 2285, 2356 e 2378. De R3, 882, 1123, 1146, 1201, 1481, 1664, 1687, 1709, 1733 e 1756. Os últimos cinco de R3 formam a sequência contínua da tabela.

**Interpretação.** Somar somente fila gráfica e lacunas como aproximação do período. `notSent` é tempo antes da submissão seguinte, sem informação suficiente para separar simulação, gravação, trava, espera de dependência ou ritmo. COPY está dentro da espera após envio. As chamadas de CPU podem correr junto com a GPU. [`between`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardzones.rs:819) usa timestamps de listas já concluídas. Uma espera de 12,32 s no [bloco da linha 2253](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2253) surge como lacuna de 12,30 s no [bloco seguinte](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2284). Por isso não transferi automaticamente picos entre quadros. A fila compute separada marcou 0,00 ms, embora dispatches compute apareçam na gráfica. Isso não elimina trabalho compute.

- A sequência densa de [cinco blocos](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1664) até a [linha 1756](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1756) tem 630 intervalos em 25,46 s, p95 de 63,82 ms e 24,74 FPS. Faltam **7,09 ms por quadro** para 30. Só 1,45 ms estavam atrás de COPY. Até remover hipoteticamente os 6,98 ms inteiros de `notSent` deixaria cerca de 33,44 ms. A prioridade de CPU é adiantar a primeira lista segura e manter a gráfica alimentada. A GPU ainda precisa de folga para ultrapassar 30 com consistência.
- No trecho final de [20:32:04,945](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2146) a [20:33:16,347](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2440), foram 756 intervalos, 10,59 FPS e 20,49 na conta otimista. A fila gráfica média sozinha atingiu 37,51 ms, com 3,42 ms de cópias de posições e 2,70 ms de builds RT. Nos blocos mais caros, o tempo da própria GPU já passa de 33,33 ms. A meta exige atacar também RT, movimentação e residência. No grupo estável, o conjunto de draws terminado pelo pixel `19acd330dacc8f32` consumiu 1,53 ms em média. É uma pista de perfil, não o custo isolado desse shader.
- O delta de cerca de 0,05 ms do marcador de DLSS frente ao XeSS em R2 é pequeno. [O RCAS é gravado após o DLSS](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/dlss.rs:1733) em [zona separada](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/sharpen.rs:539). Seu tempo não apareceu entre os 40 maiores. Zona ausente não significa custo zero, inclusive para posições de RT. O indicador de leitura dos próprios timestamps foi cerca de 0,83 ms nos blocos estáveis de R3 e já está nas lacunas. Medir a sobrecarga da instrumentação em pares separados.
- Em R3 os relatórios de [envio por grupos](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:66) terminados dentro do recorte cobrem 8.352 quadros do contador próprio. Das 53.128 chamadas, 1.049 foram divididas, cerca de 2%. Avanço registrado de 0,13 ms/quadro, sem violações de ordem ou dependências pendentes registradas. Isso mede adiantamento, sem equivalência automática em FPS. Alterar apenas o tamanho desses grupos dificilmente cobrirá o déficit.

## 6. Roteiro de implementação e critérios de decisão

### Preservar na referência

- Pacote privado `3ebf188`, seus três modos de partida, semente, dados de origem e saves isolados. Manter Series X, Full, mesma iluminação e reflexos, FP32, RT e mips. O experimento atual não isola o ganho da candidata contra Vodka.
- [Páginas de descritores, `reserve/flush/reset`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host/table_page.rs:54), aprovação dos seis leitores e fallback de RT, prioridade da demanda e validação dos blobs. Preservar `ends128` como controle para medir qualquer novo alocador. Resultados sintéticos são testes de regressão, não ganhos assegurados de gameplay.
- Sinais de ordenação, dependências entre filas, tempo de vida das listas gravadas, referências em voo, publicação e readback. Descartar desenhos ou dispatches para mascarar pausas invalida o teste.

### P0 · instrumentação e intervenções independentes

| Ordem | Onde atuar | Mudança a investigar e como decidir |
|---|---|---|
| P0.1 · PSOs | [`make::ready`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:378), [`ahead::offer`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:199), [`ahead::run/take`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:349), [`blobs::save_created`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs.rs:156) | Começar pela ligação de chaves da seção 2.4. Medir quantos PSOs caros existiam como descrição antes da rota, quantos estavam em disco, quantos foram devolvidos prontos e quanto tempo faltou aos restantes. Separar compute, gráficos e variantes. |
| P0.2 · seleção por custo | [`make::listed`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:990), [`created::Listed::key`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/created.rs:422), [`ahead::load/merge`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:116), [`stage::prefetch/take/expire`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/blobs/stage.rs:15) | Cruzar custo, primeira demanda e frequência. Usar uma lista limitada por fase, com demanda prioritária, expiração por uso ou pressão e limite de bytes. Comparar admissão antecipada, retenção e leitura em testes distintos. Registrar também custo de boot, RAM e cache produzido sem uso. |
| P0.3 · ocupação física | [`heaps::take`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps.rs:173), [`put_back`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps.rs:273), [`trim_idle_card_spare`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps.rs:322), [`card_pieces`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps.rs:554) | Registrar por heap capacidade, classe, intervalos, maior buraco, idade e fence de saída. `ends128` escolhe o heap mais cheio e aloca tiles e buffers de lados opostos. O único spare precisa ficar vazio por 5 s sob pressão. Reduzir esse prazo sozinho não resolve a cauda observada. Comparar a mesma sequência real em `ends128`, `mixed128` e `ends64`, depois testar segregação por vida útil com uma única reserva ociosa total. |
| P0.4 · geometria e RT | [`pieces::State::room`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pieces.rs:453), [`release`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pieces.rs:498), [`settle`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pieces.rs:338), [`Sparse::span`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/sparse.rs:313), [`release/send`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/sparse.rs:405), [`rt::record_jobs`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt.rs:3377) | Os grandes buffers reservados de geometria usam chunks de 4 MiB. Chunks ociosos esperam 2 s e a conclusão segura da operação de unmap. Medir por classe bytes úteis, alinhamento, última referência e tempo aguardando fence. Testar encaixe em chunks já tocados, granularidade seletiva e retirada por pressão. Manter o endereço virtual e os dados. Medir custo de remapeamento, filas e retenção de scratch. |
| P0.5 · texturas | [`texheap::texture/bytes`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/texheap.rs:133), [`place` no shim](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/d3d12ma/shim.cpp:113), [`Store::trim/drop_oldest`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/mips.rs:1783), [`lower_categories`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pager.rs:203) | Registrar blocos efetivamente liberáveis, alocação por classe, reincidência da mesma textura em 1/5/30 s, bytes transferidos e faltas. Ajustar retenção e posicionamento sem remover mips, forçar descarte global ou repetir redução cega de bloco e orçamento. |
| P0.6 · cópias, alvos e alias | [`shadow::missed/loose`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/shadow.rs:5140), [`let_go_idle`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/shadow.rs:1884), [`placeline::mover`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardmem/placeline.rs:80), [`resource::host_texture`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/resource.rs:2249), [`twin_texture`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/resource.rs:458), [`poolheap::lay_out`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/poolheap.rs:291) | Separar buffers, janelas espelhadas de 4 MiB, cópias GPU e temporários. Comparar intervalos pedidos, cobertos e efetivamente copiados. Corrigir primeiro a sobreposição da seção 4. O mover atual promove cópias aptas para VRAM. Medir a viabilidade da política inversa apenas para leituras frias e seguras, com custo de PCIe e p99. O alias já compartilha memória por páginas comuns. Manter a prova de sobreposição permitida. |

### P1 · caminho crítico depois dos PSOs

1. Em [`queue::execute`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/queue.rs:708), [`thin::submitted`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/list/thin.rs:768), [`submit_cut`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/queue.rs:232), [`sendprep::plan_with/execute`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host/sendprep.rs:337) e [`Host::submit`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:9900), atribuir ID único a frame, lista, grupo e submissão. Marcar fim da gravação, tempo na fila de tradução, promoção, roubo de trabalho, última lista pronta, aquisição de cada trava, espera de flight, primeiro envio e primeiro timestamp da GPU. Priorizar o atraso antes da primeira lista independente. Só depois alterar o agrupamento.
2. Em [`heapfeed::take_all`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heapfeed.rs:1482), [`writers_done`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heapfeed.rs:1569), [`send`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heapfeed.rs:2987), [`Host::heap_send`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:7150), [`copy_send`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:7339), [`behind_copies`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:7406) e [`copies_behind_tiles`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:9562), separar geração dos escritores, ordenação, coalescência, fila de upload, mapeamento e espera pela fence de cada consumidor. Só antecipar cópias com dependências conhecidas. Verificar leituras sobrepostas e ordem de escritas.
3. Em [`rt::record_jobs`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt.rs:3377), [`write_copies/record_positions`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt.rs:4168) e [`cardzones::landed_on`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/cardzones.rs:666), ligar builds, updates, cópias, relocação, barreiras, leitura e residência ao frame original. Registrar picos por lote e tamanho. Medir RT indexado ligado e desligado sem mudar os leitores. Investigar o efeito de pressão com dados de residência e evicções capturados no mesmo relógio. Uma zona longa não basta para afirmar saturação de shader.
4. Só se restar suspeita de manutenção, comparar o padrão de [`drivercache::switch/start`](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/drivercache.rs:12) com o caminho desativado, em sessões privadas futuras. O modo `report` também tem custo próprio de consulta. Não limpar caches globais. Confirmar o limite de FPS pela leitura de volta em cada ensaio.

### P2 · integração e validação longa

Fechar a comparação DLSS/XeSS, o ganho contra a base instrumentada, o teste com limite de 40/60 e só depois reintroduzir XeSS-FG 2×. Medir frames produzidos pelo título separadamente dos exibidos, latência, pacing, crashes, crescimento após várias voltas e orçamento de VRAM com FG. Manter a candidata privada até confirmar estabilidade e paridade visual.

## 7. A/B para a próxima etapa · proposta, sem execução nesta auditoria

### 7.1 Como eliminar a vantagem do segundo braço

1. **Fixar o controle.** Registrar build, driver, GPU, perfil, configurações efetivas, save, rota e horário/clima do título, ponto de câmera e entrada. Comparar uma alteração por vez contra `3ebf188`. Para comparar com a Vodka, usar o mesmo medidor e verificar a compatibilidade dos leitores e patches. Não misturar troca de runtime e upscaler.
2. **Separar três perguntas.** Para novos PSOs, usar um estado parcial anterior à rota, por exemplo a origem privada preservada da Vodka, verificando nomes e conteúdo. Para capacidade em regime aquecido, partir de uma mesma referência pós-treinamento com cobertura verificada. Para generalização, reservar uma rota que não entrou na seleção de chaves. As três partidas deste guia são dados de investigação. Se forem usadas no treinamento, não servem como validação independente.
3. **Estado idêntico por passagem.** Quando autorizado, criar cópias privadas independentes de uma imagem congelada e conferida por hashes. Incluir blobs, shaders traduzidos, listas de criação, histórico de primeiro uso, variantes quad, semente, dados do SDK quando isoláveis e o mesmo save. Verificar início e fim por nome, tamanho e hash. Não usar links físicos, junções ou escrita compartilhada. O inventário de R2 sozinho não recria os bytes das listas mutáveis nem o estado do driver. Nunca usar o resultado de A diretamente como entrada de B.
4. **Controlar o que não é clonável.** Processos novos, uma condição por vez, mesma máquina em repouso, ordem AB/BA alternada e balanceada. Repetir ao menos quatro pares por contraste como triagem, metade em cada ordem, ampliando se a dispersão ou efeito de ordem for comparável ao ganho. Não limpar DXCache/DirectX nem alterar perfis. Estado global do driver e cache do sistema podem sobreviver. Reportar resultados por ordem e fase, sem alegar cache frio total.
5. **Marcar fases.** Separar boot, primeiro mundo, travessia densa de pelo menos 120 s, transição que eleva geometria e RT, retorno à rota, repetição aquecida e encerramento. Registrar tempo escolhido pelo usuário e pausas de sistema, sem apagar os travamentos da avaliação. Fixar o tempo entre entrada e início da rota, pois a janela atual depende do relógio. Confirmar mesma resolução interna, FG, RR, texturas, iluminação, reflexos, RT, nitidez e intervalo. Identificar o modo RCAS e testar a pilha de imagem completa antes de isolar somente o custo do SDK.

### 7.2 Matriz curta e condições de avanço

| Experimento | Única variável | Evidência necessária |
|---|---|---|
| A/A | Nenhuma. Duas cópias iguais. | Medir dispersão, efeito de ordem e sobrecarga de `LARP_CARD_TIMES` em pares próprios. Verificar os intervalos crus antes de usar p99. |
| PSO | Política atual versus seleção por custo. Depois retenção e pré-leitura separadamente. | Tempo até mundo jogável e rota somados e separados, segundos de PSO/min, contagem ≥1 s por chave, acerto pronto antes do uso, descartes úteis e inúteis, memória e CPU. Exigir menos tempo total perdido, sem deslocar toda a espera para o boot. |
| VRAM | Uma alteração de heap, geometria, textura ou cópia por vez. | Mesma rota e qualidade. Exigir queda física em DXGI no pico e após retorno, com evidência dos blocos liberados. Comparar p95/p99, páginas remapeadas, uploads e incidência de recriação. Rejeitar economia apenas virtual ou migração que piore a experiência. |
| RT e CPU | `LARP_RT_INDEXED`, `LARP_TABLE_PAGES` e `LARP_CARD_HEAPS` isoladamente. | Validar cada braço e depois a combinação. Comparar gravação, leitura, fences, trabalho antes do envio, imagem e equivalência de dados. |
| Reconstrução | XeSS 2/3 versus DLSS K 2/3 no mesmo runtime | Medir custo de reconstrução e nitidez juntos e separados, DXGI em marcos iguais, resíduo, qualidade em movimento e estabilidade. |
| Limite e duração | 30 → 40 ou 60, depois FG em rodada distinta | Verificar pedido de 25 ou 16,667 ms. Exigir capacidade em rota densa, não apenas no menu. Repetir por pelo menos 30 min no finalista e inspecionar as últimas voltas. |

**Critérios propostos para uma candidata jogável.** Em rota densa aquecida, buscar zero pausas >1 s por PSO conhecido, repetir no percurso reservado e publicar também as falhas. Medir todas as pausas >100 ms com e sem PSO por minuto e tempo acumulado. Exigir avanço pareado acima da dispersão do A/A, sem piora consistente de p95/p99, perda de geometria, atraso de mip, alteração de reflexos, cabelo, sombras ou transparências. Publicar diferenças por par, mediana, pior repetição e efeito da ordem. Incluir encerramentos problemáticos. Para declarar >30 sustentados, requerer >30 FPS efetivos em cada janela móvel de 60 s do trecho denso com limite confirmado acima de 30, FG desligado e pausas incluídas. Para VRAM, conferir uso abaixo do orçamento ao longo da rota e, como meta de folga, abaixo de `Figures::target`. Se a telemetria continuar esparsa, declarar apenas os máximos observados.

**Testes offline existentes a reaproveitar em outra etapa.** [Catálogo e replay de PSO](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/replay.rs:43), [sequências de heap](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/heaps/replay.rs:86), [posições](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt/gpu_test.rs:498), [residência](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt/residency.rs:9) e [combinação](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/rt/composed.rs:216). Expandir a cobertura para entrada tardia no mundo, previsão errada, slot cheio, pressão de memória, demanda durante compilação, blob recusado, fila de escrita cheia, relocação e cancelamento de lista. A prova de desempenho em jogo continua separada desses testes.

## 8. Conferência e rastreabilidade

Todos os caminhos de código apontam à árvore local [sant/runtime](S:/Sant-VI-dev/runtime-20261211/src) no commit da candidata. As linhas citadas nos registros usam a ordem original dos arquivos. Para retornar a esta medição mesmo depois de novas partidas, conservar os três diretórios originais, o [inventário pré-R3](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/inventario-cache.json) e a identidade das capturas abaixo. O cache privado ativo poderá evoluir. Este documento não contém uma cópia dele.

| Item | SHA-256 |
|---|---|
| [Executável](C:/Sant-VI-dev/runtime-20261211/candidata/bin/vodka.exe) | `BCB9D90FD6D254D0CA1E802DF93D7E76CB5C63E5D76A43B6BD5114D98EEBAD5E` |
| [R1 · play.err](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.err) | `3F3F983A3B32F023AE5825193D2649712CA8BB07967E93046B855C4C5F5C0341` |
| [R2 · play.err](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err) | `C994D731C1EF94CB8F97D8EE3F116F39C7D482FD23002EE3AF5A3BB3A6F9DFA3` |
| [R3 · play.err](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err) | `68F441BA9592D3C9CFC7300C97C913974C3F59ABE2D051178E5FA35D2DC6A9D9` |
| [R3 · play.log](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.log) | `148E4FE8DD0A9ED8E6C02E29CC4F17C9489B4C982F3DFA895F81A84E8ED794E5` |
| [R3 · configuração](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/config.json) | `A552F50CB442E64F6B59871678A3ADEDE8A59382C545860A01FE47CA0587D0B6` |
| [Inventário pré-R3](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/inventario-cache.json) | `A3FD54316059F379D2DE213DF368636ADF78695C3D1A0ED06EC8110CAE0E102B` |
| [Histórico pós-R3](C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines/first-use-v1.txt) | `05A97AE77D997D15425691C86E071E5EE40816C138B4EA5D888904FB3DAE5AC9` |

Para os 3.529 blobs pós-R3, a impressão SHA-256 dos metadados foi `59a84566388897637a99a3c1bdf952ddd67ce82a1a8b650085dcece3048cb825`. Ordenação lexical pelo nome hexadecimal completo em minúsculas, seguido de espaço, mtime Unix em microssegundos inteiros e LF por linha, ASCII. Os seis hashes das duas primeiras sessões foram conferidos contra o [registro original](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/fontes.csv). A análise adicional foi feita em memória. O único artefato novo desta auditoria é este guia.

## 9. Referência de correlação · criações gráficas longas de R3

Os 14 eventos `graphics_depth` com `made_here=true` e pelo menos 1 s no recorte principal completam os nove compute da seção 2.2 incluídos no mesmo recorte. O ID de frame é lido no início da espera. Threads diferentes podem terminá-la em outra ordem. Estes nomes identificam arquivos candidatos para investigação e não devem ser injetados na lista de primeiro uso.

| Frame | Fim local | ms | Δ µs | Nome novo no cache |
|---|---|---:|---:|---|
| [2638](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:699) | 20:27:06,923 | 1.925 | +280 | `1302ce1ccace5a707dedeadefd895598` |
| [3004](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:790) | 20:27:22,892 | 1.017 | +411 | `48ce97a3a77a2b07a9b797682aa075f5` |
| [5736](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1336) | 20:29:11,696 | 1.041 | +698 | `0ccc44350c1324448ecb658123e9de3a` |
| [5735](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1339) | 20:29:13,536 | 2.901 | +680 | `eba416287322ebfbd47a037b7f89c3b6` |
| [5836](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1369) | 20:29:19,629 | 1.661 | +426 | `ba322be6c44afdfa03bf65da1a861db6` |
| [5837](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1371) | 20:29:21,065 | 1.434 | +1.176 | `c16d28f0deeca9514e2bd2a1d2596c85` |
| [5842](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1391) | 20:29:24,531 | 1.118 | +309 | `cdd824e41f7ad1fddec51fd46ea16e02` |
| [5932](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1425) | 20:29:32,977 | 1.665 | +230 | `2d2cb72677b84bc3c0225c4cc9a59854` |
| [9062](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:1984) | 20:31:38,304 | 1.138 | +433 | `6aa6c15841aaea507631df3385816506` |
| [9328](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2052) | 20:31:50,711 | 1.390 | +784 | `3dcaa3b73990e1fed440d4b9521aa568` |
| [9767](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2131) | 20:32:07,621 | 1.016 | +368 | `3829912399bb4c3f81f6f53040f53b60` |
| [9767](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2134) | 20:32:08,027 | 1.334 | +402 | `c899875a0a94e1d322971487b78c1783` |
| [9975](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2197) | 20:32:20,594 | 1.380 | +368 | `f189465b18b5c94e00811415ec8816e9` |
| [10254](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-202456-485/play.err:2341) | 20:32:54,466 | 1.651 | +351 | `f286bec59e3ca611f69d927ab632a748` |
