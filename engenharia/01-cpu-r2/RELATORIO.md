# Sant-VI · Frente 01 · Revisão complementar offline

## Decisão proposta

Encaminhar somente **ed6e32966383067ad6b8753065082a1a40dc76cf** à coordenação. Os resultados de CPU sustentam manter os caminhos de envio do controle e não justificam promover uma otimização. Nenhum FPS foi medido nesta revisão. Não foi instalado, publicado ou aberto o jogo. A decisão de avanço continua com a coordenação.

[Checkpoint](CHECKPOINT.md) · [Suíte](SUITE.md) · [Auditoria recebida](../auditoria-01-16f9076/AUDITORIA.md) · [Relatório anterior](../01-cpu/RELATORIO.md)

### Isolamento

Entrada da frente e baseline **0175fa27aa00da84991a54cf769c4db64be707a0**, árvore db53b8fe28f923718b2b059567ffb86a0123dddf. A revisão recebida para auditoria foi 16f90766cf7bcb0492933dba9bd39cab42c19b26. Mantive os 330 arquivos do manifesto, os ramos anteriores e a árvore independente do Reflex. [Ambiente](evidence/environment.txt) com Ryzen 5 8400F, 6C/12T, 32 GB, RTX 5060 Ti e driver 32.0.16.2140. Trabalho privado no S, processo Idle, compilação em série, cache Cargo offline, no máximo três threads de ensaio. As leituras históricas durante a compilação tiveram limitação adicional. A máquina continuou em uso.

A base sant/01-base preserva o commit de UI 2a56c7d e reaplica dfc0502 como ed6e329, mantendo autoria e menção à Vodka ad61e457. O primeiro oculta First Person do F10, textos e configuração do launcher e mantém o estado privado para câmera, F7 e migração. A aposentadoria da view usa o objeto host retido para identificar o tipo antes da limpeza, inclusive o deslocamento, e da devolução do slot. O teste de classificação é simulado. Não exercita GetDesc ou heap real.

A árvore e4fc81593fdb9236e58c235c6fd9900c891f9195 é a aplicação exata desses dois patches. Mesmo em relação a 16f9076, o diff restante está restrito à retirada do trabalho experimental. A verificação compara blobs inteiros de queue, thin, cardzones, renderopt, descriptor, host, heapfeed e lib com a entrada e compara o prefixo de descriptor/host até null_for, incluindo os locks e o registro de alterações. Retornam BTreeSet e HashSet originais, sem marcas por inserção ou seleção de representação. Não se calcula o maior horário de fechamento. Não há sonda, fold64 nem índice no executável base. Essa é uma garantia sobre o código removido. A compilação completa pode variar com a disposição do binário, e a correção de segurança tem seu próprio custo.

O controle 01 B segue com REFILL, COPY_ORDER, WATCH_SWEEP, PIN_CACHE e FRONTIER 640. WATCH_BATCH, EMPTY_BLOCK, FIT, COPY_ISLANDS, BIND_RUNS, FEED_INDEX, FAMILIES, UMAD e ISSUE ficam desligados. Sem alteração de cadência, prioridade, espera corretiva, barreira, geometria, textura, iluminação, RT, leitor de tiles, tradutor, pager ou cache. Permanecem Series X, 1080p, DLSS Qualidade K 2/3, 40 FPS, Full, iluminação alta, reflexos médios, RT FP32 indexado, alias tiled, páginas staged, 64 MiB, Boost e FG/RR/Frame Warp desligados. O inventário identifica a seed de 26.050 traduções e 5.627 blobs. Nenhum uso dos caches ou do INI pessoais.

## O que ainda limita a produção

Na 3.2, B, UI2, UIW, U e I somaram 19.200 quadros nos 138 blocos limpos. Os 27,32 FPS de referência representam 36,60 ms por quadro, dos quais 27,67 na fila e 6,81 sem envio dentro dos 8,82 de intervalo. Faltam 3,27 ms para 30 e 11,60 para 40. O primeiro marco exigiria recuperar 48% da parcela sem envio se nenhuma outra duração mudasse. Mesmo retirar integralmente essa parcela por aritmética daria 33,57 FPS. A própria fila já excede 25 ms. Os números não são previsão de ganho.

[blocking.py](blocking.py) casa o fim, número de quadros e tempo médio de Execute de cada bloco com o relatório de framewaits. A espera bloqueante por evento de quadro ocupou em média 0,378 ms, mediana de bloco zero. Só seis blocos superaram 1 ms em média. Retirando esses seis apenas como sensibilidade, a espera fica em 0,029 ms e a parcela sem envio em 6,733 ms. Os quatro casos acima de 6 ms combinam tempos de fila entre 13,88 e 21,46 ms. Esses picos merecem classificação de trecho e cadência ao estudar cauda. Essa espera específica raramente explica a falta sustentada de lotes. Sleep agregado mistura threads e não autoriza encurtar esperas. [Resultados e blocos](evidence/blocking.json).

### Como se vinculou cada intervalo

Os rastros históricos de outra revisão usam 2.168 e 2.118 quadros estáveis nos recortes originais. Foram preservados os vínculos de gpu_list, gap e send_groups da primeira análise. Tempo mínimo comum a todas as calibrações possíveis entre início e fim de send_groups, corte por quadro e união antes da divisão. Em [producer.py](producer.py), para cada chamada completa, exigem-se todos os índices thin_back, a tradução até o fechamento sem reutilização intermediária, o número de listas e a contenção de thin em Execute. O último close do host na mesma thread precisa estar contido no trecho final para identificar a lista host desde o último reset. O contador de perdas é conferido nas linhas usadas. Há CSV por janela em [diagnóstico](evidence/s3-diag-pre.csv) e [rua](evidence/s3-rua-pre.csv).

O início de tradução do último trecho que contém CLOSE prova que o comando já foi entregue até aquele instante. Não revela quando o produtor o escreveu, quando retornou de hand_over ou há quanto tempo aguardava execução. O fim do trecho ainda precede a publicação de done. Não se converte uma lacuna sem tradução em ociosidade provada. A medição de RT considera somente rt_record pelo ID da lista do lote, podendo se sobrepor a tradução.

[Diagnóstico](evidence/s3-diag-producer.json) · [Rua](evidence/s3-rua-producer.json) · [Gráfico das listas identificadas](producao.html)

| Medida em ms por quadro | Diagnóstico | Rua |
|---|---:|---:|
| Lacuna da chamada completa, ID positivo | 4,352 | 4,130 |
| Antes de Execute, ID positivo | 2,681 | 2,620 |
| Sem tradução desse lote nessa parcela | 1,863 | 1,835 |
| Tradução desse lote nessa parcela | 0,818 | 0,785 |
| Tradução da lista que termina por último | 0,242 | 0,258 |
| Após o início de todos os trechos finais, ainda antes de Execute | 0,0016 | 0,0012 |
| Entre entrada em Execute e thin | 0,00064 | 0,00064 |
| Lacuna da chamada completa, ID zero | 7,724 | 7,820 |
| Antes de Execute, ID zero | 5,460 | 5,418 |
| Sem tradução desse lote nessa parcela | 4,151 | 4,113 |
| Antes de Execute, todas as chamadas completas | 8,141 | 8,038 |

As linhas incluem subconjuntos. Os valores de ID zero ficam um pouco abaixo da auditoria que incluiu também chamadas incompletas. A identificação de host confere em todo o tempo anterior de ID positivo. Na parte anterior dessas listas, 1.265 e 1.193 chamadas têm mediana de 3,59 e 3,57 ms por chamada afetada, p95 de 11,38 e 11,86 ms e máximo de 16,51 e 22,05 ms. Janelas cruzando intervalos de quadro podem ter vários registros no CSV. A estatística por chamada os reúne.

A passagem da entrada de Execute até a drenagem tem espaço direto ínfimo. Nas duas sessões, cerca de 70% da parcela anterior identificada transcorre sem trecho de tradução ativo do lote. Mesmo acelerar em 50% todo o tempo sobreposto de tradução do mesmo lote antes de Execute daria apenas 0,41 e 0,39 ms no modelo linear para esse subconjunto. A ausência de atividade do lote ainda pode envolver dependências externas, gravação, espera por trabalho ou threads prontas sem CPU. Não há relógio de publicação do título no rastro antigo. Tampouco se pode concluir que a tradução começou assim que os dados ficaram prontos.

### Trabalho de outras chamadas

[competition.py](competition.py) faz uma segunda leitura, reconstrói todos os trechos por back até thin_back e varre os limites dos intervalos. O ID de chamada de timeline cresce por fetch_add na entrada. Aqui posterior significa ID de chamada maior. A identificação é retrospectiva e não estava disponível para a fila antes de Execute. Para cada janela a contagem de todos os trechos inclui também os sem vínculo. As uniões do lote e da parcela anterior coincidiram com a outra análise até a sexta decimal em ms. [Diagnóstico](evidence/s3-diag-competition.json) e [rua](evidence/s3-rua-competition.json).

| Dentro da parcela anterior de ID positivo, ms por quadro | Diagnóstico | Rua |
|---|---:|---:|
| Tradução do lote presente | 0,818 | 0,785 |
| Somente tradução de chamadas posteriores | 1,300 | 1,365 |
| Nenhuma tradução registrada | 0,563 | 0,471 |
| Dos trechos só de chamadas posteriores, pelo menos seis simultâneos | 0,224 | 0,223 |

Nenhuma das janelas estudadas começa antes da primeira tradução do seu lote. A dificuldade é avançar um lote que já começou. Os seis tradutores ativos por configuração não implicam seis ocupados no momento necessário. Há também tradução pela thread que reivindica trabalho. Um trecho é tempo decorrido e pode incluir suspensão. Considerando inclusive ID zero, o caso com seis ou mais trechos de chamadas posteriores e nenhum do próprio lote soma 0,905 e 0,847 ms. Ele é relevante para investigação. Adiar os outros lotes pode transferir a lacuna ao envio seguinte e ainda não se sabe se existia trecho pronto do lote certo. Portanto as medidas não autorizam uma política por idade, um produtor em +2 como no conceito do Clancy ou a supressão de trabalho adiantado. Os 384 words por trecho e os seis tradutores permanecem.

A alternativa estrutural considerada foi priorizar a continuação de uma gravação já iniciada quando os seis workers estiverem ocupados. Ela só faria diferença se o trecho aguardasse em READY, com a gravação necessária distinguível antes de Execute. O rastro não tem timestamps de enqueue, de início da execução pelo escalonador ou da espera do produtor por prefixos. Reduzir o tamanho dos trechos também eleva frequência de travas, movimentação e notificação. A passagem entre Execute e thin e o pequeno espaço depois da tradução concluída não sustentam um caminho especial de envio de lote pronto. Não há prova de independência que permita antecipar o prefixo antes da chamada do título. Mantêm-se os cortes, dependências e proteções do controle.

A prova de maior valor é comparar o último fechamento pelo produtor, o começo de Execute e a parcela de espera em for_external por geração de lista. Se houver espera por trabalho já entregue, coletar enfileiramento e início por trecho, com identificação da fila e da thread que fez a tradução. Se prevalecer tempo antes de entregar o trecho, investigar dependências do produtor e disputa nos métodos que gravam e publicam recursos. Durante uma coleta posterior, contar marcas, distintos por drenagem e únicos por quadro por heap. A sonda opcional foi isolada na linha sant/01-lab-r2 em e45eed76d986e9ba9c02b23d265d07e1f5ff79c6. Não há dependência da sonda para promover a base enxuta.

### Desenho da comparação corrigida

[Gerador](generate.py) e [ensaio](cross.rs). Em cada sessão, quatro quadros dos quantis e as mesmas rajadas de comandos da bancada anterior. A ordem por lista e as fronteiras por chamada vêm das capturas. São simulados o agrupamento em produtor e dois leitores, o custo auxiliar, o mapeamento de endereços, as mudanças de estado e a frequência de publicação. Os dados de registro são particionados entre as três funções, com tráfego sequencial idêntico entre braços. O passo varia no índice da view e do conjunto publicado. O ensaio mede esse componente misturado ao tráfego de registros e não muda simultaneamente o endereço físico desse tráfego. Não reproduz D3D, escalonamento do título ou relógios de jogo.

| Fator | Níveis |
|---|---|
| Passo entre slots publicados | 1 e 64 slots de 32 bytes |
| Cardinalidade global em quatro quadros | 48 (32 + 8 + 8) e 3.072 (1.024 por função) |
| Frequência produtor, leitor | 1/8 e 1/32, ou 1/32 e 1/128 |
| Concorrência | 1 thread serial e 3 threads com conjuntos e travas compartilhados |
| Comparação contra Single e conjuntos originais | A/A, índice, fold64, ambos |

O endereço depende do ordinal da atualização após a seleção de frequência. Cada faixa cabe sem alias em 606.782 slots. Os braços exercitam as travas reais de Made, o protocolo original de registros e os conjuntos de bits da bancada. O controle modela a mutação dos dois conjuntos originais, sem o espelho D3D e sem omitir chamadas por filtros de produção. Uma barreira antes e outra depois de drenar evitam misturar chamadas. Os vetores ordenados e o conjunto vivo são comparados, inclusive transições de remoção, reescrita e reutilização. São alterações simuladas, sem estimativa da taxa de marcas reais. Ordem intercalada, aquecimento fora da medição, 16 pares AB/BA por célula. A unidade é µs por quadro modelado, diferença A menos B, positivo favorável ao experimento. Com 16 pares p95 e p99 empíricos coincidem com o máximo. Os quatro quadros repetidos de uma sessão não são réplicas de gameplay.

### Resultados locais e limite da extrapolação

[2.048 pares brutos](evidence/cross.csv) e [128 células](evidence/pairs.csv). Com 16.384 posições físicas sequenciais por função, medianas A/A de −8,88 a +9,49 µs. Na simulação com três threads e maior frequência, o índice isolado poupou de 98,53 a 487,83 µs e o conjunto com fold64 de 187,88 a 561,95 µs. Com menor frequência, o conjunto poupou de 21,96 a 72,18 µs. Com uma thread e maior frequência, fold64 isolado perdeu de 5,43 a 15,90 µs. Os números têm o tráfego artificial do modelo. A configuração do jogo permanece a original.

O sinal positivo contrariou o caso adverso da auditoria. Para verificar se dependia do tráfego de registros, [stride.py](stride.py) criou outro executável, mantendo **256 posições físicas distintas por função** tanto no passo 1 quanto no 64, cruzados novamente com passo publicado e cardinalidade. Mesma frequência alta, três threads. Esse binário concentra todas as variações físicas na mesma compilação. Com passo 64 todas as posições de uma função disputam a mesma faixa do protocolo original de leitura e escrita. As funções têm partições separadas de dados, alinhadas de modo a provocar colisão na metainformação. [1.024 pares](evidence/stride.csv) · [64 células](evidence/stride-summary.csv).

| Rua, passo publicado de 2 KiB | Slots publicados | Passo físico | A/A µs | Só índice µs | Combinado µs | Vitórias do combinado |
|---|---:|---:|---:|---:|---:|---:|
| Mais repetição | 48 | 32 B | −2,03 | −170,29 | −88,14 | 0/16 |
| Mais repetição | 48 | 2 KiB | +0,96 | −311,54 | −292,50 | 0/16 |
| Mais posições | 3.072 | 32 B | +4,95 | +248,31 | +312,44 | 16/16 |
| Mais posições | 3.072 | 2 KiB | +4,36 | −76,73 | −50,13 | 0/16 |

Em diagnóstico os quatro deltas equivalentes do combinado foram −99,46, −303,68, +303,81 e −80,06 µs. No pior caso mostrado de rua o máximo do controle foi 1.618 µs e o do combinado 1.844 µs. Com passo publicado sequencial, o caso de rua com 48 posições e registro de 2 KiB também perdeu 287,20 µs. A perda não é explicada só pelo passo do índice. Mudar a distribuição de registros, a ocupação e a interferência entre threads muda o resultado. Não se isola o efeito de uma instrução entre binários diferentes. Os cenários têm 25.483 atualizações por quatro quadros de rua na frequência alta, contra 6.372 na baixa. Para a frequência alta, a soma de distintos das drenagens passa de 1.471 para 25.293 ao mudar a cardinalidade. A contagem de atualizações se mantém.

Picos de working set de 14.700.544 e 15.220.736 bytes, respectivamente, nos processos [principal](logs/bench.log) e [de sensibilidade](logs/stride.log). Ambos mantêm estruturas de comparação simultâneas. Não medem residência em jogo. A sonda não participa do laço cronometrado. O código dela e as marcas da bancada estão ausentes da base. O custo da própria coleta integrada por heap continua desconhecido. Evitar novo ajuste sintético até medir frequência, cardinalidade, dispersão por faixa e vínculo temporal das marcas reais. A seleção da amostra e a descoberta desse caso adverso usaram ambas as sessões. Rua foi uma segunda verificação e não uma validação cega.

## Validação e reversibilidade

- [Build release](logs/release.log) em série e offline. O primeiro comando relativo de UI falhou porque o script mudou de diretório. Foi retomado com caminhos absolutos. O build seguinte refez a ligação após gerar os shaders, situação prevista pelo build.rs. Os hashes dos dois executáveis diferem. O PE final inclui data de link. Não se estabeleceu a causa integral da diferença e só o binário final foi preservado. [Registro](evidence/builds.json). Avisos de itens não usados e de biblioteca de importação continuaram. [Executável de auditoria](bin/ed6e329/vodka.exe) com SHA-256 f84af7dedbedc2309faa9e6c571bc8530a873b6dce70dc7ce91b52a15999d90e e ID incorporado.
- [Verificação](evidence/verified.json) e [repetição](evidence/first-verified.json) com SHA-256 3577915fe3de577ccdec4c8780979f625ba054a2a56a4ee4c40fe4329f04852b. Os 177 arquivos de shaders conferem com o ZIP congelado. [Plano](bin/ed6e329/resident.s3) preservado, SHA-256 453470afe322002ccd965cedf6b7790facfa58688ada591c1076ec6814b78e42. As 21 seleções coincidiram na fixture com 88.579 receitas e 19.050 contêineres. Quatro verificações de identidade mesh e o replay de pins passaram. Compatibilidade verificada pelos insumos e caminhos de identidade disponíveis, sem boot ou uso de cache vivo.
- A [matriz](checks.ps1) passou em 102 testes por ambiente, 12 ignorados e 319 filtrados em cada uma das 12 execuções. Os quatro testes experimentais saíram da base. Passaram [7 testes do runtime](logs/ui.log) e [9 do módulo do launcher](logs/launcher.log), com 27 linhas no painel de imagem, navegação, teclas, persistência em arquivo temporário e câmera. Nenhum frontend Tauri completo, teclado real ou validação visual.
- Bancada original 16f9076 intacta. c50efc6 passa ID da lista para a sonda, separa classes e vínculos, instrumenta heaps e espera externa. Sete testes com as opções [desligadas](logs/lab-0.log) e [ligadas](logs/lab-1.log). O teste do [formato real](probe-test/main.rs) com eventos sintéticos revelou perda de duração para intervalo anterior à origem do relógio. O [primeiro log](logs/probe-before-fix.log) registrou apenas 2 µs dos 500 e 300 µs. e45eed7 contabiliza o restante em error, preserva o intervalo conservador e testa até 500 µs. O [novo log](logs/probe.log) e a [análise](evidence/probe.json) separam zero com vínculo, ID positivo, vínculo inválido, ausência após finish e dois heaps com mudança de quadro. A sonda só serve para diagnóstico na bancada.
- [Rollback](evidence/rollback.json) em índice privado da base e reaplicação com todas as árvores exatas. O patch agregado do laboratório também foi revertido a 16f9076 e reaplicado até e45eed7. [Segunda leitura](evidence/review.json) de 5.825 segmentos e 3.072 pares sem executar novamente a implementação cronometrada. A auditoria por outro responsável permanece necessária.

A recomendação é encerrar esta revisão offline com a correção de UI e a de segurança, mantendo a bancada separada. As capturas disponíveis permitem refutar a cauda curta como fonte de vários milissegundos e delimitam a questão da produção. Falta comprovar a existência de trabalho pronto antes de Execute e sua dependência com a lacuna. Não promover alterações de desempenho com base nesses ensaios.
