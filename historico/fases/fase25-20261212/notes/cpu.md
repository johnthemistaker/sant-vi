# Sant-VI Fase 2.5 · CPU e envio

Base `9d90fec`. A seção 5 do diagnóstico da sessão 09 registra 24 pausas acima de 100 ms sem espera F2 de PSO. O quadro 2716 passou 843 ms entre a aquisição da trava e o registro de submit. Os quadros 7036 e 7038 passaram 469 e 504 ms em `thin_pending`, com lotes de 98 chamadas. Quatro blocos densos sem espera registrada tiveram 7,09 ms por quadro antes do envio. Os intervalos de workers, CPU e GPU se sobrepõem. [Diagnóstico da sessão 09](S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/DIAGNOSTICO-AB-FASE2.md#5-sessão-09-b--diagnóstico-com-trace-e-timeline)

## Opções desligadas por padrão

| Opção | Caminho |
|---|---|
| `LARP_THIN_DEMAND=1` | Com listas diferidas, promove lotes de pelo menos oito pendentes e oito gravações na fila com uma única passagem por READY. A thread do título assume a gravação com menos chunks pendentes, com desempate pela última posição para deixar o início do lote nos workers. O restante entra em ordem de título à frente dos demais, que conservam a ordem FIFO. Se todas as gravações restantes já têm dono, aguarda a publicação de CLOSE sem consultar a fila a cada 1 ms. |
| `LARP_SUBMIT_RANGE_INDEX=1` | A partir de 128 passos, só monta o índice de destinos e fontes de cópia quando uma consulta sucede três varreduras completas. A decisão ocorre dentro do planejamento sob a trava de submissão. A consulta visita candidatos em ordem original, sem repetição e com fallback para a varredura original quando a lista de candidatos é densa. Um passo `Run` encerra o planejamento assim que identificado. |
| `LARP_SUBMIT_FLIGHT_RANGES=1` | Evita reordenar os índices e republicar IN_AIR se cada intervalo novo já estiver coberto pelo mesmo dono. O Flight e seus recursos entram normalmente na fila, inclusive quando os índices já cobrem suas escritas. O relay recompõe os índices consultando as listas ainda em voo quando uma delas é concluída. |
| `LARP_CPU_SUBMIT_TRACE=1` | Detalhe adicional na timeline existente, com arquivo escolhido via `LARP_TIMELINE_PATH`. |

Cada opção nova aceita `1`, `on` ou `true`. Comparar isoladamente, com o controle `9d90fec` e mantendo `LARP_SUBMIT_AHEAD=0`, `LARP_THIN_BATCH=0` e `LARP_FEED_SWEEP=0` no contraste inicial. Os fatos de 09 sustentam medir a preparação, mas não estabelecem frequência de uso do índice nem impacto no p99. Muitos intervalos longos ou sobrepostos podem reduzir sua seletividade. A estrutura de promoção de thin é preparada antes da trava e pode ficar sem uso se os workers esvaziarem a fila nesse intervalo. O custo por chunk é uma aproximação. Uma única chamada pesada pode contrariá-lo. A espera sem timeout depende da publicação de CLOSE sob a trava, após a última entrega de chunks e sem futura reentrada do mesmo registro fechado na fila. Continuam valendo o contrato de gravação do título, as travas de tabela, as rotas de detach e as referências dos Flights.

## Eventos

- `thin_close`, `thin_promote`, `thin_ready_lock`, `thin_seek`, `thin_wait` e `thin_assist` detalham `thin_pending` e o trabalho anterior. `thin_promoted.a` conta candidatos promovidos, incluindo a gravação assumida pelo submitter. `thin_wait.a` é o endereço do back e `b=1` indica a espera pelo fechamento. No `thin_chunk` existente, `a/b/c/d/e` indicam endereço, palavras, chamadas, CLOSE e worker dedicado. Cruze com `thin_back.a` e sobreposição temporal. `thin_table_lock` registra aquisições de pelo menos 100 µs, por tabela e faixa de trava.
- Antes do registro em Host, `submit_lock`, `sendprep_lock`, `submit_mover`, `submit_plan`, `submit_dependencies`, `submit_tick`, `submit_sweep` e `submit_slots` preservam o call atual. Para chamadas divididas, use a janela entre `submit.start_us` e o registro em `submit.d` para identificar o grupo. `submit_line_lock.a` distingue plano (0) e dependências (1). `relay_wait.a` registra o motivo `WHY_*` e separa as esperas observadas nas fases e no limite de Flights. `relay_line_lock` mede a aquisição anterior e `relay_wait` inclui verificações da condição entre notificações. Em `submit_sweep`, as zonas `_views`, `_cache`, `_idle` e `_uploads` refinam a manutenção do caminho original.
- Depois do registro, use submission para `submit_order`, `submit_ask`, `submit_steps`, `submit_snapshots`, `submit_uploads`, `submit_card_before`, `submit_send`, `submit_after_send` e `submit_flight_publish`. `submit_flight_lock` mede a espera pela trava, e `submit_flight_publish.c` indica se os índices de escritas em voo foram republicados no caminho tardio de listas do título. O caminho síncrono tem `submit_sync` e `submit_sync_wait`. `feed_*` inclui trava externa, trava do coalescedor, travas dos shards, corte, merge, coalescência e espera pelos escritores. `queue_held_lock` e `queue_detach` separam fases anteriores ao Host.
- `fifo_active`, `fifo_delay`, `fifo_backpressure` e `fifo_wait` expõem processamento da fila, atraso de admissão e drenos. A publicação de uma fence no host e o término de uma ação na fila da CPU não medem a conclusão da GPU. Associe os eventos pelos clocks e identificadores do protocolo. As novas zonas são inclusivas, com custo de instrumentação e potencial de perda de eventos. Comparar rastreios com a mesma configuração e verificar `dropped`.

## FIFO e ensaios offline

A Fase 2 relatou queda de 7,136 para 4,549 ms até o retorno e aumento de 7,163 para 7,608 ms até a conclusão no ensaio isolado. A nova medição usa a linha FIFO e seu dreno de produção, com ações CPU sintéticas em ordem, e reporta retorno, conclusão, tempo de dreno e p95 por ação. A entrega preserva o opt-in original. O caminho FIFO existente destaca listas depois da resolução de thin e desvia do sendprep por grupos do caminho imediato, portanto avalie FIFO em contraste separado. Antes de promoção, medir primeira lista útil, p95/p99, conclusão, ordem de Signal/Wait, fechamento, latência na entrada e paridade dos frames. [Relatório da Fase 2](S:/Sant-VI-dev/fase2-20261212/RELATORIO.md)

Comandos reservados para a integração central, em `src`.

```powershell
cargo test -p larp-gpu --release --locked --offline --lib fase25_ -- --test-threads=1
cargo test -p larp-gpu --release --locked --offline --lib demand_claims_once_and_preserves_queued_order_with_duplicate_fronts
cargo test -p larp-gpu --release --locked --offline --lib calls_run_in_order_and_a_drain_waits_for_them
cargo test -p larp-gpu --release --locked --offline --lib fase25_ -- --ignored --nocapture --test-threads=1
```

Os benchmarks emitem JSON por braço e repetição com 12 pares AB/BA por caso. Filtre as linhas iniciadas por `{"suite":`. O ensaio thin mede a promoção da fila de produção sobre entradas sintéticas. O ensaio de preparação mede resolução de candidatos e cobertura dos Flights com kernels usados pelo Host. As larguras de 19 e 32 listas e o volume de 98 operações vêm como referência da sessão 09. Os endereços, custos e distribuição são sintéticos. Os testes verificam tratamento de duplicatas, ordem, conclusão, intervalos exatos e dono. Na suíte do crate, rodar também os testes existentes de proteção das referências COM, trava de reescrita de tabelas e rejeição de cortes com dependências. A bancada CPU não verifica a saída visual, as fences da GPU ou a incidência das opções em gameplay. Nenhum executa o título. A compilação, a execução dos testes e as medições em jogo ficam para a integração central.


Verificação local da implementação. O parser do rustfmt aceitou os oito arquivos Rust e git diff --check passou. Um modelo independente em memória conferiu a condição de cobertura por dono em 2.048 casos e o índice de intervalos contra a seleção linear em 65.536 consultas. A verificação do modelo complementa os testes Rust pendentes.
