# Vodka · janelas densas no SSD, HDD e longrun · 10/12/2026

O maior contraste entre as duas capturas B-sonda apareceu antes da carga densa. O marco de liberação de input ocorreu aos **58,62 s no SSD** e aos **1.240,98 s no HDD**, desde a primeira linha de cada stderr. Em carga densa, a mediana dos resumos favoreceu o SSD (**16,1 contra 12,2 FPS**), mas os intervalos de present por segundo de parede ficaram próximos (**13,10 contra 13,01**). O SSD registrou mais draws/frame e o maior hitch denso. Cenas, estado das caches e duração das sessões diferiram. As capturas permitem descrever essas diferenças, sem estimar o efeito isolado da unidade de armazenamento.

## Perfis e método

- **B-sonda SSD e HDD, diagnóstico.** Os manifests registram o mesmo SHA-256 para o binário e para o título, Series X, streaming 2800, 1920×1080, DLSS preset M, FG e RR desligados, espera de pipelines e as três sondas. O stderr rejeita LARP_UPSCALER_SCALE=quality nas duas capturas. Quality consta no settings.ini lido. Binário, dados/cache e dependências do braço usam C: ou S:. O executável e os dados do título apontam para a mesma raiz em C:.
- **Longrun, fork vodka-0.4.15 pelo lançador.** Mesmo build do título no stdout, 1920×1080, DLSS Quality/preset K e FG DLSS 2× no início, confirmado no stderr. A espera de pipelines também está ligada. O nome da sessão e o identificador dev não identificam o SHA do binário. Cardzones, framewaits e snapshots de memória com as cinco classes estão ausentes. FPS é o resumo do host, sem contagem externa de quadros exibidos com FG.

Uma janela é densa se o resumo do host registra **≥6.000 draws/frame**. A seleção inclui janelas lentas e o último resumo SSD, emitido após a solicitação de fechamento. O corte aproxima carga gráfica densa em cenas diferentes. A janela fica entre timestamps de resumos consecutivos do host, com a primeira começando na primeira linha do stderr. Present, cardzones e framewaits são pareados pelo timestamp mais próximo dentro de 50 ms, com uso único de cada linha. Médias por frame pesam pelo número de frames da própria série. Intervalos/s divide os intervalos de present reportados pelo tempo de parede das janelas. A mediana de FPS dá peso igual a cada resumo.

## Janelas densas, FPS e hitches

| Métrica | SSD | HDD | Longrun |
| --- | ---: | ---: | ---: |
| Duração entre primeira e última linha, s | 384,80 | 1.378,87 | 6.448,15 |
| Resumos densos / todos | 18/68 | 13/257 | 413/1.260 |
| Intervalos de present densos / todos | 1.354/8.589 | 949/37.517 | 48.635/173.092 |
| Tempo de parede denso, s | 103,39 | 72,96 | 2.114,35 |
| Draws/frame ponderados | 9.085 | 7.824 | 8.152 |
| Draws/frame, mín.–máx. dos resumos densos | 6.250–12.815 | 6.172–12.528 | 6.004–15.381 |
| FPS, mediana dos resumos densos | 16,1 | 12,2 | 22,8 |
| FPS, mín.–máx. dos resumos densos | 0,9–22,4 | 1,6–24,6 | 8,6–30,5 |
| Intervalos/s no tempo de parede denso | 13,10 | 13,01 | 23,00 |
| Mediana dos p95 por janela densa, ms | 84,25 | 108,40 | 55,20 |
| Janelas densas com ≥1 intervalo ≥100 / ≥250 / ≥1.000 ms | 18 / 17 / 6 | 12 / 11 / 7 | 78 / 11 / 0 |
| Maior intervalo denso, ms | 9.946,2 | 3.086,2 | 735,8 |
| Maior intervalo em toda a sessão, ms | 17.424,6 | 36.284,8 | 6.103,4 |

Os p95 são quantis dos resumos originais. Os contadores de hitch medem janelas que atingiram o limiar, pois os tempos individuais de present não foram gravados. Os máximos globais caíram em janelas com 648, 698 e 5.179 draws/frame. O HDD registrou watchdog de 20 s sem início de frame, no frame 36.452 (linha 5.115), na janela do hiato de 36,28 s. O máximo denso do SSD ocorreu às 18:04:04,808 UTC (linha 1.251). A mesma janela registrou um gap de 9,797 s em submissão ainda por enviar e stalls de PSO. As medições coincidem dentro da janela e não atribuem todo o hitch a um PSO.

Com corte em 5.000 draws/frame, as medianas foram 16,6 / 11,35 / 23,7 FPS (21 / 14 / 535 janelas). A 8.000, foram 16,6 / 10,5 / 20,9 FPS (15 / 5 / 218 janelas). Nos cinco primeiros resumos densos, foram 3,9 / 10,5 / 21,7 FPS (207 / 234 / 555 intervalos).

| Bloco de janelas densas consecutivas, UTC | Janelas / intervalos | Mediana FPS | Maior intervalo, ms |
| --- | ---: | ---: | ---: |
| SSD 18:03:42,647–18:04:04,808 | 3 / 116 | 3,9 | 9.946,2 |
| SSD 18:05:16,108–18:05:27,172 | 2 / 91 | 6,7 | 3.177,8 |
| SSD 18:05:32,517–18:05:48,478 | 3 / 321 | 21,4 | 1.179,4 |
| SSD 18:05:53,605–18:06:37,014 | 8 / 615 | 15,5 | 1.132,5 |
| SSD 18:06:47,358–18:06:58,157 | 2 / 211 | 19,15 | 405,5 |
| HDD 16:14:43,614–16:15:37,992 | 10 / 782 | 17,45 | 2.976,7 |
| HDD 16:15:49,329–16:16:07,906 | 3 / 167 | 4,7 | 3.086,2 |

O extrator lista também os 85 blocos densos do longrun.

## Cardzones e CPU em janelas densas

Cardzones e framewaits cobrem 18/18 janelas e 1.354 frames no SSD, 13/13 e 949 no HDD. A fila compute separada registrou 0,00 ms/frame nos dois. Os dispatches compute do ranking ocorreram na fila gráfica. O log reportou 0,0 marcas perdidas por frame.

| Métrica ponderada | SSD | HDD | Longrun |
| --- | ---: | ---: | ---: |
| Cardzones, fila gráfica, ms/frame | 31,13 | 28,53 | — |
| Entre listas, ms/frame | 44,23 | 48,23 | — |
| Submissão ainda por enviar, ms/frame | 41,79 | 45,52 | — |
| Enviada à espera de início, ms/frame | 1,72 | 1,92 | — |
| Destas, atrás de espera pela fila de cópia, ms/frame | 0,96 | 1,10 | — |
| CPU prep do host, ms/frame | 16,09 | 12,75 | 13,60 |
| Dentro de ExecuteCommandLists, ms/frame | 16,43 | 14,70 | — |
| Dentro de present, ms/frame | 2,60 | 1,98 | — |
| Espera bloqueante por evento de frame, ms/frame | 0,00 | 0,00 | — |
| Fence, média por sinal / máximo, ms | 10,46 / 42,06 | 9,18 / 165,74 | — |
| Sleep do título somado entre threads, ms/frame | 292,42 | 300,87 | — |

Submissões ainda por enviar representam cerca de 94% do tempo entre listas nas duas sessões. A espera atrás da fila de cópia representa cerca de 2%. O padrão é compatível com atraso na produção de submissões no host. A sonda deixa a origem desses gaps em aberto. CPU prep, chamadas, fence e gaps têm escopos que podem coincidir. Os Sleep ocorrem em paralelo. Os três maiores sites SSD foram +0x3da3da9 (75,81), +0x2215b0b (75,36) e +0x25a595c (60,33 ms/frame). No HDD foram +0x2215b0b (76,95), +0x3da3da9 (76,33) e +0x25a595c (66,53).

Ranking do trabalho medido, excluídos os gaps. Para cada zona, a soma da média impressa vezes os frames de cada janela é dividida pelo total de frames Cardzones. As listas originais são truncadas. Onde uma zona fica fora da lista, sua contribuição fica desconhecida. Cobertura parcial indica um piso observado e a ordem pode mudar com cobertura integral.

| # | SSD, zona | ms/frame · frames visíveis | HDD, zona | ms/frame · frames visíveis |
| ---: | --- | ---: | --- | ---: |
| 1 | DLSS upscale | 1,514 · 1.354 | DLSS upscale | 1,506 · 949 |
| 2 | Draw mesh adc5c689b0552cc2 + pixel 64ea0f3428db6a24 | 0,831 · 1.143 | Compute 87df99711607dd60 | 1,097 · 949 |
| 3 | Draw mesh 0a2ea81ca59d6510 + pixel 19acd330dacc8f32 | 0,782 · 1.140 | Uploads em objetos de textura | 0,983 · 949 |
| 4 | Draw mesh df4b2c7798c14c90 + pixel d9fcb8a4425fc59b | 0,752 · 1.143 | Draw mesh adc5c689b0552cc2 + pixel 64ea0f3428db6a24 | 0,482 · 949 |
| 5 | Construção de estruturas RT | 0,742 · 1.354 | Draw mesh 89a622617919c92a + pixel 6539386abadf88c7 | 0,461 · 949 |

Por shader do último estágio, o SSD tem 19acd330dacc8f32 em 1,133 ms/frame (1.354 frames visíveis), 64ea0f3428db6a24 em 0,831 (1.143) e d9fcb8a4425fc59b em 0,761 (1.244). No HDD, os três primeiros são 64ea0f3428db6a24 em 0,482, 6539386abadf88c7 em 0,461 e d9fcb8a4425fc59b em 0,460, todos nos 949 frames. Essa agregação reapresenta os mesmos draws por shader final.

## Texheap e memória no mesmo snapshot

Cada leitura abaixo é a de maior uso local entre os snapshots completos em janelas densas. A linha hostmem e as cinco linhas texheap seguintes são da mesma emissão, a menos de 100 ms. Houve 10 snapshots densos de 34 completos no SSD e 7 de 129 no HDD. Uso e orçamento local e nonlocal vêm da mesma linha, nas unidades impressas como MB. As colunas dos pools usam bytes convertidos em MiB e mostram reserva / alocado / maior faixa livre. Uso local inclui recursos fora desses pools.

| Snapshot UTC · linha hostmem | Local usado / orçamento | Nonlocal usado / orçamento |
| --- | ---: | ---: |
| SSD 18:06:10,024 · 1.830 | 6.590 / 6.994 | 1.160 / 15.444 |
| HDD 16:15:04,257 · 5.469 | 6.521 / 7.028 | 1.025 / 15.444 |

| Classe | SSD, MiB · blocos / alocações | HDD, MiB · blocos / alocações |
| --- | ---: | ---: |
| small_4k | 416 / 342,70 / 2,59 · 52 / 32.046 | 424 / 378,26 / 7,42 · 53 / 32.101 |
| medium | 592 / 403,50 / 14,56 · 37 / 1.134 | 688 / 556,19 / 11,88 · 43 / 1.668 |
| large | 384 / 263,69 / 8,19 · 24 / 158 | 592 / 413,31 / 16,00 · 37 / 238 |
| extra_large | 128 / 66,12 / 26,62 · 4 / 12 | 224 / 125,25 / 32,00 · 7 / 23 |
| rt_ds | 0 / 0 / 0 · 0 / 0 | 0 / 0 / 0 · 0 / 0 |
| Total reserva / alocado | 1.520 / 1.076,01 | 1.928 / 1.473,01 |

No último snapshot denso, o SSD às 18:06:51,651 UTC reportou 6.468/6.998 local e 1.161/15.444 nonlocal, com 1.344/935,82 MiB reservados/alocados. O HDD às 16:16:07,906 UTC reportou 6.455/7.025 local e 1.156/15.444 nonlocal, com 1.624/1.409,68 MiB. Os dois snapshots do SSD deixam 404 e 530 MB de margem frente ao orçamento local da mesma leitura. Nonlocal informa uso de memória compartilhada com a GPU, sem medir paginação ou tráfego.

## PSO, boot, input e cache

Cada linha de stall em draw/dispatch é um registro, inclusive quando vários compartilham o frame. Os mínimos observados foram 50, 50 e 51 ms. A união estima cada início subtraindo o ms registrado do timestamp de emissão, usado como fim da espera. Sobreposições são fundidas e, para a cobertura densa, recortadas às janelas selecionadas. O hold das fases de render é unido aos stalls pelo mesmo método, a partir de seu contador explícito. A união cobre tempo de parede dos registros. O marco de liberação de input não fornece duração explícita e fica fora da união.

| PSO | SSD | HDD | Longrun |
| --- | ---: | ---: | ---: |
| Stalls registrados · frames distintos | 592 · 117 | 927 · 86 | 8 · 7 |
| Registros com made_here=true | 562 | 892 | 5 |
| Maior stall, ms · frame | 2.243 · 4.747 | 2.873 · 81 | 3.875 · 58.069 |
| Soma bruta dos stalls, s | 140,773 | 216,427 | 7,141 |
| União dos stalls, s | 57,352 | 87,675 | 4,771 |
| Hold das fases de render, s | 0,000 | 1.028,858 | 901,419 |
| União dos stalls e do hold de render, s | 57,352 | 1.116,533 | 906,190 |
| Stalls que intersectam janelas densas · máximo, ms | 246 · 1.190 | 220 · 2.366 | 3 · 91 |
| União recortada às janelas densas, s | 39,271 | 31,058 | 0,198 |
| Tempo denso coberto pela união | 37,98% | 42,57% | 0,0094% |

Dois stalls de 2.370 e 3.875 ms no frame 58.069 do longrun quase coincidem. No SSD, 313 registros intersectaram a janela do maior hitch global. No HDD, 622. Um evento pode atravessar dois resumos, mas o tempo coincidente só conta uma vez na união.

| Marco, segundos desde a primeira linha do stderr | SSD | HDD | Longrun |
| --- | ---: | ---: | ---: |
| DS4 USB conectado | 10,77 | 18,28 | 7,10 |
| Primeiro resumo de FPS/present | 16,77 | 24,65 | 12,77 |
| Catálogo anterior enfileirado | 14,55 | 26,55 | 9,86 |
| Liberação de input do título | 58,62 | 1.240,98 | 958,51 |
| Fases de render concluídas | 165,33 | 1.236,75 | 1.938,74 |
| Primeiro efeito emitido para controle | 169,16 | 180,08 | 1.009,26 |
| Primeiro resumo denso | 194,82 | 1.291,76 | 1.957,34 |

O HDD registra saída para os motores antes do marco de liberação de input. O longrun registra abertura do mapa aos 2.393,84 s. As capturas não oferecem timestamp do primeiro botão físico aceito, da primeira imagem interativa ou medição de latência de entrada. A liberação interna de input foi cerca de 21,2 vezes mais tarde no HDD.

| Contador observável | SSD | HDD | Longrun |
| --- | ---: | ---: | ---: |
| Entradas no índice DirectStorage ao abrir · MB | 19.639 · 2.549 | 19.638 · 2.549 | 0 · 0 |
| PSOs listados/enfileirados do catálogo anterior | 83.777 / 83.777 | 83.776 / 83.776 | 60.619 / 60.619 |
| Variantes de máscara reportadas | 13.733 | 13.733 | 0 |
| PSOs made no marco de input | 97.512 | 97.516 | 60.622 |
| Fila no início do hold de render | 0 | 39.303 | 22.635 |

O campo made é o contador emitido no marco da fila. Made_here identifica onde foi feito o trabalho de um stall. Os logs não trazem hit/miss do cache de PSO em runtime, total de chamadas de criação desduplicadas ou hit/miss do DirectStorage. As entradas iniciais dão o tamanho do índice. Os contadores disponíveis não permitem calcular taxa de hit nem atribuir o tempo poupado ao cache da unidade.

## Reprodução

Execute extrair-ssd.py com Python 3.11 ou posterior. Por padrão ele lê os três caminhos originais e escreve JSON na saída padrão. Use --help para caminhos alternativos, --draws para mudar a seleção e --full para listar cada janela, stall e snapshot completo. A análise foi offline, sem jogo ou build.

[Script](S:/Sant-VI-dev/vodka-20261210/evidencias/vereda-20261210/extrair-ssd.py) · [stderr SSD](C:/Sant-VI-dev/vodka-20261210/capturas/20261210-150033-142-B-sonda-diagnostico/play.err) · [stderr HDD](S:/Sant-VI-dev/vodka-20261210/evidencias/partidas/20261210-125316-943-B-sonda-diagnostico/play.err) · [stderr longrun](C:/Users/joaop/Projetos/Lancador/atividade/nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err)
