# Sant-VI 3.1 | Candidata offline 97d2813

12/12/2026 · base eab701c519f6dc429ec7e5ef2e75bb7615fa4dd9 · branch sant/fase31 · 97d2813b38e83783ab881efd0e60b31ac5276c5d

**Decisão.** Primeira candidata para A/B em cache privado. Sem promoção. A instalação ativa continua em C:\Sant-VI-dev\manual-eab701c. Nenhuma partida, medição na GPU ou automação de entrada foi iniciada. Não houve limpeza. Os arquivos de desenvolvimento e as cópias do kit ficaram em S. Os 30 e 40 FPS sustentados permanecem metas em aberto.

## 1. A partida real que orientou a mudança

Fonte primária em [DIAGNOSTICO-GPU.md](../analises/20261212-141039-090117-gpu-opt-02/DIAGNOSTICO-GPU.md), arquivos congelados de Otimizado 04, GPU 5060 Ti 8 GB, driver 621.40. A configuração e o SHA do executável identificam eab701c. A telemetria pertence ao controle. O antigo [relatório](../fase3-20261212/RELATORIO.md), o [resultado P0](../fase3-20261212/RESULTADOS-P0.md) e o [protocolo](../fase3-20261212/PROTOCOLO.md) dão contexto histórico. Os caminhos de uso anteriores foram substituídos conforme o [registro de migração](../backups-C-20261212-1328/LEIA-ME.md).

O script [sample.py](sample.py) reconstrói 54 blocos e exclui dez da transição inicial. Em 225,96 s ficaram 6.021 intervalos. FPS por tempo acumulado, percentis pelo posto superior, sem extrapolar os quadros não registrados. Resultado bruto em [sample.json](evidence/sample.json) e [blocks.json](evidence/blocks.json).

| Recorte | FPS | p50 / p95 / p99 ms | >100 ms | >500 ms | >1 s |
|---|---:|---:|---:|---:|---:|
| 44 blocos após a transição | 26,65 | 35,27 / 51,61 / 70,05 | 22 | 4 | 1 |
| 42 blocos inteiramente em foco | 27,38 | 35,18 / 50,76 / 68,15 | 21 | 3 | 0 |
| 28 em foco sem espera longa registrada e sem quadro >100 ms | 28,21 | 34,84 / 49,83 / 63,85 | 0 | 0 | 0 |

Dos 22 intervalos, 11 sobrepõem esperas registradas de PSO, incluindo os quatro maiores de 500 ms. As esperas são unidas por tempo e recortadas na janela do quadro. No pior, de 4.815,937 ms, a chave gráfica e765117d551d08e0cad8b22223820a2b teve 4.737,497 ms de Create frio e uma espera de 4.806,260 ms. O recorte dentro do quadro cobre cerca de 4.796,8 ms. Houve perda parcial de foco. A antiga b281512e da oficina é outra ocorrência. O maior pico sem PSO, 357,32 ms, inclui 304,8 ms de preparação no log das 14h13min31s. A origem interna dessa espera não foi registrada.

Nos 700 pontos em foco a partir de 80% de uso, mediana 94%, 83,11 W instantâneos, 3.007 MHz e 62 °C. Atividade SM 62,70%, ocupação 12,02%, DRAM 7,27% e FP32 3,16%. Não se convertem esses percentuais em capacidade livre. Pico instantâneo 93,94 W para limite aplicado de 198 W, sem indicação de limitação térmica ou elétrica. Nenhuma mudança de perfil ou potência. O log não fornece trajetória contínua. Não comparei esta média com os 22,29 FPS de outras passagens.

## 2. Seleção e criação de pipelines

O commit 944a3dc preserva o prefixo original de até 96 entradas de maior score, inclusive suas promoções. Mantém as posições originais de todos os pares estáticos. Somente o leitor do catálogo consome o saldo, em ordem determinística pelo custo e por identidade. Exige uma descrição com contêineres disponíveis e não admite quad de compute. Quando a base não existe, um quad custa duas unidades. Quando já há uma seleção simples custa uma. A base implícita não é cobrada novamente. Uma entrada cara que não cabe não impede que outra menor caiba. O caminho de demanda continua podendo criar identidades que faltam no catálogo. O carregamento incremental não altera o formato S3C1, a época, os blobs ou o plano.

O replay em Rust usou o próprio Cost::score, rank, leitura de descrições e algoritmo de preenchimento. O diário final tem 1.439 pares, dos quais 1.074 atendem ao limiar. Há 62 duplicações diretas nas primeiras 96 posições. O teste compara conjuntos deduplicados por objeto, antes de eventuais limites de RAM. O plano estático de 3.926 pares permanece byte a byte igual. Não introduzi as chaves dos 15 casos como exceções no binário.

| Seleção retrospectiva | eab701c | 97d2813 |
|---|---:|---:|
| Orçamento adicional usado / 96 | 37 | 96 |
| Objetos do plano incluindo bases implícitas | 3.963 | 4.022 |
| Suportados pelo catálogo arquivado | 3.959 | 4.018 |
| Dos 15 gráficos ≥100 ms | 8 | 15 |
| Dos sete >500 ms | 7 | 7 |
| Objetos distintos com drawn, quads e compute do arquivo anterior | 6.146 | 6.168 |

Quatro objetos do prefixo original não tinham receita elegível no arquivo usado. Na imagem arquivada anterior à migração, 37 das 59 unidades novas promovem objetos já previstos pelo histórico nativo e 22 acrescentam trabalho. Com a imagem mais antiga de replay08, a projeção é de 18 promoções e 41 adições. A ordem de lançamento real pode mudar com a criação ao vivo e os workers. Os índices em [archived-selector.json](evidence/archived-selector.json) são ordinais por identidade com desempate estável para leitura, não a cronologia dos workers. Comparar com [selector.json](evidence/selector.json). Nenhuma dessas imagens é uma reprodução integral dos 88.578 registros da partida 04. A imagem pré-migração tem 88.569 descrições e 19.050 contêineres, a de bancada tem 83.560 e 19.046.

O conjunto de sete casos recuperados representa 1.303,525 ms somados de criações históricas, de 137 a 303 ms por objeto. Esses tempos podem se sobrepor e não são uma economia. As sete maiores criações, inclusive e765117d, já entravam pela política anterior após aprendizado. O limite de objetos reduz a exposição ao trabalho extra. Não limita por si só o tempo de boot ou a memória física. Mantive os limites de RAM, o perfil de seis workers na carga e dois no mundo. O novo registro de primeira demanda dá quadro, chave, base, variante e prontidão da primeira sondagem bem-sucedida na disputa pelo registro. Com FIRST_USE, cruzar S31 first demand com S3 create e S3 wait. O primeiro Create observado de e765117d começou 95,55 s após liberar o menu. Não há prova de que o novo carregamento termine antes de cada demanda.

**Limite em rotas novas.** O teste [temporal.json](evidence/temporal.json) só atualiza a memória depois de cada passagem. As 22 falhas caras que constavam dos ensaios anteriores não anteciparam nenhuma das 15 chaves da 04 por identidade. Os três cortes dentro da 04 também não mostram repetição exata nos sufixos. O conjunto histórico é censurado por seleções diferentes e pelos limiares, sem o diário inicial completo. O teste retrospectivo representa uma próxima abertura com o mesmo diário. Nenhuma garantia de eliminar a primeira criação inédita.

## 3. CPU e submissão

Nos 13 blocos limpos com notSent de pelo menos 5 ms, 25,67 FPS, 8.141 draws, 30,31 ms de fila gráfica, 7,27 ms de notSent, 1,08 ms atrás de COPY e 20,24 ms em ExecuteCommandLists. O total de lacunas inclui notSent e o processamento da CPU se sobrepõe ao da GPU. O [vínculo das três timelines históricas](../fase3-20261212/evidence/p0-link-summary.json) reduziu a interseção atribuível à tradução da mesma chamada a 2,80–2,94 ms, com 2,02–2,18 ms fora de execute. As interseções de submit_ask, slots e copy_send vão até cerca de 0,81, 0,42 e 0,59 ms. Nenhum desses valores é tempo comprovadamente recuperável. O log de 04 não contém as listas individuais.

O commit f0565e1 reduz a frequência de aquisição do lock de leitura no filtro do Write Watch. O novo caminho usa uma leitura compartilhada por grupo de até 32 candidatos. A guarda é solta antes de ordenar e chamar o Windows. A sequência de resets não foi modificada. A outra opção reconhece prefixos sem conflito dentro de lotes com sobreposição parcial. Preserva compensações, ordem de destino e o último escritor de cada byte. O teste compara os dois braços com um oráculo byte a byte em 1.024 casos. O commit 727b3ed acrescenta tempos seletivos sem exigir uma gravação de timeline completa. O limite padrão é zero, desligado. Quando ativo, registra cada submissão acima do limiar e uma a cada 128, separando coleta de faixas, consulta e rechecagem, steps e flush, snapshots, uploads e emissão. Tempos de fases incluem chamadas aninhadas. O caminho síncrono termina a sondagem antes da emissão.

| Ensaio exclusivamente de CPU | Mediana dos deltas pareados | Pares favoráveis |
|---|---:|---:|
| Filtro de 32 intervalos | −79,18% | 12/12 |
| Filtro de 128 | −81,95% | 12/12 |
| Filtro de 1.024 | −80,68% | 12/12 |
| Planejador, padrão disjunto | +6,82% | 2/6 |
| Sobreposição esparsa | −31,48% | 6/6 |
| Sobreposição densa | −0,40% | 3/6 |
| Endereços mistos | +0,62% | 2/6 |

[Dados pareados e checksums](evidence/bench.json). O filtro mede buscas em estruturas de teste, com estado frio de guardas, sem medir GetWriteWatch real nem contenção de escrita. Em 128 candidatos as medianas foram 5,07 e 0,85 µs. O planejador usa os tamanhos de 40.886 dos 177.939 lotes de capturas reais. Os endereços são sintéticos. A variação entre pares, inclusive disjuntos, recomenda controle rigoroso de ruído. A melhora em um padrão não justifica ativação geral.

## 4. GPU e memória

Em seis blocos limpos abaixo de 30 FPS com notSent menor que 2 ms, a GPU ficou em 97% com fila gráfica de 32,78 ms e 0,98 ms de notSent. Houve 28,10 FPS e 16,02 ms em ExecuteCommandLists. Em 23 dos 28 blocos limpos, a fila gráfica sozinha passou de 25 ms. O tempo médio do título nos blocos limpos foi de 35,45 ms. Para atingir 30 e 40 FPS nesse recorte, faltariam aproximadamente 2,11 e 10,45 ms por quadro. O resultado não caracteriza gameplay contínuo.

Reextraí os seis contêineres verificados por BLAKE3. A tradução de bancada inicial sem o limite de descritores do host divergiu do cache. Repeti com host NVIDIA, wave de 32, limite nulo 999.999 e limite do título 606.782, como no log. Os seis DXIL coincidiram integralmente com o VSH1 arquivado, sem escrita em cache de uso. [Contagens e SHA-256](evidence/dxil.json), [programas e disassembly](profile-dxil). O código de tradução e as chaves não mudaram.

| Código da zona e par mesh / pixel | Mediana em ms nos seis blocos | Instruções estáticas M / P | Leituras M / P | Pico SSA local M / P |
|---|---:|---:|---:|---:|
| 31 · df4b2c7798c14c90 / d9fcb8a4425fc59b | 1,523 | 7.179 / 610 | 431 / 35 | 57 / 15 |
| 32 · a6a6702e5c2a8ba9 / 43fc2af1f70920f1 | 2,245 | 4.835 / 610 | 328 / 35 | 65 / 15 |
| 33 · adc5c689b0552cc2 / 64ea0f3428db6a24 | 1,296 | 9.576 / 1.399 | 618 / 77 | 63 / 25 |

Os grupos mesh têm 128 threads e saída de triângulos. Encontrei até seis leituras dependentes na análise local de dados e 37, 31 e 66 locais sampleLevel nos mesh. Nos três pixel há três locais sample e quatro discard. Não encontrei operação DXIL de barreira nesses seis programas. Isso não descarta barreiras na lista, latência de texturas, rasterização, testes de profundidade ou custo de saída. As contagens são de código estático. O pico SSA usa intervalos de uso dentro do mesmo bloco, não equivale a registradores físicos. O par 32 custou mais apesar de ter menos instruções estáticas. Para separar estados fixos, registradores alocados, ocupação e latência reais, é preciso uma captura de perfil em GPU. O novo diagnóstico reaproveita timestamps existentes com identidade de lista e submissão por par, sem inserir novas consultas ou alterar a saída.

Pico global de 8.053,7 MiB. Em 27 amostras o processo ficou abaixo do orçamento DXGI, com margem mínima de 104 MiB. Medianas de 582 MiB livres dentro de heaps e 430 MiB em heaps de texturas. Espaço repartido não equivale a memória liberável. O commit 11f3657 avalia até oito lacunas adicionais no heap DEFAULT já escolhido. Nenhum recurso vivo é movido. Em 32 sequências sintéticas de 3.000 alocações de duração finita, o pico de blocos melhorou em duas, piorou em cinco e empatou em 25. O modelo mantém blocos vazios disponíveis até o fim e não estima bytes DXGI. A opção fica desligada. Não reabri compactação ou realocação de geometria.

## 5. Entrega e limites

[Kit privado](Validar), [protocolo de teste e retorno](PROTOCOLO.md), [auditoria](evidence/audit.json), [série](patches/series.mbox), [patch reversível](patches/changes.patch), [testes](logs/checks-97d2813.log). A branch anterior está preservada. A compilação usou prioridade ociosa e um job no S. O executável x64 da candidata tem SHA-256 2f94a2c06eb90a36412cdcb3f456aed33a37422616878de39f5f403b1ae0d8ad. Foram conferidos 192 arquivos no braço B, 177 substituições de shader, seis leitores RT e o identificador da revisão. O patch aplicado em índice isolado produziu a árvore final e a reversão produziu a original. A release tem dois avisos de símbolos de ajuste adaptativo sem uso e uma mensagem de criação da biblioteca do linker.

Os 75 testes de CPU passaram em cada configuração, além do catálogo e de dois benchmarks. A revisão independente Astra 6.3 do conjunto inicial não identificou bloqueadores. O último commit 97d2813 separou trabalho novo e promoção de fallback, distinguiu as fases de emissão síncrona e assíncrona, parametrizou o teste dos dois caminhos de cópia e consolidou a medição. Não houve nova revisão externa desse último delta.

O modo B conserva as opções de Otimizado 04 e só acrescenta REFILL. As demais mudanças são opcionais. O kit tem 30.903 entradas iniciais verificadas para as partidas, em cópias independentes. Validar.ps1 sem argumentos executou somente Offline. A simulação reconheceu as cinco posições com perturbações e pausa inserida, rejeitando trajeto parado, reverso ou incompleto. Não houve teste integrado de boot, teclado, sensor, watchdog, estabilidade prolongada ou paridade visual nesta rodada. Esses testes dependem de uso posterior do PC. Não há resultado A/B real da candidata.

