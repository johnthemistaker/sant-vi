# Sant-VI | Fechamento dos PSOs

A auditoria confirmou a árvore limpa em `8edf6cd`, a equivalência da parte de produção com o ensaio `654bc4e`, os 190 arquivos e a release `7d716ea01102a3b0c18fbb2cbc139498084e10a175eb3c47a3edba1613ae5329`. Ver [relatório](RELATORIO.md), [auditoria](evidence/verified.json) e [reprodução](reproduce.ps1).

[M] 68 pares independentes de execução sintética, 5.632 comandos por braço. Diferenças B menos A e percentuais sobre A calculados sem arredondamento prévio. Medianas por processo, exceto os percentis agrupados e o máximo de todos os pedidos. CPU acumulada inclui outras threads. DXGI usa o maior de quatro instantâneos por processo. A leitura isolada usa a própria candidata com a opção desligada e ligada.

## Bytecode pronto (8 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 1688,983 | 850,019 | -838,964 | -49,67% |
| Até envio, ms | 1812,580 | 976,620 | -835,960 | -46,12% |
| Até fence, ms | 1815,722 | 979,597 | -836,125 | -46,05% |
| Até flush, ms | 1815,754 | 981,311 | -834,443 | -45,96% |
| p95 agrupado, ms | 33,878 | 27,958 | -5,920 | -17,47% |
| p99 agrupado, ms | 77,481 | 37,068 | -40,413 | -52,16% |
| Pior pedido, ms | 85,386 | 118,823 | +33,437 | +39,16% |
| Inicialização, ms | 247,025 | 284,430 | +37,405 | +15,14% |
| Registro, ms | 0,082 | 2,599 | +2,518 | +3088,96% |
| CPU, ms | 2718,750 | 2531,250 | -187,500 | -6,90% |
| Processo, ms | 2269,092 | 1497,259 | -771,834 | -34,02% |
| Criações | 64,000 | 66,000 | +2,000 | +3,12% |
| Driver, ms | 1671,401 | 1560,939 | -110,462 | -6,61% |
| FXC, ms | 0,000 | 0,000 | +0,000 | — |
| Commit, MiB | 194,482 | 206,609 | +12,127 | +6,24% |
| Working set, MiB | 138,096 | 134,512 | -3,584 | -2,60% |
| DXGI local, MiB | 13,594 | 13,531 | -0,062 | -0,46% |
| DXGI não local, MiB | 26,109 | 26,109 | +0,000 | +0,00% |
| Blobs, MiB | 0,827 | 0,853 | +0,026 | +3,12% |

## FXC e PSO (8 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 2427,392 | 778,124 | -1649,268 | -67,94% |
| Até envio, ms | 3179,925 | 1532,184 | -1647,741 | -51,82% |
| Até fence, ms | 3182,344 | 1534,872 | -1647,472 | -51,77% |
| Até flush, ms | 3182,374 | 1536,468 | -1645,906 | -51,72% |
| p95 agrupado, ms | 64,068 | 57,313 | -6,755 | -10,54% |
| p99 agrupado, ms | 91,630 | 68,966 | -22,664 | -24,73% |
| Pior pedido, ms | 106,635 | 74,800 | -31,835 | -29,85% |
| Inicialização, ms | 236,116 | 245,842 | +9,726 | +4,12% |
| Registro, ms | 0,080 | 2,333 | +2,252 | +2815,62% |
| CPU, ms | 3226,562 | 3203,125 | -23,438 | -0,73% |
| Processo, ms | 3529,735 | 1882,796 | -1646,940 | -46,66% |
| Criações | 48,000 | 50,000 | +2,000 | +4,17% |
| Driver, ms | 949,403 | 1015,003 | +65,600 | +6,91% |
| FXC, ms | 1464,394 | 1427,033 | -37,361 | -2,55% |
| Commit, MiB | 185,432 | 200,051 | +14,619 | +7,88% |
| Working set, MiB | 129,160 | 127,330 | -1,830 | -1,42% |
| DXGI local, MiB | 13,344 | 13,281 | -0,062 | -0,47% |
| DXGI não local, MiB | 25,859 | 25,734 | -0,125 | -0,48% |
| Blobs, MiB | 0,559 | 0,582 | +0,023 | +4,17% |

## Com blobs (8 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 187,829 | 22,558 | -165,271 | -87,99% |
| Até envio, ms | 310,615 | 147,223 | -163,392 | -52,60% |
| Até fence, ms | 313,684 | 150,470 | -163,215 | -52,03% |
| Até flush, ms | 313,719 | 152,332 | -161,387 | -51,44% |
| p95 agrupado, ms | 3,870 | 0,494 | -3,376 | -87,24% |
| p99 agrupado, ms | 13,718 | 0,963 | -12,755 | -92,98% |
| Pior pedido, ms | 479,513 | 378,727 | -100,786 | -21,02% |
| Inicialização, ms | 312,796 | 521,265 | +208,469 | +66,65% |
| Registro, ms | 0,101 | 2,447 | +2,346 | +2323,27% |
| CPU, ms | 367,188 | 351,562 | -15,625 | -4,26% |
| Processo, ms | 919,116 | 873,889 | -45,227 | -4,92% |
| Criações | 64,000 | 64,000 | +0,000 | +0,00% |
| Driver, ms | 26,922 | 20,983 | -5,939 | -22,06% |
| FXC, ms | 0,000 | 0,000 | +0,000 | — |
| Commit, MiB | 172,635 | 170,801 | -1,834 | -1,06% |
| Working set, MiB | 91,342 | 92,016 | +0,674 | +0,74% |
| DXGI local, MiB | 13,594 | 13,594 | +0,000 | +0,00% |
| DXGI não local, MiB | 26,109 | 26,109 | +0,000 | +0,00% |
| Blobs, MiB | 0,827 | 0,827 | +0,000 | +0,00% |

## Só leitura, off → on (8 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 185,040 | 37,500 | -147,540 | -79,73% |
| Até envio, ms | 309,923 | 162,871 | -147,052 | -47,45% |
| Até fence, ms | 312,815 | 166,216 | -146,599 | -46,86% |
| Até flush, ms | 314,216 | 168,190 | -146,025 | -46,47% |
| p95 agrupado, ms | 3,543 | 0,784 | -2,759 | -77,87% |
| p99 agrupado, ms | 13,341 | 3,224 | -10,117 | -75,83% |
| Pior pedido, ms | 470,984 | 386,253 | -84,731 | -17,99% |
| Inicialização, ms | 237,065 | 246,404 | +9,339 | +3,94% |
| Registro, ms | 2,345 | 2,486 | +0,141 | +6,01% |
| CPU, ms | 335,938 | 343,750 | +7,812 | +2,33% |
| Processo, ms | 719,287 | 515,875 | -203,412 | -28,28% |
| Criações | 64,000 | 64,000 | +0,000 | +0,00% |
| Driver, ms | 25,154 | 22,078 | -3,076 | -12,23% |
| FXC, ms | 0,000 | 0,000 | +0,000 | — |
| Commit, MiB | 169,992 | 171,680 | +1,688 | +0,99% |
| Working set, MiB | 91,555 | 92,766 | +1,211 | +1,32% |
| DXGI local, MiB | 13,594 | 13,594 | +0,000 | +0,00% |
| DXGI não local, MiB | 26,109 | 26,109 | +0,000 | +0,00% |
| Blobs, MiB | 0,827 | 0,827 | +0,000 | +0,00% |

## Todos previstos (4 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 1395,281 | 0,128 | -1395,153 | -99,99% |
| Até envio, ms | 2197,068 | 803,499 | -1393,569 | -63,43% |
| Até fence, ms | 2199,387 | 805,771 | -1393,616 | -63,36% |
| Até flush, ms | 2199,421 | 807,902 | -1391,519 | -63,27% |
| p95 agrupado, ms | 58,018 | 0,016 | -58,002 | -99,97% |
| p99 agrupado, ms | 85,634 | 0,040 | -85,594 | -99,95% |
| Pior pedido, ms | 95,888 | 0,044 | -95,844 | -99,95% |
| Inicialização, ms | 234,728 | 241,559 | +6,830 | +2,91% |
| Registro, ms | 0,066 | 2,357 | +2,292 | +3498,47% |
| CPU, ms | 2015,625 | 1929,688 | -85,938 | -4,26% |
| Processo, ms | 2564,181 | 1155,452 | -1408,728 | -54,94% |
| Criações | 32,000 | 32,000 | +0,000 | +0,00% |
| Driver, ms | 605,808 | 609,283 | +3,475 | +0,57% |
| FXC, ms | 778,277 | 746,191 | -32,086 | -4,12% |
| Commit, MiB | 183,309 | 193,822 | +10,514 | +5,74% |
| Working set, MiB | 128,973 | 124,641 | -4,332 | -3,36% |
| DXGI local, MiB | 13,156 | 13,094 | -0,062 | -0,48% |
| DXGI não local, MiB | 25,609 | 25,609 | +0,000 | +0,00% |
| Blobs, MiB | 0,331 | 0,331 | +0,000 | +0,00% |

## Sem folga, inicial (4 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 921,313 | 927,302 | +5,988 | +0,65% |
| Até envio, ms | 922,458 | 930,688 | +8,230 | +0,89% |
| Até fence, ms | 924,676 | 932,777 | +8,101 | +0,88% |
| Até flush, ms | 924,707 | 934,268 | +9,561 | +1,03% |
| p95 agrupado, ms | 47,119 | 50,553 | +3,434 | +7,29% |
| p99 agrupado, ms | 80,285 | 58,136 | -22,149 | -27,59% |
| Pior pedido, ms | 80,285 | 58,136 | -22,149 | -27,59% |
| Inicialização, ms | 256,430 | 235,985 | -20,445 | -7,97% |
| Registro, ms | 0,053 | 2,267 | +2,213 | +4136,45% |
| CPU, ms | 1390,625 | 1375,000 | -15,625 | -1,12% |
| Processo, ms | 1334,927 | 1265,954 | -68,973 | -5,17% |
| Criações | 24,000 | 24,000 | +0,000 | +0,00% |
| Driver, ms | 410,909 | 404,057 | -6,851 | -1,67% |
| FXC, ms | 500,620 | 516,635 | +16,014 | +3,20% |
| Commit, MiB | 181,322 | 176,160 | -5,162 | -2,85% |
| Working set, MiB | 125,602 | 116,406 | -9,195 | -7,32% |
| DXGI local, MiB | 13,031 | 13,031 | +0,000 | +0,00% |
| DXGI não local, MiB | 25,609 | 25,609 | +0,000 | +0,00% |
| Blobs, MiB | 0,218 | 0,218 | +0,000 | +0,00% |

## Nenhum acerto, inicial (4 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 902,609 | 912,323 | +9,714 | +1,08% |
| Até envio, ms | 903,831 | 915,943 | +12,112 | +1,34% |
| Até fence, ms | 906,145 | 918,194 | +12,049 | +1,33% |
| Até flush, ms | 906,178 | 919,621 | +13,442 | +1,48% |
| p95 agrupado, ms | 50,021 | 54,208 | +4,187 | +8,37% |
| p99 agrupado, ms | 92,835 | 63,469 | -29,366 | -31,63% |
| Pior pedido, ms | 92,835 | 63,469 | -29,366 | -31,63% |
| Inicialização, ms | 285,803 | 296,066 | +10,263 | +3,59% |
| Registro, ms | 0,072 | 2,534 | +2,462 | +3395,17% |
| CPU, ms | 1453,125 | 1367,188 | -85,938 | -5,91% |
| Processo, ms | 1292,022 | 1420,445 | +128,423 | +9,94% |
| Criações | 24,000 | 24,000 | +0,000 | +0,00% |
| Driver, ms | 406,136 | 400,401 | -5,735 | -1,41% |
| FXC, ms | 502,502 | 505,844 | +3,342 | +0,67% |
| Commit, MiB | 180,469 | 175,158 | -5,311 | -2,94% |
| Working set, MiB | 125,768 | 115,820 | -9,947 | -7,91% |
| DXGI local, MiB | 13,031 | 13,031 | +0,000 | +0,00% |
| DXGI não local, MiB | 25,609 | 25,609 | +0,000 | +0,00% |
| Blobs, MiB | 0,218 | 0,218 | +0,000 | +0,00% |

## Sem folga, adicional (12 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 966,796 | 925,996 | -40,800 | -4,22% |
| Até envio, ms | 968,199 | 929,417 | -38,782 | -4,01% |
| Até fence, ms | 971,092 | 931,921 | -39,171 | -4,03% |
| Até flush, ms | 971,130 | 933,532 | -37,598 | -3,87% |
| p95 agrupado, ms | 59,080 | 48,468 | -10,612 | -17,96% |
| p99 agrupado, ms | 94,585 | 78,835 | -15,750 | -16,65% |
| Pior pedido, ms | 101,807 | 82,239 | -19,568 | -19,22% |
| Inicialização, ms | 242,171 | 245,220 | +3,049 | +1,26% |
| Registro, ms | 0,063 | 2,280 | +2,217 | +3519,84% |
| CPU, ms | 1484,375 | 1390,625 | -93,750 | -6,32% |
| Processo, ms | 1360,366 | 1287,649 | -72,716 | -5,35% |
| Criações | 24,000 | 24,000 | +0,000 | +0,00% |
| Driver, ms | 432,019 | 403,901 | -28,118 | -6,51% |
| FXC, ms | 523,460 | 512,723 | -10,737 | -2,05% |
| Commit, MiB | 181,537 | 176,102 | -5,436 | -2,99% |
| Working set, MiB | 128,152 | 118,520 | -9,633 | -7,52% |
| DXGI local, MiB | 13,031 | 13,031 | +0,000 | +0,00% |
| DXGI não local, MiB | 25,609 | 25,609 | +0,000 | +0,00% |
| Blobs, MiB | 0,218 | 0,218 | +0,000 | +0,00% |

## Nenhum acerto, adicional (12 pares)

| Medida | A | B | Diferença | Variação |
|---|---:|---:|---:|---:|
| Espera, ms | 922,635 | 900,315 | -22,319 | -2,42% |
| Até envio, ms | 923,749 | 903,635 | -20,114 | -2,18% |
| Até fence, ms | 925,913 | 906,225 | -19,689 | -2,13% |
| Até flush, ms | 925,944 | 907,687 | -18,257 | -1,97% |
| p95 agrupado, ms | 52,127 | 49,509 | -2,618 | -5,02% |
| p99 agrupado, ms | 103,950 | 67,888 | -36,062 | -34,69% |
| Pior pedido, ms | 107,512 | 75,676 | -31,836 | -29,61% |
| Inicialização, ms | 238,817 | 507,572 | +268,755 | +112,54% |
| Registro, ms | 0,073 | 2,305 | +2,232 | +3057,53% |
| CPU, ms | 1375,000 | 1359,375 | -15,625 | -1,14% |
| Processo, ms | 1297,616 | 1531,083 | +233,468 | +17,99% |
| Criações | 24,000 | 24,000 | +0,000 | +0,00% |
| Driver, ms | 413,515 | 389,442 | -24,073 | -5,82% |
| FXC, ms | 511,427 | 504,307 | -7,120 | -1,39% |
| Commit, MiB | 180,773 | 175,883 | -4,891 | -2,71% |
| Working set, MiB | 128,533 | 118,801 | -9,732 | -7,57% |
| DXGI local, MiB | 13,031 | 13,031 | +0,000 | +0,00% |
| DXGI não local, MiB | 25,609 | 25,609 | +0,000 | +0,00% |
| Blobs, MiB | 0,218 | 0,218 | +0,000 | +0,00% |

## Pico com bytecode pronto

[M] Em [final/pairs.jsonl](evidence/final/pairs.jsonl), driver 05, ordem BA, semente 16836956, posição 59 (compute, índice 58), o pedido levou 118,823 ms em B e 26,831 ms em A. Os máximos gerais são de pares distintos, 85,386 → 118,823 ms (+33,437 ms, +39,16%). Nos outros sete B o mesmo índice ficou entre 18.549 e 23.256 ms. O pedido anterior durou 37,659 ms e o seguinte 34,195 ms. Nesse par o envio caiu de 1.941,567 para 1.109,911 ms. Mantive o pico nos cálculos.

[R] [replay.rs](src/crates/larp-gpu/src/pipeline/replay.rs#L485) prevê índices 0–47 e 64–71. O índice 58 era demanda imprevista. O cronômetro de [ready](src/crates/larp-gpu/src/pipeline/replay.rs#L575) precede SetPipelineState e Dispatch. FXC acumulado foi zero. Em B ocorreram 66 criações para 64 pedidos. Os dois trabalhos extras não têm timestamps individuais. Não é possível atribuir o excesso a sobreposição com o driver, preempção ou I/O. A recorrência por índice não foi observada. Não alterei a fila por um evento isolado.

[I] A lista de 3.117 votos inclui as dez correspondências reconstruídas em 12 criações longas na confirmação, com a própria captura no treinamento. A sobreposição histórica de 3,626 s em 3,829 s de pausas e a conta de 24,96 FPS são referências condicionais. As séries adversas não demonstraram benefício. Não há resultado de gameplay da candidata. A etapa fica congelada com fontes, controle e pacote privados, sem promoção.
