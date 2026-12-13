# Sant-VI · por que o Fluxo não adiantou o quadro

13/12/2026 · Coordenação · [Handoff separado](HANDOFF.md) · [Bateria e ressalvas](../fluxo/RESULTADO.md)

**Decisão.** Manter B e encerrar a ampliação do Fluxo. Fazer uma única captura curta de PIX Timing ao vivo, com a sonda existente da 03A, voltada ao tempo antes da chamada do título e ao primeiro consumidor real. A primeira hipótese de código é selar as escritas prontas do heapfeed nos produtores. Só vale levá-la ao modo sombra se a coleta mostrar custo material exposto de coleta, espera ou consolidação. Não há justificativa para reescrever a preparação inteira, alterar a sincronização ou preparar outra matriz de flags.

A comparação com F mostra que liberar a thread do título antecipadamente não bastou. A amostra histórica explica por que essa intervenção tem alcance limitado. **Cerca de dois terços da janela que foi possível alinhar antecedem até a entrada na chamada que o Fluxo acelera.** Isso também pode refletir bloqueio na chamada anterior. O perfilamento precisa distinguir produção tardia, falta de CPU para uma tarefa pronta, trabalho da tradução, dependência do quadro anterior e trabalho da fila gráfica.

## 1. O que foi efetivamente medido em 08e3148

[Passagens corrigidas](../fluxo/apuracao/passagens.csv) · [Resultados agrupados](../fluxo/apuracao/bracos.csv) · [Pares](../fluxo/apuracao/resumo.txt). Usei diretamente os contadores corrigidos. O denominador errado do log de 08e3148 já foi tratado em apuracao. A correção 1b62779 é posterior à bateria. As árvores de crates de f8ebe4b e 2af5020 coincidem. O controle experimental B é o mesmo executável 08e3148 dos demais braços, com os dois caminhos antecipados desligados.

| Medida em ms por quadro, salvo FPS | B | D | F | F − D | F − B |
|---|---:|---:|---:|---:|---:|
| FPS pelo tempo total | 22,178 | 21,689 | 21,773 | +0,084 | −0,405 |
| Tempo médio | 45,089 | 46,107 | 45,928 | −0,179 | +0,839 |
| p95 | 54,658 | 57,225 | 56,137 | −1,088 | +1,479 |
| p99 | 61,366 | 63,660 | 62,524 | −1,136 | +1,158 |
| Execute do título | 19,823 | 5,038 | 0,095 | −4,943 | −19,728 |
| Serviço no worker | — | 16,641 | 20,592 | +3,951 | — |
| Espera pela fila em Present | — | 6,239 | 8,698 | +2,458 | — |
| Present do título | 2,060 | 8,275 | 10,768 | +2,493 | +8,708 |
| Preparação | 13,850 | 14,550 | 14,700 | +0,150 | +0,850 |
| Fila gráfica | 31,143 | 31,585 | 32,442 | +0,857 | +1,300 |
| Sem envio | 11,444 | 12,356 | 11,497 | −0,859 | +0,053 |

- **F contra D** isola a entrega antes de concluir a tradução. O ganho local de 4,94 ms em Execute veio com 3,95 ms adicionais de serviço e 2,46 ms adicionais de drenagem em Present. A própria junção em F marcou 2,57 ms dentro do serviço. Esses tempos se sobrepõem. A média pareada piorou 0,20 ms na ida e melhorou 0,53 na volta. A cauda melhorou contra D, sem ganho reproduzido na média.
- **F contra B** mede a alteração completa. F perdeu 1,01 e 0,69 ms nas duas metades. Não houve redução líquida de notSent. D e F drenam aproximadamente uma vez por quadro. Das 33,99 posições pendentes ao entregar em F, 17,46 continuavam pendentes ao retirar. [O consumidor junta as gravações](../fluxo/src/crates/larp-gpu/src/list/thin/flow.rs:58) e preserva a ordem das tarefas e sinais. [Present espera o escoamento](../fluxo/src/crates/larp-gpu/src/submitahead.rs:213). A mudança não elimina a produção das listas, recursos, cópias e dependências.
- O tempo médio urbano cobre 5.555 intervalos nos seis trechos. Os contadores auxiliares são médias de medianas de blocos. Variação de cena, câmera e volume de desenhos impede atribuir 1,30 ms gráficos exclusivamente ao Fluxo. Nem os tempos de threads nem as duas filas podem ser somados. Faltam 11,76 ms na média de B e 21,32 ms no p95 para 33,33 ms. O custo gráfico de 31,14 ms deixa pouca margem mesmo com CPU ideal.

## 2. Submissões de uma lista e o intervalo de 15 ms

No [aquecimento W válido](../fluxo/resultados/20261213-144202-918428-W/play.err) há 10.225 registros S31 no recorte. Dos 849 IDs de quadro observados, removi os dois grupos cortados pelos marcos **só para estudar posição**. Restam 847 grupos internos e [10.212 submissões](origem-w.csv). Todos começam por 1, 1, 32 e terminam em 1. Tudo em fila 0, late=true. As 2.569 de uma lista do recorte inteiro incluem 848 primeiras, 848 segundas, 848 últimas de grupos não cortados à direita e 25 adicionais na posição 5. W não registra own, call, lista, grupo ou relógio GPU por envio. A classificação de origem abaixo usa um trace separado.

| Posição em W | Total médio µs | order µs | uploads µs | steps_flush µs | emissão assíncrona µs |
|---|---:|---:|---:|---:|---:|
| 1ª, uma lista | 2.257 | 1.095 | 761 | 53 | 99 |
| 2ª, uma lista | 1.029 | 704 | 139 | 5 | 45 |
| 3ª, 32 listas | 946 | 30 | 290 | 448 | 130 |
| Última, uma lista | 1.047 | 499 | 449 | 2 | 84 |

Diferença entre horários de emissão de dois registros, menos o total do segundo, é uma aproximação no host. Inclui a cauda após o primeiro report, execução do título, chamadas auxiliares, escalonamento e erro de carimbo. A [sonda](../fluxo/src/crates/larp-gpu/src/host/submit_probe.rs:33) para depois da emissão e antes do tratamento posterior. O p95 dessa distância foi 16,13 ms antes da segunda, 0,16 antes da terceira, 15,43 antes da quarta e 20,67 antes da quinta. **Não medir ociosidade da GPU com essa diferença.** O maior intervalo de cada grupo ocorreu antes da posição 5 em 361 casos, 6 em 145, 7 em 121, 4 em 111, 2 em 102, 3 em apenas dois e outras posições em cinco.

### Identificação por origem em s3-rua

Os seis braços medidos e W não contêm timeline por ID. Para reconstruir a sequência usei o [trace histórico Rua](../01-cpu/temp/s3-rua/timeline.tsv) de ee54fe9, 25.153.043 eventos, zero perdas indicadas, recorte [88–132](../../fase3-20261212/evidence/s3-rua-linked.json), com os 2.118 IDs dos quadros estáveis ligados às [chamadas](../01-cpu/evidence/s3-rua-calls.csv). Um ordinal de chamada nessa planilha não é o ordinal de Host::submit. Os tempos a seguir não são estimativas por ID da bateria atual.

- Nos 2.118 quadros há uma primeira chamada de uma lista, own=0. O primeiro submit traz essa lista do título. Todas as listas GPU observadas nessa submissão têm ID auxiliar zero. Houve entre uma e quatro listas preparadas. A informação não identifica o conteúdo de uma auxiliar pelo zero.
- A segunda chamada do título traz 32 listas. Sob seu mesmo call aparecem um submit de uma lista e outro de 32, ambos own=0. A segunda submissão é uma parte da chamada de lote. A contagem de objetos do host pode exceder a contagem do título. Os dados não distinguem por si sós detach_parts, liberação de parte retida e planejamento de grupos. Atribuir a rota específica exige as marcas da 03A. Em 1.396 casos a segunda submissão não emitiu lista gráfica, mas preservou o sinal e em **1.270** desses houve copy_wait. Nos outros 722 casos só apareceram auxiliares. A terceira submissão tem lista de ID positivo nos 2.118 casos.
- A última submissão é own=1, uma lista, mesmo call do Present em **2.118/2.118**. É o [caminho de apresentação](../fluxo/src/crates/larp-gpu/src/host.rs:14999). Outras 40 ocorrências de uma lista não pertencem a essas três classes. Uma lista de entrada não equivale a um desenho, nem a uma chamada nativa dispensável.

| Rua, µs médios por posição | 1ª | 2ª | 3ª | Present |
|---|---:|---:|---:|---:|
| Submit completo | 1.918 | 1.119 | 933 | 843 |
| order / uploads | 906 / 600 | 722 / 179 | 39 / 284 | 384 / 360 |
| heapfeed dentro de order / uploads | 789 / 367 | 561 / 32 | 15 / 23 | 353 / 232 |
| Desses, copy_send dentro do heapfeed, dois drenos | 279 | 306 | 35 | 116 |
| texture_send dentro de uploads | 210 | 120 | 11 | 77 |
| notSent atribuído pelo próximo registro | 35 | 996 | 772 | 1 |
| Já enfileirado com marca COPY | 329 | 101 | 91 | conferir escopo da apresentação |

A primeira e a segunda posições de Rua passaram em média 1,75 ms em heapfeed, incluindo 0,58 ms em copy_send. Os 1,17 ms restantes incluem cópia na CPU, trabalho da fila, espera, cálculo e instrumentação. Não provam economia. A segunda posição sem lista pode transferir dependência ao próximo grupo. O tempo etiquetado no início de GPU não pertence automaticamente ao produtor do mesmo ID.

**Exemplos de integridade.** No quadro 8211, 67264 é a chamada 106175 de uma lista. 67265 e 67266 são a chamada 106176. A segunda levou 3.285.052 bytes anunciados por feed_ready, aguardou COPY 89478 e sinalizou a fence gráfica 70049. A terceira sinalizou 70050. Em 8980, 76929 enfileirou wait 104237 e sinal 80030 sem lista nativa. 76930 da mesma chamada 121827 entregou 15 listas sem outro copy_wait. Uma otimização que ignore 76929 pode expor dados incompletos ou permitir reciclagem prematura.


## 3. Cadeias reconstruídas até a GPU

[Onze cadeias de dez chamadas](cadeias.csv), fila gráfica 0. Os valores de CPU abaixo são ms relativos ao fim do send_groups anterior. C é o último fim de prepare_close das listas desse submit, T o último retorno de tradução de uma gravação fechada da chamada. E é a entrada em Execute. P é o início de Host::submit. N cerca o envio com send_groups, incluindo o gate e o sinal. O último par é o intervalo de Present no host do mesmo token. Os ticks da GPU ficam separados no CSV, junto com os números das linhas originais, sinal, fila, sequência e IDs. Não subtraí relógios de domínios diferentes.

| Quadro · call · submit (posição) | C / T | E / P | N início–fim | COPY aguardada / sinal gráfico | GPU sem envio / em fila | Present |
|---|---:|---:|---:|---:|---:|---:|
| 8211 · 106180 · 67268 (5) | 23,823 / 23,846 | 23,810 / 23,973 | 26,386–26,528 | 89480 / 70052 | 23,673 / 0,311 | 41,482–42,401 |
| 8316 · 108177 · 68518 (6) | 26,846 / 26,865 | 26,856 / 27,052 | 28,537–28,677 | 91411 / 71351 | 16,796 / 0,253 | 34,476–36,188 |
| 8807 · 118370 · 74769 (5) | −5,036 / 26,804 | 26,802 / 26,932 | 27,869–27,968 | 100932 / 77801 | 25,266 / 0,698 | 49,063–50,033 |
| 8835 · 118958 · 75133 (5) | −1,276 / 2,606 | 2,017 / 2,697 | 3,298–3,396 | sem novo wait / 78172 | 0,118 / 0,110 | 32,151–34,509 |
| 9475 · 131726 · 82786 (5) | −2,016 / −2,010 | 0,018 / 0,126 | 0,715–0,829 | sem novo wait / 86129 | 0 / 0,016 | 36,571–37,465 |
| 8980 · 121833 · 76934 (7) | 24,694 / 24,702 | 24,669 / 24,867 | 26,604–26,854 | 104243 / 80035 | 1,760 / 0,429 | 46,035–46,889 |
| 10202 · 145749 · 90938 (9) | −4,334 / −4,334 | 32,387 / 32,528 | 35,776–35,926 | 126200 / 94602 | 21,957 / 2,970 | 36,635–38,042 |

**Como ler.** O evento close mede preparação do fechamento do lado host. Ele pode preceder um Close nativo diferido. A ligação de thin_chunk a thin_back usa a geração delimitada pelo final fechado, por posição, e exige todos os membros. Não resolve o instante de Close do jogo, de liberação para o worker ou de entrada na fila do produtor. Em um grupo dividido, T engloba a chamada inteira. Não deduzi prontidão pelo ID. Para cada linha do CSV conferi ausência de cortes internos em prepared, contagem de gpu_list igual à preparada, uma só sequência e relógio de envio, frequência de 1 GHz e diferença entre o fim anterior e o início GPU igual a notSent + enfileirado. A chamada 126757 foi excluída da tabela de cadeias porque 14 marcas não fechavam com 13 listas preparadas. A ordem exata de conclusão de COPY, residência e primeira leitura continua **desconhecida**. O valor de fence indica o sinal enfileirado. Não indica sua conclusão. O Present do host pode retornar antes do fim físico na placa.

- **8211.** Só 12 das 32 gravações estavam traduzidas no fim do envio anterior. A última começou 23,790 ms depois. O intervalo 106178 → 106180 leva quase todo o vazio. Só há 0,036 ms entre E e T. O envio mais cedo da chamada não pode recuperar o tempo anterior a ela.
- **8807 contra 8835.** Par do [pareamento de 03A](../03a-submissao/evidence/s3-rua-matched.csv). A primeira fração de seis listas tinha prepare_close concluído antes do envio anterior, mas em 8807 o Execute só chegou 26,802 ms depois. A fração seguinte de 26 listas teve notSent zero. Em 8835 sobrou uma pequena lacuna apesar de a tradução final terminar mais tarde que Execute. É candidato a investigar publicação do lote e dependências antes da primeira fração. Não há prova de que a primeira fração já era legalmente executável.
- **9475 contra 8980.** Um caso totalmente coberto e outro com espera de quase 25 ms no host, mas só 1,76 ms sem envio. Trabalho anterior da GPU pode ocultar produção. Não usar atraso entre chamadas como economia.
- **10202.** Todas as 33 traduções terminaram antes do fim do envio anterior. O sinal gráfico 94601 foi enfileirado em 421021936 µs e send_groups anterior terminou em 421021938. O submit anterior 90937 só retornou em 421054301, 32,363 ms depois. O primeiro group observado dessa cauda apareceu em 421054278. É uma demora após o envio anterior, não falta de tradução. A thread pode ter sido interrompida. A telemetria não resolve quanto foi CPU, espera ou falta de escalonamento.

### Quanto está realmente exposto

Nos 2.118 quadros históricos, somei os gaps da fila gráfica por posição de Host::submit. As posições 1 a 7 respondem por 0,035 / 0,996 / 0,772 / 2,430 / 6,239 / 0,916 / 0,627 ms por quadro. O total de todas as posições é 12,267 ms. Houve 644 casos de pelo menos 10 ms na quinta posição, 175 na quarta, 76 na segunda e 38 na terceira. O pico recorrente não está vinculado a uma posição fixa.

Para os casos com sequência única, relógio, chamada e contagem compatíveis, usei o método de [alinhamento de Rua](../investigacao-30/astra-filas.md). A marca de envio precisa estar contida no intervalo do envio correspondente. A parte comum estimada é do fim de send_groups menos notSent até o início de send_groups, se positiva. É uma aproximação conservadora condicionada à marca, sem garantia de que a remoção da fase adiante o quadro. Excluí marca desconhecida, múltiplas sequências, falta de entrada Execute ou contagens divergentes. Mantive intervalos com ID auxiliar zero apenas no nível do pacote. 4.385 observações passam, cobrindo 12,215 ms de notSent e 11,935 ms de janela comum por quadro.

| Posição | Antes de Execute | De Execute até submit | Dentro de submit até envio | order | uploads | heapfeed nos dois |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0,011 | 0,000 | 0,023 | 0,004 | 0,018 | 0,009 |
| 2 | 0,513 | 0,154 | 0,314 | 0,176 | 0,068 | 0,141 |
| 5 | 4,667 | 0,475 | 0,992 | 0,271 | 0,242 | 0,138 |
| Todas | **8,015** | **1,190** | **2,730** | 0,774 | 0,798 | **0,543** |

Em ms por quadro observado. As últimas três colunas são subconjuntos e se sobrepõem. A coluna até submit pode incluir uma submissão anterior da mesma chamada. Das 643 janelas ≥10 ms qualificadas na posição 5, 629 contêm pelo menos 5 ms pré-Execute. O recorte inclui lotes com o produtor atrasado e caudas do envio anterior. Não prova que a tradução seja a causa principal. A intervenção isolada sobre o custo direto de heapfeed no submit não explica a maior lacuna. Trabalho de anúncio no produtor antes de Execute e efeitos indiretos precisam da mesma coleta ao vivo.

### Onde calcular menos e onde não se pode pular trabalho

- Em [order](../fluxo/src/crates/larp-gpu/src/host.rs:10277), avaliar repetições e dependências, deduplicar objetos de upload, preparar a geração, colher bytes já anunciados de heapfeed, peças e buffers, sinalizar a fila de cópia. O primeiro dreno adianta DMA. Em [uploads](../fluxo/src/crates/larp-gpu/src/host.rs:10606), atualizar mapas, mips, texturas, descritores e objetos ainda escritos, drenar escritas novas, marcar o corte, sinalizar cópias e publicar tiles. O segundo dreno pode ter conteúdo que não existia no primeiro.
- Candidatos a medir são passagem pelos oito compartimentos, consolidação de intervalos, conflitos de bytes, pesquisa de objetos e validação repetida. [take_all](../fluxo/src/crates/larp-gpu/src/heapfeed.rs:1647) troca a geração sob as travas. A compactação pesada já ocorre depois de soltar os compartimentos. [writers_done](../fluxo/src/crates/larp-gpu/src/heapfeed.rs:1734) cobre gravações ainda em curso. Nenhum contador atual separa o custo exposto de cada parcela na rota de B.
- Preservar o último escritor por byte, conteúdo dos intervalos intermediários, anúncios concorrentes, recursos escritos pela GPU, aliases, residência, visibilidade e vida útil. [behind_copies](../fluxo/src/crates/larp-gpu/src/host.rs:10770) protege dados e reciclagem. O [gate de residência](../fluxo/src/crates/larp-gpu/src/residency.rs:151) pode enfileirar espera adicional. Não há no trace o par recurso/primeiro consumidor ou instante de conclusão necessário para liberar um prefixo. ID, endereço ou versão de descritor iguais não atestam bytes imutáveis.


[Frente separada de travadas](TRAVADAS.md) · [Handoff ao especialista e critério de descarte](HANDOFF.md)
