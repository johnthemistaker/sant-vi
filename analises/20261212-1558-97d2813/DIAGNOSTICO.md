# Sant-VI 3.1 · três partidas pessoais da 97d2813

12/12/2026 · RTX 5060 Ti 8 GB · driver 621.40 · horários de Brasília

**Recomendação para jogar agora — 01 com o cache atual.** A cena leve de 02 não controla o efeito do WATCH_BATCH. Para avaliar a opção, comparar o mesmo trecho urbano em movimento nos dois perfis, com cópias iniciais idênticas e aquecimento equivalente. Não há motivo demonstrado para apagar o cache. A prioridade técnica é tirar do primeiro uso a criação gráfica cara, sem sacrificar qualidade. A meta de 30 FPS sustentados ainda exige trabalho de GPU e de envio de listas.

## Base e integridade

Revalidei por SHA-256 os 30 arquivos originais das três sessões, os arquivos de histórico e o plano. Conferi BLAKE3 do plano e dos diários. Recalculei os dez resultados derivados, incluindo os eventos por quadro, e obtive os mesmos valores. As sessões encerraram com código zero. Os dois hashes DRS de cada saída coincidem com os da entrada. O coletor produziu 1.419, 1.733 e 988 amostras, sem leituras parciais nem erros de GPM. Os três perfis mantiveram Series X, 1920×1080, DLSS Quality K de 1280×720, FG e RR desligados, tiles e blocos de 64 MiB. As cinco configurações do relógio por partida deram 25.000 µs. Esse período limita a cadência e não assegura 40 FPS.

[Conferência](conferir.py) · [Hashes dos arquivos conferidos](integridade.json) · [Cálculo anterior preservado](analise.py) · [Resultados reproduzidos](resultados.json) · [Detalhamento](detalhar.py) · [Dados adicionais](diagnostico.json)

## Comparação a partir de Present

Recorte principal de blocos completos após a criação de DLSS, com pelo menos 2.000 draws por quadro e no mínimo metade das amostras com a janela em primeiro plano. O filtro evita a maior parte dos menus e conserva a pausa grande de B2. Uma soma de blocos pode ser descontínua. Não há registro de marcos para confirmar movimento nem rota comum nestas partidas pessoais. FPS efetivo é a quantidade de intervalos dividida pelo tempo total. Os percentis usam o posto superior. Os cortes de pausa são estritos e cumulativos.

| Sessão | Início | Tempo analisado | Quadros | FPS | p50 / p95 / p99 ms | Máximo ms | >100 / >500 / >1.000 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| 01 B1 | 15h25 | 185,18 s | 4.641 | 25,06 | 37,01 / 51,13 / 65,05 | 2.362,33 | 15 / 6 / 4 |
| 01 B2 | 15h31 | 225,82 s | 6.130 | 27,14 | 33,99 / 47,55 / 60,20 | 10.241,27 | 6 / 2 / 2 |
| 02 CPU, cena leve | 15h53 | 157,13 s | 5.109 | 32,51 | 27,59 / 41,70 / 50,20 | 4.798,08 | 10 / 4 / 2 |

B2 teve 1,59 pausa acima de 100 ms por minuto, ante 4,86 em B1 e 3,82 em 02. A queda de frequência em B2 convive com o pior congelamento das três. Exigir foco em todas as amostras do bloco dá 25,17 / 28,43 / 32,51 FPS e retira da média o pior quadro de B2. Sem o filtro de foco ou de draws, após o DLSS, os valores ficam em 26,26 / 29,01 / 32,51 FPS. Em B2 esse último recorte inclui mais duas pausas sem espera de PSO, de 135,22 e 895,56 ms. A segunda, às 15h38min01s, tinha só 170 draws no registro de hitch. Mantive ambas no [arquivo de pausas de B2](B2/pausas.json).

## Congelamentos

Interseções por intervalo do título, depois da união temporal dos waits de PSO registrados a partir de 2 ms. As durações dos workers, do driver e da espera de tradução podem cobrir o mesmo tempo. Coincidência, por si só, não estabelece causalidade.

| Sessão | >100 ms com / sem espera | >500 ms com / sem | >1 s com / sem | União PSO no recorte | FPS com essa união descontada |
|---|---:|---:|---:|---:|---:|
| B1 | 13 / 2 | 6 / 0 | 4 / 0 | 10,73 s | 26,60 |
| B2 | 3 / 3 | 2 / 0 | 2 / 0 | 12,97 s | 28,80 |
| CPU | 6 / 4 | 3 / 1 | 2 / 0 | 7,38 s | 34,12 |

O desconto mantém o restante fixo e serve apenas para estimar a dimensão do problema. A soma das esperas paralelas inflaria a parcela eliminável.

- **B1, 15h30min09s.** A base `5c8e5d7a` e a variante quad `bae85d57` levaram aproximadamente 1.252 e 1.083 ms. Houve 2.335,50 ms de espera no quadro de 2.362,33 ms. A amostra DXGI mais próxima tinha 463 MiB de margem.
- **B2, 15h35min25,981s a 15h35min36,223s.** Dos 10.241,27 ms, 10.208,59 ms interceptam espera de PSO, cerca de 99,7%. O log mostra 16 identidades em espera e 14 criações gráficas sobrepostas ao intervalo. Duas das maiores foram `26da53e0` e `e34e8b60`, com 4.499 e 3.636 ms no Create sem blob. O contador acumulado de 20,82 s e a espera thin de 6,58 s não se somam à pausa. A primeira amostra sem foco ocorreu às 15h35min28,150s, cerca de 2,17 s depois de iniciado o congelamento. A janela voltou ao primeiro plano às 15h35min28,903s. A leitura DXGI 0,31 s antes do início ainda tinha 333 MiB livres no orçamento. A perda de foco não explica o início da pausa.
- **02, 15h56min30,938s.** Dos 4.798,08 ms, 4.791,89 ms interceptam esperas. A criação de `bf4c507f` levou 4.787,61 ms, dos quais 4.783,11 ms foram de Create sem blob. A amostra de memória mais próxima excedia o orçamento em 293 MiB.
- **02, 15h55min20,067s.** Uma pausa de 721,92 ms sem espera ou criação de PSO sobreposta teve 671,8 ms registrados em `gpu_wait`. A leitura 1,06 s antes excedia o orçamento em 80 MiB. A relação com paginação ou residência é possível e não foi provada. Outra pausa de 240,40 ms teve 206,5 ms em `thin_wait`. Em B2, os quadros de 243,85 e 187,44 ms perto das 15h37min46s registraram 182,6 e 98,2 ms de preparação. A coleta pessoal não inclui timeline por lista para decompor essas esperas.

[31 pausas do recorte com foco e margem próxima](travadas.csv) · [B1](B1/pausas.json) · [B2](B2/pausas.json) · [02](CPU/pausas.json)

## O que o aprendizado cobriu

As três partidas registraram `room=59 charged=59 promoted=59 new_objects=0`. Em cada abertura, o preenchimento elevou a prioridade de objetos que o histórico nativo já selecionaria. A contagem de objetos prontos ao liberar o menu foi de 6.247, 6.294 e 6.341. Os tempos até essa liberação foram 103,82, 16,62 e 18,63 s. Até a criação do DLSS transcorreram 140,88, 134,01 e 79,70 s. Esses relógios representam etapas diferentes e o segundo também inclui o tempo de interação no menu.

**Das 52 criações de pelo menos 100 ms sob demanda, 18 ocorreram em B1, 23 em B2 e 11 em 02.** Foram 43 pares com mesh e nove com vertex, incluindo oito variantes quad no total. Todas as 52 eram gráficas, tiveram Create a frio, zero tempo no ramo com blob e nenhuma recusa registrada. Nenhuma repetiu uma identidade lenta de outra dessas partidas ou das 15 da partida 04 anterior. O resultado conta criações. Várias podem acontecer no mesmo quadro.

- Havia descrição e contêineres para todas as 52 bases no catálogo inicial. Nenhum par exato de base e variante estava no plano estático de 3.926 entradas, no histórico nativo inicial, no diário migrado ou na seleção explícita inicial. Uma das variantes quad de 02 tinha a base no plano. A base sozinha não cobria essa variante.
- Os 52 pares constam dos diários finais dos respectivos perfis e estão elegíveis pelo histórico nativo final de desenhos e variantes. A primeira e a segunda partida de 01 usaram o mesmo diário. B1 abriu com 1.439 registros e B2 com 1.788, terminando o conjunto em 1.820. O diário próprio de 02 passou de 1.439 para 1.457. Não há cópia intermediária completa para reproduzir a seleção de B2 chave por chave. O histórico nativo e os blobs são compartilhados nessa instalação.
- A antiga chave `e765117d` aparece antecipada e pronta em B1, em 140,46 ms com blob. Isso confirma reutilização naquele caso. O log comum omite criações rápidas e a marcação detalhada do primeiro uso estava desligada. Não há como concluir prontidão de todas as chaves na próxima abertura nem atribuir esse acerto exclusivamente ao REFILL.

[Verificação do histórico por identidade](cobertura.py) · [Resumo](cobertura.json) · [52 criações com chaves completas](pso-52.csv)

## VRAM e sensores

O uso e o orçamento DXGI referem-se ao processo e foram lidos de forma esparsa. A margem usa o orçamento menos o uso na mesma leitura. O pico NVML cobre a placa inteira, incluindo outros consumidores, e tem outra frequência de amostragem. As três colunas de mediana são calculadas separadamente.

| Sessão | Processo mediano MiB | Orçamento mediano MiB | Pico do processo MiB | Menor margem MiB | Acima do orçamento | Acima do alvo interno | Pico global MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| B1 | 6.449 | 6.954,5 | 6.592 | +301 | 0/18 | 3/18 | 8.043,1 |
| B2 | 6.568 | 6.945 | 6.985 | −135 | 2/18 | 15/18 | 8.045,3 |
| 02 | 6.970 | 6.661 | 7.118 | −457 | 13/13 | 13/13 | 8.119,1 |

B2 excedeu em 40 MiB às 15h37min52,979s, com 6.985 de 6.945 MiB. O maior excesso veio depois, às 15h38min11,294s, com 6.833 de 6.698 MiB. A queda do orçamento explica por que o pior excesso não coincidiu com o maior uso. Em 02 o orçamento passou de 6.907 para cerca de 6.660 MiB. Comparado a B2, o uso mediano cresceu 402 MiB enquanto o orçamento mediano caiu 284 MiB. Não há evidência para identificar qual outro processo, se algum, causou essa redução. O alvo interno reserva 1/16 do orçamento. Na sessão inteira, incluindo blocos excluídos e menus, as contagens acima do orçamento foram 0/33, 4/43 e 16/23.

Em 02, a mediana de texturas de streaming foi 1.761 MiB, contra 1.163,5 em B1 e 1.139,5 em B2. A mediana de geometria caiu para 800 MiB, contra 900 e 934. No pico de 02, 1.915 MiB eram de streaming e havia 692 MiB livres dentro dos heaps, 516 deles em texturas. Folga dentro de heaps não prova que seja possível devolver os blocos inteiros ao sistema. Memória compartilhada mediana de 1.114 / 1.115 / 1.106 MiB não deve ser somada ao uso local.

[Leituras DXGI e amostra global mais próxima](vram.csv)

| Mediana do recorte | B1 | B2 | 02 |
|---|---:|---:|---:|
| Draws por quadro | 8.687,5 | 8.011 | 3.441,5 |
| Fila gráfica, ms | 29,02 | 28,64 | 22,87 |
| Intervalo sem envio, ms | 9,03 | 5,19 | 3,21 |
| Fila atrás de COPY, ms | 1,02 | 0,89 | 0,91 |
| GPU global | 81,5% | 87% | 91% |
| Potência instantânea | 77,79 W | 82,10 W | 87,53 W |
| Clock gráfico | 3.007 MHz | 3.007 MHz | 3.000 MHz |
| Temperatura | 61 °C | 61 °C | 63 °C |
| SM ocupados / ocupação de warps | 54,35% / 10,94% | 60,39% / 11,62% | 64,68% / 13,83% |
| Banda DRAM | 7,47% | 7,62% | 8,49% |

Os sensores são globais. Uso, atividade de SMs, ocupação e banda têm denominadores diferentes. Não há indicação de queda sustentada de clock por temperatura ou potência nessas medianas. Os dados não justificam ajuste de energia ou overclock. Uma GPU mais ocupada pode estar produzindo mais quadros de uma cena mais barata.

Nos blocos com pelo menos 7.000 draws por quadro, sem pausa acima de 100 ms nem espera longa de pipeline registrada, B1 fez 25,96 FPS em 20 blocos, B2 fez 27,65 em 23 e 02 fez 26,84 em apenas cinco. A fila gráfica passou de 25 ms em 40 dos 43 blocos assim selecionados do 01. A mediana sem envio foi 7,43 e 8,06 ms nesses grupos. Essas durações se sobrepõem. O ganho recuperável em CPU ou GPU exige medição isolada. A cena do 02 não permite atribuir a vantagem da média ao WATCH_BATCH.

## Decisão

Continuar a jogar com o 01 e preservar os caches. Investigar seleção de gráficos inéditos e variantes, inclusive no caminho crítico sem PSO. Para o 02, verificar a pressão de streaming e a espera de GPU antes de promover a opção. O teste que separaria o efeito do WATCH_BATCH teria a mesma rota, save, histórico inicial, janela em foco e ordem alternada entre os perfis. Não houve mudança de configuração, execução de jogo ou gravação nos diretórios de uso durante esta análise.
