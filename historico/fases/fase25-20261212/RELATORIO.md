# Sant-VI · Fase 2.5

**Candidata privada c04efd1 · 12 de dezembro de 2026.** O primeiro contraste útil é [01 contra 02](PROTOCOLO-AB.md). O objetivo é retirar trabalho bloqueante da primeira utilização e manter o fluxo de listas. A meta de experiência continua pendente de gameplay. As evidências abaixo distinguem a sessão real anterior, um modelo retrospectivo e ensaios locais sem o título.

## Estado da entrega

- Fonte consolidada na branch local `sant/fase25`, 18 commits além de `9d90fec`. A série linear, o patch, o código em ZIP e o histórico estão em [patches](patches/c04efd1af7bb). A origem é a candidata da Fase 2. A referência histórica `3ebf188` não foi substituída.
- [Binário privado](C:/Sant-VI-dev/fase25-20261212/AB/candidata/bin/vodka.exe), [manifesto](C:/Sant-VI-dev/fase25-20261212/AB/candidata/manifest.json), [validação](evidence/audit.json) e [somas do pacote](evidence/AB.sha256). Há dois conjuntos independentes de executáveis, bibliotecas e shaders. O ambiente local continua fornecendo o título, a referência pós-R4, Python, PowerShell, as funções de coordenação e o SDK Intel já instalado. A Fase 2.5 não precisa do executável nem do cache de uma partida anterior da Fase 2 para jogar.
- DLSS Quality K 1280×720 → 1920×1080, texturas Full, Series X, streaming 2800, Frame Generation e Ray Reconstruction desligados. Permanecem os seis leitores FP32, posições indexadas, publicação agrupada de descritores, `table_page`, proteções RT, janelas com recorte e espera de variantes quad. Não há redução de alcance do RT, mips, LOD, iluminação, sombras ou densidade implementada nesta série.
- Implementações de maior risco têm controles próprios. O perfil escolhido ativa os dois índices de submissão, o limite do relógio, preparação adaptativa, antecipação limitada no bind e encaixe em blocos já mapeados. Mantém `ends128`, blocos superiores de textura de 32 MiB e geometria de 4 MiB. A cópia de controle conserva as opções anteriores.
- O jogo e o Vereda ficaram fechados durante o desenvolvimento. Sem preload do título, alteração de DRS, aquecimento com shaders do jogo, limpeza de dados ou publicação externa.

## 1. Partidas de referência e limites da inferência

As cinco referências lidas foram o [guia de 3ebf188](../runtime-20261211/analise-runs-1952-1959/GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md), o [adendo de upstreams](../runtime-20261211/analise-runs-1952-1959/ADENDO-UPSTREAMS-FASE2.md), o [relatório](../fase2-20261212/RELATORIO.md) e o [protocolo](../fase2-20261212/PROTOCOLO-AB.md) da Fase 2 e o [diagnóstico de campo, em particular a seção 5](../runtime-20261211/analise-runs-1952-1959/DIAGNOSTICO-AB-FASE2.md). O [verificador histórico](check_history.py) reaplica o método aos logs originais. Os perfis têm percursos e durações distintos.

| Sessão histórica | Intervalos | FPS | p95 / p99 ms | Máxima ms | >100 / >500 / >1000 ms | DXGI local / excesso MiB |
|---|---:|---:|---:|---:|---:|---:|
| [01 A30, 3ebf188](evidence/history-000346.json) | 2.356 | 19,26 | 82,15 / 365,25 | 2.340,84 | 65 / 14 / 5 | 7.528 / 465 |
| [02 B30, 9d90fec](evidence/history-001033.json) | 4.271 | 19,49 | 81,29 / 245,68 | 8.257,23 | 126 / 16 / 6 | 7.278 / 197 |
| [03 B40, 9d90fec](evidence/history-001613.json) | 5.005 | 20,88 | 72,03 / 128,46 | 13.763,09 | 72 / 12 / 4 | 7.286 / 213 |
| [09 B30, 9d90fec com trace](evidence/history-005039.json) | 5.238 | 21,70 | 76,98 / 135,93 | 3.984,66 | 103 / 20 / 8 | 7.620 / 553 |

Na 09, 5.235 dos 5.238 intervalos têm Present correspondente. O erro mediano de alinhamento do fim do intervalo ao Present foi de 10 µs. Deslocar um quadro aumentou o erro para mais de 32 ms. A [timeline reprocessada](evidence/timeline09.json) contém 9.251.509 registros e 140.366 perdas. Das 103 pausas acima de 100 ms, 24 não têm wait F2 sobreposto, somam 6,493 s e tampouco coincidem com uma publicação registrada de PSO. A maioria ocorreu perto de leituras acima do orçamento, o que justifica investigar residência. A correlação não identifica paginação.

[União dos tempos de espera](evidence/wait-union.json), com os demais custos fixos. Retirar todas as esperas de PSO explicaria no máximo 39,59 s ou 25,95 FPS nesse recorte. Considerar só as chaves das 88 receitas sempre prontas reduziria a união em 21,87 s e levaria a 23,86 FPS. Ambas as contas ignoram mudança de ordem, realimentação e concorrência. Restam CPU, GPU, trabalho do título, dependências e espera intencional. Não há FPS novo medido.

## 2. P0-A · Primeira utilização de pipelines

### Trabalho por fase e identidade

O [extrator](training.py) confere as descrições e os contêineres por BLAKE3 e os arquivos por SHA-256. O índice contém 83.510 descrições únicas. A [seleção](evidence/selection.json) cruza as fases medidas, recorrência das bases em listas disponíveis e as associações anteriores identificáveis. Identidades de 128 bits distinguem base e quad. Cada linha guarda deslocamentos e digest da descrição, e o runtime confirma os shaders e recalcula a chave. Um catálogo ausente ou uma linha incompatível não autoriza o uso de um PSO inválido.

O [catálogo congelado](adaptive.f2) tem 52 gráficos base, 16 variantes quad e 20 compute. A validação de resolução leu 2.556.674 bytes para as 88 receitas. A seleção limita a leitura e mantém a identidade real do driver. O rótulo de custo do catálogo é um peso de prioridade derivado de custo, fase e recorrência. Os tempos brutos estão na [tabela por chave](evidence/observations09.json).

Duas operações simultâneas do quadro 2917 incluem `17e385993bdb96b278540d33a390d604`, 3.857,272 ms de Create com blob válido, e `881e8773bc9cecc72796a0a226bd3306`, 4.018,416 ms de Create sem blob. Ambas entram no novo conjunto. Somar as duas durações superestimaria a pausa. Leituras de disco por si só não resolvem a criação física pelo driver.

A [fila](src/crates/larp-gpu/src/pipeline/make.rs) separa trabalho especulativo do contador aguardado pela carga. A demanda real tem prioridade. O limite por commit só alcança trabalho em lote ainda não reivindicado, com duas vias elegíveis para progredir mesmo sob pouca memória. O primeiro trabalho acorda inclusive os workers elegíveis. A [antecipação](src/crates/larp-gpu/src/pipeline/make/ahead.rs) usa até duas vias durante a carga e uma no mundo. A fase de tradução pode ceder antes do Create se outra demanda bloquear. Uma chamada já dentro do driver não é cancelável. As variantes quad têm uma trava de tradução própria, distinta da base. Falha especulativa permite tentativa pela demanda normal.

A lista diferida oferece uma pista ao gravar a seleção de pipeline com referência viva. A fila comporta oito dessas pistas e a reserva comporta até quatro objetos. Um bind não conta como uso. O produtor usa tentativa de trava, sem espera pelo compilador. Uma admissão recusada antes do Create pode tentar de novo após 250 ms. Objetos sem uso expiram na manutenção a partir de dois segundos. Um objeto já criado e expirado não reinicia compilações especulativas em ciclo. A demanda continua válida. Não há novas admissões especulativas sem margem de commit e VRAM. Na 09 todas as amostras do trecho útil excederam o alvo. Por isso o principal período disponível para criação continua sendo o carregamento.

### Cobertura e residência

| Seleção para 09 | Receitas | Publicações ≥100 ms | ≥500 ms | ≥1 s |
|---|---:|---:|---:|---:|
| Fase 2 | 63 | 0/39 | 0/19 | 0/7 |
| Fase 2 + chaves inferíveis das três primeiras sessões, 09 reservada | 78 | 1/39 | 1/19 | 1/7 |
| Fase 2.5 treinada também com 09 | 88 | 39/39 | 19/19 | 7/7 |

O [teste de separação](evidence/holdout.json) mostra a limitação de generalização. Dos 22 casos ≥100 ms sem blob inicial, só quatro nomes reaparecem entre os blobs novos dos três percursos anteriores. A presença de um nome não comprova que o objeto estivesse pronto. As chaves inferidas das partidas sem trace continuam hipóteses. O resultado de treino não é uma previsão para outra rota.

O [modelo de residência](shelf_model.py) usa os primeiros pedidos com chave completa e custo de trabalho por receita, duas vias durante a carga, prioridade ordenada por fase e peso, contêineres e tamanhos de blob correspondentes, última amostra DXGI disponível e manutenção em intervalos regulares. A conta é contrafactual. Pressupõe commit suficiente, sem contenção adicional, sem trabalho cancelado e os custos históricos disponíveis de antemão. O início é o registro de oferta do catálogo, com 94,03 s até a criação do DLSS. A última criação do modelo termina aos 40,81 s, ou aos 81,61 s com custos duplicados. A carga real pode fazer outra distribuição. Não inseri uma barreira obrigatória de pré-compilação. Ela sujeitaria a entrada à pior chamada do driver e não cobriria chaves inéditas.

| [Cenário modelado](evidence/shelf-model.json) | ≥100 ms prontos | ≥500 ms prontos | ≥1 s prontos | União potencialmente retirada |
|---|---:|---:|---:|---:|
| Sem descarte, teto de referência | 39 | 19 | 7 | 21,87 s |
| Versão intermediária, metas de 24/8 objetos, manutenção de 1 s | 5 | 5 | 5 | 8,60 s |
| Política final, manutenção de 1 s | 21 | 18 | 7 | 17,87 s |
| Política final, trabalho duplicado, manutenção de 1 s | 21 | 18 | 7 | 17,87 s |
| Política final, manutenção de 2 s | 23 | 19 | 7 | 18,50 s |

A [política final](src/crates/larp-gpu/src/pipeline/make/adaptive.rs) contabiliza o maior entre o payload e 64 KiB, mais contêineres. O pico estimado do modelo foi 16,98 MiB. Esse custo não mede o tamanho privado dos objetos no driver. O limite normal continua em 48 MiB e 128 objetos. Atingido o alvo interno, há redução progressiva até 16 MiB e 64 objetos. No orçamento, 8 MiB e 32 objetos. Com excesso de pelo menos um oitavo do orçamento, 2 MiB e oito objetos. Sem leitura válida ou com menos de 4 GiB de commit disponível, libera tudo que ainda é especulativo. A manutenção é independente do checkpoint do histórico. A liberação COM ocorre fora das travas, no gravador. O custo de recriação pode aumentar sob pressão forte.

### Histórico privado

O [feedback](learn.py) lê até oito sessões B encerradas, compatíveis e com saída bem-sucedida. O formato SANTCOST1 tem versão, identidade de calibração e digest. Separa Create com blob, Create sem blob, tradução, maior espera, primeiro quadro e acerto de retenção. Uma publicação de objeto retido não conta como novo Create. Tradução concluída e adiada preserva seu custo. O treinamento opcional aceita até 96 receitas e grava somente na nova partida. Controle, falhas, sessões abertas ou outra geração são excluídos. Dados corrompidos ou duplicados interrompem o treino. [Teste da biblioteca empacotada](check_training.py) verificou a seleção original e a entrada de uma nova variante quad, com 89 receitas e 17 quad. Não há cópia dos blobs produzidos nas quatro sessões para a imagem inicial.

## 3. P0-B · Submissão, listas e alimentação da GPU

A seção crítica do quadro 2716 levou cerca de 1 µs para adquirir a trava. Há 842,73 ms depois de adquiri-la até o registro. Em 2768 houve 19 listas pendentes e muitas esperas curtas. Em 7036 e 7038 foram observados lotes de 98 chamadas. A medição antiga não decompunha o trabalho dentro dessas regiões.

A [nova leitura de 09](evidence/history-005039.json) encontrou, entre as 24 pausas residuais, 21 quadros com registros de gaps na fila gráfica. Esses registros somam 4,905 s antes do envio e 0,162 s já enfileirados. São somas parciais por fila. O tempo antes do envio pode incluir título, cadência, dependências e trabalho do runtime. Somar todos os chunks de workers daria 7,715 s, mais do que os próprios quadros, por causa do paralelismo. Não atribuí esses valores a tempo recuperável.

**Índice de cópias.** Em [sendprep.rs](src/crates/larp-gpu/src/host/sendprep.rs), o índice de intervalos é montado para planos de pelo menos 128 passos, após três buscas lineares completas. Ordena início e mantém o maior fim acumulado. A busca exclui candidatos impossíveis, repõe a ordem original e volta ao percurso integral em resultados densos. Verificações de sobreposição, escritas e ordem continuam no consumidor normal.

**Escritas em voo.** [host.rs](src/crates/larp-gpu/src/host.rs) evita recompor o índice de intervalos já cobertos pelo mesmo proprietário. A submissão continua retendo a lista, referências e trabalho para o relay. Alteração de dono ou cobertura parcial exige a publicação normal. A fila não ganha permissão para inverter envios.

**Listas diferidas.** O caminho já ativado de gravação diferida foi conservado. O [planejador opcional](src/crates/larp-gpu/src/list/thin/demand.rs) usa custo em chunks para distribuir trabalho e uma busca indexada a partir de 24 pendentes e oito itens na fila. A espera de fechamento mantém reavaliação em 8 ms. As notas preliminares em notes são anteriores à integração. A variante não entra no B principal. Não aumentei a quantidade fixa de workers para esconder esperas do título. Não há evidência de que mais threads reduzam as pausas da sessão 09.

### Ensaios com a revisão final

Doze pares alternados por carga. Medianas em µs por operação, com o recurso desligado e ligado no mesmo binário. Os [dados por par](evidence/rc25-cpu.json) incluem variação e contagem de vitórias. Os tempos abaixo são de partes pequenas do caminho.

| Operação | Sem | Com | Pares mais rápidos com a opção |
|---|---:|---:|---:|
| Dependências de cópias esparsas | 50,359 | 5,737 | 12/12 |
| Dependências densas | 0,266 | 0,275 | 2/12 |
| Cópias curtas | 0,046 | 0,048 | 1/12 |
| Cobertura de escritas já publicada | 39,206 | 7,773 | 12/12 |
| Novo proprietário | 37,547 | 38,457 | 3/12 |
| Promoção com 19 pendentes | 1,097 | 1,132 | 6/12 |
| Promoção com 32 pendentes | 2,204 | 0,967 | 12/12 |
| FIFO em rajadas, até o retorno | 222,15 | 185,85 | 12/12 |
| FIFO em rajadas, até a conclusão | 222,25 | 280,20 | 0/12 |

A melhora do retorno antecipado do FIFO desapareceu na conclusão. O p95 do fim da carga em rajadas aumentou de 14,3 para 96,35 µs. `SUBMIT_AHEAD` continua desligado. A execução com as duas configurações preservou a ordem dos comandos de GPU. O ganho com os índices depende da incidência real de consultas esparsas e escritas recobertas. Há custo nos casos curtos e com novo dono. O diagnóstico não permite converter essas medianas em milissegundos por quadro.

A [bancada de listas do convidado](src/crates/larp-gpu/src/list/wait_tests.rs) exercitou 288 lotes, 98 escritas por lista, destino comum, buffers e relay reais. Quatro repetições alternadas, 12 lotes de cada tamanho por processo. Medianas até o término, incluindo o primeiro lote, para as opções de índices e encaixe desligadas/ligadas na candidata. Duas listas deram 136,5 / 120,5 µs, 19 deram 441 / 426 µs, 32 deram 2.096 / 2.090 µs. O pior lote com 19 listas passou de 2.246 para 2.950 µs. Não há ganho robusto demonstrado para listas reais do título. O teste antigo `wait32` substituía a tabela de funções de uma lista diferida por uma tabela imediata. A falha também ocorreu no controle. O teste foi repetido no caminho imediato e a cobertura diferida foi feita separadamente, sem essa substituição indevida.

### Instrumentação

O perfil 04 separa promoção, procura, assistência, espera, trava de tabela, planejamento, dependências, manutenção, snapshots, uploads, envio, publicação em voo e sincronização. [submitzones.rs](src/crates/larp-gpu/src/submitzones.rs), [queue.rs](src/crates/larp-gpu/src/queue.rs), [heapfeed.rs](src/crates/larp-gpu/src/heapfeed.rs) e [thin.rs](src/crates/larp-gpu/src/list/thin.rs) preservam chamadas e vínculos. O relógio da GPU é interpretado pela frequência da fila. O tempo de uma chamada de sinalização do host não informa o instante de conclusão da GPU.

A [timeline V2](src/crates/larp-gpu/src/timeline.rs) amplia o canal de 8.192 para 65.536 mensagens, agrupa até 1.024 entradas por rodada do escritor, mantém 14 campos TSV e deixa a formatação fora dos produtores. O encerramento espera até dois segundos pela confirmação do flush. O escritor registra perdas e o status de flush.

O [teste de rajada](evidence/clock25.json) reproduziu o pico observado com seis produtores e 24 lotes de 11.949 eventos, total de 286.776 por execução. Oito pares alternados. A mediana das perdas caiu de 63.199,5 para zero, com zero em todas as oito execuções V2. Duração mediana de 238,736 para 239,907 ms. A mediana do p99 de trabalho por produtor subiu de 556,5 para 577,5 µs. A gravação de mais eventos tem custo e o 04 ainda pode perder dados.

## 4. P0-C · Memória e integridade dos recursos

No pico de 09, 7.620 MiB locais para orçamento de 7.067 MiB e alvo de 6.626 MiB. Dos 462 MiB livres, 301 já pertenciam aos heaps de texturas. Devolver toda a folga ainda deixaria 91 MiB acima do orçamento e 532 MiB acima do alvo. Os 1.185 MiB livres mais tarde pertencem a outro instante. A análise separa fragmentação de conjunto vivo e não soma reservas virtuais com uso físico.

**Geometria.** O primeiro ensaio de encaixe fabricava máscaras de ocupação que não podiam existir no alocador. Desconsiderei esse número, inclusive a seção GEOM_PACK do material preliminar. A [bancada corrigida](src/crates/larp-gpu/src/pieces/placement_test.rs) começa com 96 alocações, libera peças reais, espera 2,05 s pela expiração, respeita a fence de mapeamento e verifica 64 MiB byte a byte, incluindo sobreviventes e novas escritas. A VA do buffer é conferida depois das cópias. São quatro repetições de cada modo por organização de heaps, unidades de 256 bytes, chunks de 4 MiB.

| Modo | Blocos mapeados em MiB | Local DXGI em MiB | Até o mapeamento em µs | Cópia em µs |
|---|---:|---:|---:|---:|
| Compartilhado, primeiro vão | 96 | 244,375 | 182 | 465 |
| Compartilhado, encaixe 1 | 64 | 244,375 | 13,5 | 484,5 |
| Compartilhado, packed | 64 | 244,375 | 13 | 429,5 |
| Separado, primeiro vão | 96 | 212,375 | 1.097 | 440,5 |
| Separado, encaixe 1 | 64 | 196,375 | 16,5 | 528,5 |
| Separado, packed | 64 | 196,375 | 16,5 | 463 |

Decidi promover a opção 22 da Fase 2, `HELD_FIT=1`, por evitar remapear memória em buracos quando já há espaço respaldado, mantendo a política de heaps do controle. O custo mediano só de escolher as 16 novas posições subiu de 11 para 13,5 µs. O tempo até o mapeamento inclui essa escolha. Não houve redução de DXGI no arranjo principal. `packed` avalia até 128 candidatos em até 12 buffers e considera chunks vivos e ociosos. Neste ensaio empatou em ocupação com o modo 1. O custo de busca entre muitos buffers permanece sem validação em jogo. O modo 10 o isola.

**Texturas.** A [compactação adaptativa](src/crates/larp-gpu/src/texheap/adaptive.rs) acompanha o vínculo com o heap e procura evacuar blocos inteiros. Exige cobertura de contagem e bytes, evita crescimento recente, percorre páginas rotativas de candidatos, usa tentativa de trava, recuo e limites de trabalho. A seleção nativa foi ajustada para não ficar presa aos 32 primeiros blocos inelegíveis. São até 8 MiB e 12 texturas por movimento. A referência antiga é preservada até que a cópia e as dependências permitam a troca. O caminho de dados mantidos em cache revalida o proprietário após a conclusão.

O ensaio D3D12 final liberou 16 MiB de um grupo de 64 MiB por formato na primeira compactação. No retorno, a reserva atingiu 96 MiB nos dois braços, com cauda de 80 contra 48 MiB. Em quatro pares e quatro ciclos por formato, as medianas por ciclo passaram de 1,817 para 3,269 ms em BC7 e de 2,089 para 3,948 ms em RGBA8. O pico local na volta foi o mesmo. O teste cobre posicionamento e leitura na GPU, sem simular toda a publicação concorrente de descritores. A opção 15 anterior e o novo 07 permanecem fora da configuração normal.

**Segregação e movimentação.** A [variante de realocação](src/crates/larp-gpu/src/sparse/relocate.rs) usa heaps de geometria com até 8 MiB vivos, destinos mais cheios, preservação da VA e ordenação COPY → graphics → COPY. Adia durante crescimento e abaixo do alvo. A reserva adaptativa permite reciclar um heap vazio entre classes compatíveis. O contraste combinado 08 é experimental. Nos [seis pares de memória](evidence/memory-ab.json), a capacidade passou de 512 MiB com ends128 compartilhado para 528 com separação só de RT, 464 com split e 400 com split e movimento adaptativo. A movimentação em si levou 5,30 ms medianos para 16 MiB no ensaio com movimentação. A verificação de 80 MiB e VA passou. A bancada chama a preparação diretamente e aguarda as fences. O custo de mover é separado do ciclo de recriação. Não atribuí 112 MiB à rota real.

**Demais experimentos da Fase 2.** O contraste 16 com `ends64` reduziu 64 MiB de capacidade no cenário misto, com aumento de 4,256 para 6,718 ms no ciclo. Na mesma bancada, a opção 23, chunks de 1 MiB com movimento, empatou em reserva final com 4 MiB e adicionou granularidade de mapas. As opções 24, 25 e 26 são os contrastes de RT isolado, split e movimento. No modo antigo de movimento, a capacidade foi 416 MiB, com 7,727 ms no ciclo. Não há fundamento suficiente para generalizar a segregação.

Os [587 eventos de objetos](evidence/texture_objects.json) incluem 315 com twin. O tamanho indicado pelo objeto de origem não estabelece a ocupação física simultânea de seus twins. O scratch de stencil somou apenas 2,13 MiB em capacidades de criação registradas. A opção 27 passou na bancada de sobrescrita, mas não explica o pico. As opções 28 e 29 não foram ativadas. Os 802 MiB de cópias do título não estão todos demonstrados como redundantes. Usos sem tamanho e visibilidade das escritas impedem cortar por endereço sem prova. Os 569 MiB de alias não foram identificados como espaço inativo recuperável. Mudar inicialização traz custo e incerteza de conteúdo. Os 943 MiB sem pool incluem runtime, driver, DLSS, swap chain, pipelines e descritores. Não é uma categoria única de alocações órfãs. Nenhum desses saldos foi creditado como economia. O [ensaio adicional de scratch](evidence/scratch-ab.json) reduziu a reserva de 136 para 40 MiB em um estágio, mas no crescimento posterior exigiu oito alocações e a mediana até a fence subiu de 2,348 para 9,455 ms. Ficou no 11.

**Meta de 1,0–1,5 GiB.** Continua aberta. Não há prova de duplicação física entre streaming e objetos de textura que justifique eliminar um deles. Nem a redução sintética de blocos nem a soma de ensaios incompatíveis demonstra margem em jogo.

## 5. Integridade e cadência

O registro de 72 bytes em B40 vem do momento em que um proprietário GPU assumiu um intervalo que já tinha espelho. Esse evento sozinho não demonstra leitura mista de 72 bytes. [shadow.rs](src/crates/larp-gpu/src/shadow.rs) registra `window_takeover` com intervalo e alcance observado. A busca agora considera espelhos maiores que a grade de 4 MiB. A proposta de remover o espelho antigo foi retirada. O diretório de endereços brutos poderia continuar ligado à versão anterior. A proteção de recorte da Fase 2 permanece, inclusive a preservação do caminho original se não for possível acomodar uma vista sem limite. O caso residual de leitura mista requer teste visual e conferência de acessos. Não há promessa de correção de todos os acessos mistos.

O campo `frame_rate` fica em 0x660. Os testes de configuração em [HLE](src/crates/larp-hle/src/settings.rs) verificaram 30, 40 e 60, preservando os demais bytes. Não foi encontrado consumidor demonstrado de `desired_fps` em 0x49c. Esse campo permaneceu intacto. O [relógio de eventos](src/crates/larp-gpu/src/frame.rs) escolhe o maior entre o intervalo pedido e o período mínimo do perfil. Os 16.667 µs de B40 tornam-se 25.000 µs no relógio, mesmo após reaplicações. Pedidos de 50.000 µs seguem em 50.000 µs. O teste com eventos reais em processo isolado cobriu três perfis, cinco rodadas por perfil e cinco ticks por rodada, reinícios e atraso deliberado. Não foi alterado o relógio geral da simulação. Timeouts, variação do scheduler, frames atrasados e alterações de velocidade, entrada ou áudio exigem verificação no título.

## 6. Revisões, regressões e escopo da validação

A [Sant-VI 2.5 · auditoria técnica independente pelo Astra 6.3](t3-thread://v2/79221cad-83d0-4e59-bafa-e13870f77ee2/thread:delegated-task:command%3Amcp%3A8dd8b4eb-0905-4384-811f-1a226ab30671%3Adelegate-task%3A9c536b26-3fc3-4e81-afc8-2ebb3a22b379) examinou a integração até `dd62015`. A [Sant-VI 2.5 · reconferência final de PSOs e sincronização pelo Astra 6.3](t3-thread://v2/79221cad-83d0-4e59-bafa-e13870f77ee2/thread:delegated-task:command%3Amcp%3A8dd8b4eb-0905-4384-811f-1a226ab30671%3Adelegate-task%3A388281ec-25f5-4c6a-9ada-536521a17873) cobriu o delta até `6338297`. As duas revisões foram estáticas. Os commits locais `f1ed3ab` e `c04efd1` são posteriores e passaram pela verificação de integração e pelos testes descritos aqui.

| Problema destacado | Tratamento |
|---|---|
| Diretório de endereços poderia reter um espelho retirado | Retirada a opção de desacoplar. Diagnóstico de takeover separado e alcance corrigido para espelhos maiores. |
| Trabalho solicitado podia esperar indefinidamente por commit | Limitação antecipada do lote, sem reter o pedido. Despertar dos workers elegíveis na transição de fila vazia. |
| Ensaio de geometria sem lastro real e fence opcional | Refeito com alocações e expiração reais. A bancada exige a variável da fence antes de criar o dispositivo. |
| Descarte dependia da sujeira do histórico | Manutenção própria, acionada no sweep pelo gravador. O teste espera o retorno do escritor e reutiliza o mesmo sinalizador. |
| Tradução quad concorrente, tradução adiada perdida, tentativas duplas | Trava independente, maior custo de tradução preservado e contagem de Create físico. |
| Candidatos inelegíveis bloqueavam a fila de texturas | Paginação e rotação nativas, com classificação por ocupação dentro da página. |
| Quatro binds sem consumo podiam bloquear os seguintes | Expiração, recuo e nova admissão no mesmo objeto para previsões recusadas antes de Create. |

O compilador Rust 1.98.1 gerou a release x64 de forma local, com Cargo em modo offline e dependências travadas. SHA-256 da candidata `01aeac7fd9c03f8f7db258f1d45cc44ec7d57c5eb87ba55afcef05ba64cb4cdd`. O controle conserva `fe5f93380032a9294e29b722a322386dfbc1aa30403638e357f5fbe50aa58f7a`. O executável de testes é separado. A comparação da release verifica PE, ID incorporado, módulos de produção, ausência dos caminhos de teste conhecidos, assinaturas e ABI dos seis leitores de RT e 176 arquivos de substituição. O controle fornece os bytes originais inclusive quando a recompilação só mudou o fim de linha dos metadados. O [código arquivado](patches/c04efd1af7bb/fonte-c04efd1.zip) contém os 948 arquivos rastreados. Aplicar o patch em índice temporário reproduziu a árvore Git.

A [execução da revisão final](logs/rc25-20261212-020919.log) contém 319 testes ativos da GPU aprovados e 40 marcados para execução separada, além de 56 execuções adicionais selecionadas antes dos replays de PSO. Essas 56 incluem repetições da mesma função em processos ou perfis distintos. O [tradutor](logs/suites25-20261212-014322.log) passou em 141 testes unitários e oito de integração. Os sete ignorados ficaram separados. Os 62 arquivos do tradutor permaneceram idênticos à Fase 2. Os [três testes do campo de frame rate](logs/hint25-20261212-014711.log) passaram em processos separados. A suíte não equivale a rodar o jogo ou validar sua imagem.

A [matriz de resultados brutos](evidence/rc25-raw.json) reúne geometria, lotes, relógios e texturas. O log associado também cobre padrões de cópia, RT composto, residência, posições, descritores, staging e readback. O controle de pressão de memória usa telemetria injetada no processo de teste. O replay usa HLSL sintético e um dispositivo D3D12 dedicado. Ele substitui o construtor de shaders do título e não exercita a criação gráfica quad completa. Resolução das receitas reais, disputa da tradução quad, leitura de bytes e execução de PSOs gerados são testes complementares. Nenhum deles demonstra paridade visual em gameplay.

## 7. Replays finais de PSO

Os [resultados consolidados](evidence/results.json) e a [planilha de contrastes](evidence/pares.csv) separam as execuções. As duas primeiras colunas numéricas abaixo são medianas da soma das esperas do primeiro percurso em cada repetição. O p99 é a mediana do percentil das esperas individuais de cada repetição. Os tempos estão em ms e descrevem processos D3D12 isolados. As rodadas alternaram a ordem. Cada par usou entradas sintéticas idênticas entre os braços e cópias privadas. O estado global do driver não foi limpo. Há repetição de entradas entre baterias de revisão, portanto não interprete uma execução como prova de cache frio do driver.

| [Fase 2 e 2.5, 24 pedidos](evidence/fullrc25/pairs.jsonl) | Espera A | Espera B | p99 A / B | Pares com espera menor em B |
|---|---:|---:|---:|---:|
| Mesma seleção, 20 acertos previstos em cada braço | 188,53 | 173,54 | 53,38 / 49,27 | 6/6 |
| Seleção deliberada de quatro contra 20 acertos | 938,27 | 166,97 | 59,06 / 45,40 | 6/6 |
| Mesmo contraste com os 24 blobs existentes | 711,69 | 109,54 | 92,19 / 32,75 | 6/6 |
| Sem antecedência de preparação | 747,03 | 705,28 | 39,81 / 39,21 | 5/6 |

O maior efeito foi induzido pelo número de chaves acertadas. Com cobertura igual, a diferença foi de cerca de 15 ms no conjunto. Uma bateria anterior nessa mesma família de testes encontrou 163,72 e 160,33 ms, três vitórias em seis. A variabilidade impede extrapolar o efeito menor. A validação extra injetou recusa de blob com HRESULT 0x80070057, falha de Create especulativo, pedidos concorrentes e memória desconhecida. Os resultados lidos na GPU coincidiram. O ensaio com memória desconhecida admitiu zero objetos antecipados.

| [Pistas de bind no mesmo binário, 12 pedidos](evidence/bindrc25/pairs.jsonl) | Sem pista | Com pista | p99 sem / com | Pares com espera menor |
|---|---:|---:|---:|---:|
| Demanda imediata | 250,16 | 251,11 | 35,16 / 37,66 | 3/6 |
| 33 ms antes da demanda | 255,64 | 203,33 | 37,35 / 32,82 | 6/6 |
| 160 ms antes da demanda | 246,77 | 136,34 | 33,96 / 34,30 | 6/6 |

A cauda individual pode piorar mesmo com ganho na soma. A antecedência real depende do título e do estado da fila. O atalho opcional 09 permite separar esse efeito. Nos [três testes de rotação](evidence/turnrc25), quatro reservas não consumidas expiraram e as quatro pistas antes recusadas puderam entrar. O primeiro grupo exigiu quatro recargas na demanda. A janela de expiração de dois segundos é uma decisão de engenharia e terá de ser confrontada com o tempo entre seleção e draw.

Nos [ensaios de pressão tardia](evidence/laterc25), três pares começaram com 24 objetos retidos e histórico limpo. A pressão severa liberou 16 gradualmente e manteve oito. Houve 12 recargas. A espera mediana subiu de 142,03 para 290,30 ms. Em outros dois pares, com 68 objetos retidos, o mesmo gravador passou por 64 → 32 → 8 → 0, inclusive quando perdeu a leitura de memória. Reconstituir 64 objetos elevou a mediana de 159,55 para 735,32 ms. O último estágio é uma salvaguarda para indisponibilidade de leitura e não deve se tornar o regime normal. A redução dos bytes estimados de PSO não resolve o conjunto vivo de texturas e geometria.

## 8. Riscos e próximas verificações

1. **Travamentos e cauda.** A rota reservada mostrou cobertura muito baixa com os dados anteriores. Um pipeline novo ou um Create longo já em curso ainda pode bloquear um draw. Comparar tempo de carga, pausas, chaves perdidas, candidatas não admitidas e reconstruções após descarte.
2. **Alimentação da GPU.** O ganho em buscas esparsas não explica por si só os 842 ms anteriores ao registro. Priorizar o estágio medido em 04. Distinguir demanda legítima do título, espera por evento, promoção, fila de compilação, manutenção, upload e trabalho do driver.
3. **VRAM.** A economia local líquida procurada permanece sem comprovação. Capturar o conjunto vivo por proprietário e o retorno ao mesmo bairro. Se as recargas dominarem a cauda, o descarte deve ser reavaliado. Não habilitar compactação e movimentação simultaneamente por padrão.
4. **Imagem e velocidade.** A validação de bytes, assinaturas, dispositivos e ordem não cobre cintilação, reflexos, LOD ou física numa partida real. Conferir também áudio e entrada em transições e após as pausas. Guardar evidência de qualquer sobreposição mista.
5. **Aceitação operacional.** Ainda não foram demonstrados zero congelamentos de segundos, 30 FPS sustentados, 40/60 FPS, estabilidade prolongada ou margem de DXGI. O procedimento recomendado é o [protocolo curto](PROTOCOLO-AB.md). A geração de quadros fica desligada.

## 9. Reprodução

O [roteiro local](reproduzir.ps1) usa o diretório real de trabalho e o runner isolado. Em PowerShell 7.5, `.\reproduzir.ps1 Seco` confere pacote e controles sem iniciar uma partida. `Historico` refaz a leitura das quatro partidas anteriores, o modelo e os resumos dos logs. `Testes` recompila o runner de testes sob a fila única, usa nomes novos e repete a matriz principal, as cargas de pressão e os contrastes de PSOs. `Analisar` lê partidas válidas já encerradas da Fase 2.5. O suporte permanece no diretório privado e depende dos caminhos locais de compilação e das referências preservadas.

Os [resultados completos](evidence/results.json) discriminam medianas e extremos nas matrizes principais. Os dados de cada par estão nos arquivos JSON e JSONL vinculados acima. O SHA-256 da imagem inicial é `12e39879877923884be573a0f061a646eb6c7d2664b45a6872220747363acee0`. A comparação do estado inicial é obrigatória antes da cópia. Para repetir a análise em outra data, conservar também o driver, a imagem correspondente e as versões das ferramentas.

### Fechamento do pacote

O [registro do modo seco](evidence/dry.json) confirma os quatro atalhos principais e as dez opções. Foram conferidos 408 arquivos, incluindo o executável, as cargas auxiliares, as bibliotecas, as receitas e os atalhos. O manifesto tem SHA-256 `524b86f2bd41968e82f4e94a8949b70ea72b375cd4f4eaf61afcdbb8c88aef6d`. O inventário do pacote antigo conservou os 415 arquivos. A conferência da imagem inicial encontrou 3.736 blobs íntegros e os 25.946 cabeçalhos VSH1 previstos. Os hashes dos dois bancos DRS permaneceram iguais aos anteriores. Nenhuma pasta de partida da Fase 2.5 foi criada pelo modo seco.

O [registro de preservação](evidence/preserved.json) confronta o inventário inicial de cada uma das quatro sessões com a referência, o estado final de dados e cache com os hashes gravados no encerramento e os logs usados na análise com os respectivos registros. A timeline de 09 também é confrontada por SHA-256. O pacote é local e não acompanha cópias do título.
