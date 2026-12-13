## O que restou das pausas

Na primeira passagem de diagnóstico, o alinhamento de 2.620 quadros com o relógio da Timeline V2 teve erro máximo de 48 µs. O quadro 4779 durou 4.139,63 ms, incluindo 4.116,79 ms de espera por pipeline. No mesmo intervalo apareceram 4.081,47 ms de thin_wait e 4.105,57 ms de notSent. Esses dois tempos refletem em grande parte o bloqueio já contado. Os uploads ocuparam 2,06 ms, o envio 1,26 ms e a gravação de RT 2,80 ms. Houve uma submissão sem par no arquivo completo. [Dados](evidence/s3-diag-spans.json).

Na passagem ampliada s3-rua, o leitor percorreu 25.153.043 registros, sem linhas parciais, perdas reportadas ou identificadores de submissão ausentes nas cinco fases verificadas. Em 4.301 intervalos da aproximação e travessia, houve 4.301 correspondências, com desvio máximo de 52 µs. Os oito quadros acima de 100 ms tiveram espera de PSO. O pior, de 5.553,10 ms, incluiu 5.514,11 ms de espera e 8,45 ms em uploads. As criações gráficas 5679649f, 7afdc9ad e ed4f9870 custaram 1.501, 2.071 e 1.942 ms. As duas últimas ficaram fora do índice histórico. A aproximação teve um desvio até a vitrine. Guardei o intervalo inteiro no diagnóstico e separei a caminhada comparável. [Dados](evidence/s3-rua-spans.json).

| Fase da passagem ampliada | mediana ms | p95 ms | p99 ms |
|---|---:|---:|---:|
| Submit | 15,10 | 23,53 | 30,05 |
| Ordenação | 3,55 | 7,75 | 10,64 |
| Uploads | 4,25 | 9,49 | 13,94 |
| Envio | 1,40 | 1,74 | 1,93 |
| Espera thin | 0,35 | 6,66 | 14,43 |
| Gravação RT | 1,18 | 3,05 | 6,64 |
| Envio COPY | 2,16 | 3,51 | 4,24 |
| notSent | 13,60 | 21,61 | 26,57 |
| Fila atrás de COPY | 1,05 | 2,34 | 3,35 |

Cada fase de CPU é a união das interseções com o quadro. Os dados de gaps da GPU são agrupados pela associação à lista. As linhas podem se sobrepor. O pico de 777 ms de upload da Fase 2.5 não reapareceu nesse recorte, onde o máximo foi 34,38 ms. A rota diferente impede atribuir essa mudança a um único ajuste. Ainda há custo recorrente em gravação e preparação de listas, ordenação e cópias. Nenhuma dessas medições justifica remover uma dependência de memória.

As duas chaves antigas da oficina (1575f599 e 13f7e292) aparecem prontas e sem rejeição antes do menu em s3-rua, em 7,42 e 417,14 ms. O evento mais longo do teste normal seguinte foi outro. Em s3-rua2 o quadro 11549 durou 8.053,40 ms. A base 7db39ad5 e a variante quad 96b4e003 consumiram 7.052,27 e 963,34 ms, sem blob. A descrição da base já existia no catálogo. A seleção ainda não previa seu uso. A expansão final conservou essa dupla, as demais criações observadas e os casos de baixo custo com os mesmos shaders. [Prova da oficina](evidence/runtime-proof.json) e [plano final](evidence/final-plan.json).
