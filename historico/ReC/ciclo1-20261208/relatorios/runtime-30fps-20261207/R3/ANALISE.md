# R3 — Escalonamento da gravação das fases

**Veredito.** Há um ponto em que o título já separa despacho para workers e entrega em ordem para submissão. A troca direta no anel de fases altera a ordem de entrega e a distribuição de reservas. Uma fila de despacho separada poderia preservar a entrega nativa, mas a análise não fechou as dependências de CPU de P1 nem o progresso das reservas fora da ordem original. O protótipo de reordenação fica sem patch e sem branch. A alternativa imediata é medir o custo dentro de P1 em `48ecee0`.

## 1. Base e evidência de caminho crítico

Binário Series X `GTA6.Xbox.v1.0.2.1/game_scarlett_master.exe`, 120.181.760 bytes, SHA-256 `E95020B2FA4A721DB3DF59FDECF75621730AC559D8835252F6C3B658D5A08993`, ImageBase preferida `0x140000000`. Os endereços abaixo são RVAs. Leitura estática com Capstone 5.0.7 e pefile 2024.8.26. A base do código é `local/runtime-r1b` (`48ecee0`). O detour existente de `run_phases` instala o suporte aos workers extras na primeira chamada e chama o original com o mesmo `list`. O hook de `phase_invoke` identifica o passe pelo campo `+0x1C`. [Detour de run_phases](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/apps/larp/src/subrender.rs:593) · [Identificação e instalação dos hooks](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-game/src/hooks.rs:1455) · [Emissão de zonas por fase](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/apps/larp/src/hooks.rs:973)

| Métrica das capturas R1 | r3 parado | r6 andando |
|---|---:|---:|
| Quadros incluídos | 453 | 661 |
| `frame_run_render_phases`, média | 41,82 ms | 35,85 ms |
| Callback de P1, média | 14,98 ms | 12,92 ms |
| Cauda entre o penúltimo e o último worker | 7,30 ms | 5,90 ms |
| P1 foi a última fase paralela antes de P64 | 449/453 | 655/661 |

As durações agregadas batem com os TSVs. A atribuição da cauda e o rank 55 no controle parado vêm da análise cronológica da R1. Os dois logs confirmam 8 workers e async compute do título desligado. A zona de fase começa na invocação do callback, depois do pop, da eventual espera por objeto e da preparação de contexto. Portanto, 55 é o rank de **início do callback na captura**. O tempo de cauda é uma oportunidade para o cenário medido. A economia de parede depende de quanto trabalho pode ser antecipado e de qual fase passará a fechar a onda. [R1, §§5–6](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/DESENHO.md:133) · [TSV parado](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205311-tracy-parado-t1080/zonas.tsv:76) · [TSV andando](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205744-tracy-andando-t1080/zonas.tsv:14) · [Log parado](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205311-tracy-parado-t1080/play.log.err:14) · [Log andando](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205744-tracy-andando-t1080/play.log.err:14)

## 2. Quem produz e quem consome a fila

**Construção.** O produtor comum `04FF03C0` aloca `0x30` bytes a partir de `list+0x460`. O registro contém a associação de sincronização opcional em `+0`, callback em `+8`, argumento em `+0x10`, segundo argumento em `+0x18`, ID do passe em `+0x1C`, ordinal de criação em `+0x20` e ponteiro inicialmente nulo em `+0x28`. O ordinal vem de um contador em `list+0x10`. O produtor cola o ponteiro no anel de 128 entradas em `list+0x50`, atualiza a cauda em `+0x450` e o total em `+0x458`. `00511B10` coloca uma entrada nula no fim e chama `04DAA220` com o objeto em `list+0x4C0`. `023CF4C0` espera nesse objeto e passa o ponteiro global `[09C3B740]` a `043C38A0`. Há também um ramo que chama `043C4690` para drenar registros e callbacks associados em vez de gravar as fases pelo caminho principal.

```asm
04FF0407  mov [rax+0x1c], ebp             ; ID passado pelo produtor
04FF0413  mov [rax+0x20], ecx             ; ordinal de criação
04FF0443  mov [rsi+rdx*8+0x50], rax       ; grava entrada do anel
00511B3B  mov qword ptr [rsi+rcx*8+0x50], 0
023CF4D7  call 017BD6E0                   ; objeto list+0x4c0
023CF4ED  call 043C38A0
```

Os produtores inserem fases segundo chamadas e condições do quadro. Por exemplo, `008049BE/008049D7` adiciona P62, `0013742C/0013743C` e `0329618F/0329619F` adicionam variantes de P66, `0200F3FB/0200F408` adiciona P47, `0200E02B/0200E038` adiciona P1 e `00511A52/00511A6B` adiciona P64. A variação de P71 aparece na condição de `001375E0` e no enqueue de `00137600`, com outra variante em `032962B1–032962E0`. A ordem de inserção vem da sequência que chamou esses produtores. ID de passe, ordinal do registro, índice na onda e ordem efetiva de início são campos ou observações distintos.

**Despacho pela thread de render.** `043C38A0` cria cinco workers no binário nativo e cria os eventos por slot de trabalho. O larp expande o conjunto de workers. O loop avança a cabeça em `list+0x454` módulo 128 e para no nulo (`043C3A90–043C3AB6`, `043C4099–043C40CC`). Em `043C3B07–043C3B15`, consulta `(*(list+0x530))[id]`. O caminho paralelo é `jno 043C3C0F` depois de comparar zero com a entrada. O valor `0x80000000` provoca overflow nessa comparação e toma o caminho da fase síncrona. No caminho paralelo o produtor usa um slot de `0x30` bytes em `09C3BE60`, inicializa com `055CC030` sob lock e publica o ponteiro em outro anel, `09C3BA30`, em `043C3CB5`. `043C3CC2–043C3D39` atualiza o estado de disponibilidade da fila. Os workers são acordados na primeira publicação da onda (`043C405C–043C408F`).

**Consumo pelos workers.** O endereço fornecido `043C41DB` é a escrita da flag de TLS `+0x1110`. A entrada real da função é `043C4140`, passada ao criador de threads em `043C38D5/043C397F`. Os workers aguardam o evento de início (`043C4215–043C4219`), reivindicam disponibilidade por CAS e avançam a cabeça compartilhada em `09C3BE4C` sob o lock de `09C3BE30`. Trata-se de FIFO de reivindicação. A escolha de qual worker ganha o lock e o instante em que seu callback começa variam. Um ponteiro nulo encerra a participação do worker naquela onda e sinaliza seu evento (`043C4342–043C4351`).

```asm
043C42AC  call 04E9B640                   ; lock do FIFO
043C42D1  mov r14, [rbp+rax*8]            ; slot da cabeça do FIFO
043C42DC  call 04E9B630                   ; release
043C430F  call 043C4370                   ; grava no slot reivindicado
043C4314  mov rcx, [r14+0x18]             ; evento desse slot
043C4318  call 00005930                   ; SetEvent
043C458C  call 043C3890                   ; thunk que salta para o callback
```

A IAT confirma `SetEvent` em `06793B18` e `WaitForSingleObject` em `06793B20`. Em `043C3890–043C389B`, o thunk carrega o segundo argumento, o ponteiro de função e o primeiro argumento e faz tail jump. Cada slot é reivindicado uma vez e invoca um callback em um contexto de worker por vez. Aumentar o número global de workers altera quem chega ao slot, mas a P1 individual continua serial.

## 3. Ligação com a submissão e teste de segurança

**O repasse dos pacotes de uma onda é ordenado.** Na transição para uma fase síncrona, a thread de render publica um nulo por worker ativo e começa em `r14 = 09C3BE60 + 0x28`, o interior do primeiro slot. Espera cada evento individual em ordem de endereço. A gravação de um worker fecha o pacote em `043C4601` e grava seu ponteiro em `slot+0x10` antes de sinalizar. O consumidor usa justamente esse campo. Depois do repasse da onda, a thread de render espera os eventos de saída dos workers e só então chama a fase síncrona (`043C3D77–043C3DC0`, `043C3F6E`). Uma P1 pronta antes de slots anteriores ainda precisa aguardar sua vez de entrega.

```asm
043C3D41  lea r14, [rip+...]              ; 09C3BE88 = slot 0 + 0x28
043C3D48  mov rcx, r14
043C3D4F  call 055ACF10                   ; marca estado de publicação do slot
043C3D54  mov rcx, [r14-0x10]             ; evento em slot+0x18
043C3D58  call 001784D0                   ; WaitForSingleObject(INFINITE)
043C3D5D  mov rcx, [r14-0x18]             ; pacote em slot+0x10
043C3D61  mov [rcx+0x18], r15             ; callback 050BB3F0
043C3D65  mov [rcx+0x20], rbp             ; argumento do callback = slot
043C3D69  call 051706A0                   ; thunk para 002A42D0
043C3D6E  add r14, 0x30                   ; próximo slot original
```

`002A42D0` entrega entradas de cada pacote seguindo a lista a partir de `[pacote+0x58]`, insere no anel de submissão de 256 entradas e aplica o callback do pacote de forma imediata ou adiada (`002A447D–002A44F5`, `002A4523–002A4586`). O caminho síncrono também pode chamar `002A42D0` via `00060780–0006079E`. O fato demonstrado é a ordem de **repasse para submissão** dentro de uma onda paralela. Uma ordem global de conclusão em hardware entre filas exigiria observar os waits, sinais e lotes reais. Os pontos de passagem na camada são `queue::execute`, `submit_cut` e `Host::execute_late`. [Recepção de listas](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/queue.rs:759) · [Repasse e índices das listas](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/queue.rs:288) · [Consumo no host](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-gpu/src/host.rs:10171)

**Consequência de trocar o anel original.** O laço associa fase → slot na ordem do pop e a entrega lê slot por slot. Para duas fases paralelas A e B no mesmo segmento, se seus ponteiros forem trocados em `list+0x50`, A e B trocam também de posição de entrega. Isso vale mesmo conservando o ID e o ordinal em `record+0x20`. Mover fases através de uma fase síncrona ainda muda onde o produtor drena os workers. Um hook que permute `list` na entrada de `run_phases` viola as duas propriedades.

**Dependências de CPU e progresso.**

- **Barreira de onda.** `043C3B15` e `043C3B24–043C3E07` impõem drenagem antes do callback inline. Uma seleção por custo só pode considerar trabalhos já pertencentes à mesma onda.
- **Espera por objeto.** O worker testa `[record+0]` em `043C42E6–043C42F4`, faz `lock inc` no objeto e pode aguardar `[objeto+8]` em `043C4337`. A chamada `002A1BE0 → 000569F0` espera via IAT. O caminho inline faz o mesmo em `043C3DF4–043C4028`. O adaptador `04FF02E0` usado por P1 e P47 deriva esse ponteiro em `04FF0330` a partir do objeto e de suas propriedades. A igualdade dos ponteiros e a sequência dos sinais dependem da instância. Antecipar um trabalho que espera pode ocupar um worker antes que os trabalhos que permitem seu progresso sejam selecionados.
- **Reservas dependentes da posição.** `055CC030` calcula o estado compactado em `slot+0x28` com os ordinais, a tabela `09C3D7F0` e o saldo `09C3D7D4`. `04DEB5A0` marca o slot gravado e percorre slots posteriores pendentes, decrementando `slot+0x24` e redistribuindo saldo via `04DEB640`. O callback de publicação `050BB3F0` também percorre slots posteriores sob a mesma trava. Portanto, remapear apenas os ponteiros do FIFO preserva a identidade do pacote, mas ainda exige prova de que as reservas e os sinais continuam permitindo progresso. O recurso físico representado por cada campo compactado fica em aberto.
- **P1 versus P47/P66/P71.** Mapeei os callbacks de P1 a `015B4AA0 → 015B4AB0`, P47 a `0048D6B0 → 0048D6C0`, P66 a `00CEF7E0 → 00CEF7F0` ou `03297500 → 032982C0`, e P71 a `00D8B440` ou `03297550 → 03297EC0`, a partir dos argumentos de enqueue. P1 e P47 chamam `00369A80` (`015B4ADF`, `0048D6CC`), que faz chamadas virtuais no objeto, atualiza estado por worker e passa `[objeto+0x770]` e o ID a `0328EDD0`. Assim, o ponto comum toca estado CPU dependente do objeto e do passe. A análise não confirmou uma leitura de P1 que dependa especificamente de escrita de P47, P66 ou P71, nem demonstrou independência dessas fases perante os ramos indiretos e aliases de objetos. Na captura, P47 durou cerca de 1 µs por chamada. Isso delimita o que aquela configuração exercitou. Os 15 µs entre callbacks quando P47 precede P1 na mesma thread indicam despacho rápido, sem responder à pergunta de dependência. [Dados de P47](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/medicoes/agua-20261207-205311-tracy-parado-t1080/zonas.tsv:66) · [Sobreposição no Tracy](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/DESENHO.md:155)

## 4. O que um hook teria de preservar

O ponto de intervenção proposto fica no **despacho aos workers**, entre a inicialização ordenada dos slots (`055CC030`, chamado de `043C3C67`) e sua publicação no FIFO (`043C3CB5`). O detour de entrada existente serve para delimitar o quadro. `043C41DB` só configura TLS. O detour de `043C3890` observa o callback depois que o worker escolheu o slot.

1. Criar os slots e manter as reservas na ordem original de uma onda. Cada job mantém seu registro original, ordinal, contexto de gravação do worker designado e saída em seu próprio slot. O produtor identifica os limites da onda e os nulos no percurso nativo.
2. Separar a seleção de slots prontos da posição usada para publicação. Selecionar pelo maior custo histórico somente entre slots comprovadamente prontos, incluindo pré-requisitos de CPU, sincronização por objeto e orçamento disponível. Preservar desempate pela ordem original. Reservar progresso para a cabeça e seus predecessores quando um slot prioritário precisar esperar.
3. Deixar a thread de render esperar e entregar os mesmos slots, na mesma sequência, com os mesmos callbacks do pacote, limites, sinais e waits. Conservar as regras nativas de disponibilidade e de fim de onda. Um fallback ao FIFO é seguro antes de expor os jobs daquela onda. Após iniciar um callback, ele já pode ter produzido efeitos em CPU.
4. Um patch futuro precisaria fixar a identidade deste binário e as assinaturas dos pontos alterados, usar uma única `LARP_*` default-off e passar a comparação de identidade com o seletor ativo e prioridade FIFO antes de habilitar prioridade por custo. A checagem de bytes do loader ajuda a validar o ponto de hook. A validação de dependências permanece no escalonador. [Checagem do detour](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-loader/src/detour.rs:82)

**Alternativa sem mudar o despacho.** Reaproveitar as zonas mais finas da R1b para separar o tempo de P1 em preparação/tradução no larp, corpo nativo e espera. A amostra de R1 encontrou 2,76 ms por quadro dentro de `draw: rebuild table list` durante P1 e 11,59 ms ainda sem atribuição completa. O braço de redução de custo de tabelas já existe no R1b. Dividir P1 só vale investigar se dois trechos pesados tiverem entradas estáveis, contextos próprios de gravação e um ponto de reunião que preserve a sequência de comandos. A chamada única via `043C458C` mostra por que apenas adicionar workers não divide esse callback. [Composição de P1](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/DESENHO.md:169) · [Braços da R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/PEDIDOS-DE-MEDICAO-2.md:31)

A análise usou o PE e dados de medição já existentes. Ela não mediu FPS de um novo braço nem validou paridade em execução. O material de apoio reúne os intervalos desmontados usados para o veredito. [Desmontagem](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/DESMONTAGEM.txt) · [Pedidos de medição](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/PEDIDOS-DE-MEDICAO.md)


## Fase 2 — A fila real da P1

### O que o Tracy registra

`LARP_PHASE_TRACE=1` instala os ganchos no build Tracy, antes de rodar o título. A tabela só é selecionada para o BLAKE3 já aceito pelo larp. Os 16 pontos conferem os bytes mapeados e todos são verificados antes de aplicar o primeiro. Em uma falha de instalação, eventuais wrappers já aplicados apenas encaminham as chamadas. Com a chave desligada, a fila nem passa pelos wrappers. O prefixo `LARP_PHASE_` fica fora do filtro de variáveis do manifesto quente. [Tabela da imagem](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/wt-r3a/crates/larp-game/src/hooks.rs:1485) · [Instalação e probes](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/wt-r3a/apps/larp/src/hooks/phase_trace.rs:447) · [Manifesto](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/wt-r3a/crates/larp-gpu/src/pipeline/manifest.rs:67)

| Etapa | RVAs Series X | Observação |
|---|---|---|
| Lista do produtor | `04FF03C0` (store em `04FF0443`), `00511B5C` | Hora logo após o enqueue aceito, endereço da lista e do registro, ID, ordinal, posição no primeiro anel, objeto e TID. `title_ready` marca o sinal da lista concluída. |
| Render thread | `023CF4D7`, `023CF4ED` | Espera pelo sinal do produtor e limites da chamada a `043C38A0`. A zona `phase queue: frame_run_render_phases` delimita o mesmo quadro de gravação. |
| Preparação de reserva | `043C3C67` → `055CC030` | Slot e estado inicial `+0x24/+0x28` capturados ainda sob o lock de reservas. `native_wave` preserva o terceiro argumento nativo, vindo de `[rsp+0x54]`. O analisador deriva a onda das barreiras inline. |
| FIFO do worker | store `043C3CB5`, probe `043C3CC8`; pop `043C42D1`, probe `043C42DC` | Timestamps dentro da seção crítica, imediatamente antes de liberar o lock em cada caso. A profundidade pós-operação vem de `09C3BE50`. Ficam distintos o índice físico do slot e o índice circular. |
| Espera por objeto | `043C4337` (worker), `043C4023` (inline) | Intervalo da chamada de espera, associado ao slot ou registro e ao handle. `obj` no pop identifica o objeto mesmo quando a chamada de espera é dispensada. |
| Espera da reserva | `00037A50`, para argumentos que apontem a `slot+0x28` | Tempo da rotina de espera por crédito ou predecessor, modo e estado empacotado antes/depois. Ela pode retornar pelo fast path. A rotina confirma que o estado em `+0x28` também é consumido durante a gravação e, na via de bloqueio, aguarda um evento. |
| Callback e fim da gravação | `043C458C` (paralelo), `043C3F6E` (inline), `043C4318` | Início e fim em torno do mesmo thunk que já emite `title records phase 1: lighting`. `worker_done` marca a chegada ao sinal do slot, depois do fechamento do pacote. |
| Entrega | `043C3D58`, `043C3D69`, `043C3FC3` | Intervalo de espera pelo evento do slot e início/fim da chamada de repasse ordenado. Para inline, início/fim do caminho que finaliza o contexto e pode entregar um pacote. |

As mensagens `phaseq1` carregam o ID do quadro de gravação, o TID do Windows e a identidade apropriada ao evento. Os eventos do produtor antecedem esse ID e o analisador os junta por lista, registro, ID, ordinal e sinal da lista pronta. Trabalhos inline vêm da primeira lista e são classificados pela chamada inline. `worker_done` e repasse nomeiam o slot sem reler o registro, que o título já pode ter devolvido. A captura é para o percurso normal de gravação `043C38A0`. O caminho alternativo de descarte `043C4690` não é contado como quadro gravado.

O TSV identifica a P1 pelo ordinal, informa timestamps relativos à entrada de `043C38A0` e separa `publicação na lista → publicação no FIFO → pop → callback → sinal do slot → repasse`. A profundidade sob o lock fornece a contagem à frente de P1. Os IDs e ordinais são reconstruídos pelos intervalos de cada slot e conferidos contra essa contagem. Quadros parciais ou inconsistentes recebem um estado próprio. Como os dois probes do FIFO registram mensagens antes de liberar o lock, o custo ativo pode dilatar a própria fila. A comparação com `LARP_PHASE_TRACE=0` no mesmo build mede essa perturbação. [Analisador de fases](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/ANALISAR-FASES.py)

### Viabilidade do seletor

**Fatos estáticos.** O produtor libera a lista do título pela sentinela e pelo sinal. A thread de render conhece e inicializa os slots um a um antes de publicar no segundo anel. A entrega percorre posições nativas em ordem. O algoritmo em `00037A50` testa crédito ou o bit de entrega de `slot+0x28`, tenta instalar o waiter com CAS e pode esperar via `002A1BE0`. `04DEB640` redistribui reservas para slots posteriores. O caminho de P1 também pode ter uma associação de objeto. Uma P1 já enfileirada pode consumir um worker e passar a esperar a conclusão de um predecessor.

**O dado que decide a oportunidade.** Ver as distribuições por quadro de `p1_publicacao_fifo_ms`, `p1_espera_fifo_ms`, `fases_a_frente_num`, `workers_ocupados_na_publicacao` e `estimativa_so_fila_ms`. Fila longa com fases na frente, workers ocupados e P1 fechando a onda dá motivo para investigar seleção por prontidão. Pouca espera no FIFO e publicação tardia deixam pouco tempo recuperável por seleção. Se o atraso for no primeiro anel, observar quais publicações precedem P1 e a janela até `title_ready`. Se P1 já constar na lista quando o render começa, mas só entrar no FIFO muito depois, cruzar os timestamps com as fases inline, os waits e a entrega da onda anterior. Se o atraso vier após o pop, seguir a espera por objeto, o intervalo de preparação e a espera por reserva dentro do callback.

**O dado que decide a segurança.** Mesmo com espera recuperável, `obj`, os intervalos de espera e os snapshots de reserva mostram dependências exercitadas no FIFO, mas não provam prontidão quando se tira P1 da ordem. Ainda falta caracterizar os estados de reserva e o progresso dos predecessores no momento candidato, além dos efeitos de CPU e aliases do callback. A ausência de espera no pop tardio não estabelece que ela também estaria ausente no pop antecipado. O seletor e o verificador ficam fora desta entrega.

A estimativa de quadro no TSV desloca o início do callback até a publicação no FIFO, com duração e custo pós-callback observados. Ela é limitada pelo último outro worker e pelos repasses dos slots anteriores na mesma onda, mantidos fixos. `estimativa_so_fila_ms` desloca apenas a parcela `publicação → pop`. Ambas são estimativas de parede no percurso de gravação sob essas hipóteses. FPS, contenção sob um seletor e paridade em jogo dependem de medição.

A verificação estática conferiu os 16 pontos no PE com SHA-256 `E95020B2FA4A721DB3DF59FDECF75621730AC559D8835252F6C3B658D5A08993`. O analisador passou por P1 paralela, inline e um rastro cortado em entradas sintéticas com o cabeçalho do exportador 0.14.1. A latência real da fila e a execução dos ganchos em jogo aguardam a captura do coordenador. [Formato de exportação no Tracy 0.14.1](https://raw.githubusercontent.com/wolfpld/tracy/v0.14.1/csvexport/src/csvexport.cpp)


Build da branch `local/runtime-r3a` no commit `62bafb3` concluído pelo script da fila em 98 s, com `rc=0`. O hash do executável entregue coincide com o do alvo Tracy. [Log do build](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-tracy3-20261208-011354.log) · [Executável](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-tracy3/larp.exe)
