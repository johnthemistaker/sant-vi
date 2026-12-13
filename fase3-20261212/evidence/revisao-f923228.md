# Revisão estática de f923228

**Recomendo bloquear a promoção até corrigir um P1 condicional de espera infinita.** O P0 de leitura de janela mista foi corrigido. Não encontrei outra regressão grave demonstrável no diff. Comparei `436f08c..f923228` e a revisão integrada. Linhas de `f923228` relativas a `src/crates/larp-gpu/src/`. Sem compilação, testes ou execução.

## P1 — solicitação perdida se nenhum worker iniciar

Em `pipeline/make.rs:2282–2333`, a numeração por sucessos garante o índice 0 em caso de falha parcial. Quando todos os spawns falham, porém, `start` faz `swap(MAKING)` fora de `QUEUE` (1798–1802). A leitora e o título compartilham o mesmo `Pending` (1243–1252, 1308, 1391–1396). Há uma sequência possível mesmo sem reordenação de memória.

1. A leitora cria a PSO em modo síncrono, falha especulativamente e, sob `QUEUE`, lê `asked == MAX` (416–420, 472–479).
2. Antes de a leitora gravar `NOT_QUEUED`, o título marca `asked`, chama `start(REQUESTED)` e encontra `MAKING`. Volta sem criar (707–720, 1798–1802).
3. A leitora grava `NOT_QUEUED`, sai sem publicar `made` e notifica. `claim` recusa esse estado (1106–1113). Em `wait_for`, cada timeout apenas repete a consulta (878–899). Sem outro pedido, ninguém produz o resultado. Cull sempre entra nessa espera. O mesmo vale para compute com heartbeat ativo (719–728, 773–784).

A corrida já existia nas liberações de aquecimento. O novo ramo de erro a estende às falhas especulativas, inclusive compute. Serializar também a decisão síncrona de assumir `MAKING` com `QUEUE`, soltar a trava antes de `make()` e preservar a contagem separada do trabalho síncrono. Com workers ativos, a promoção usa a mesma trava (1804–1810), e a falha promovida leva a uma nova tentativa e publicação terminal (416–452).

## Demais verificações

- **Shadow — P0 resolvido.** `shadow.rs:5579–5612,5626` exige alcance até o fim da janela sem tamanho e recusa antes do cache e da criação quando o recorte falha. O teste em 6172–6178 cobre o cálculo, sem exercitar o mapa em cache. A vista pode ficar nula.
- **Mips e RT — sem bloqueio identificado.** `mips.rs:2248–2266` descarta o destino excedente antes de publicar ou copiar. A alocação já ocorreu e o `break` pode adiar candidatos menores. `rt.rs:4307–4324,4458–4466` insere barreira UAV global antes de repetir a faixa e retém as referências.
- **Catálogo e workers — falha parcial corrigida.** `pipeline/created.rs:380–399` mantém hashing local. `pipeline/make.rs:1348–1361,1419–1423,1467–1473,1523–1533,2004–2006` publica conclusão, aguarda a seleção e preserva um consumidor sem limitação por memória. A fila cheia pode descartar blobs para recompilação posterior (`pipeline/blobs.rs:825–827,903–923`).
- **P2 — pré-carga incompleta.** `pipeline/make/resident.rs:76–88,105–123` inclui a base de quad no catálogo. Sem registro utilizável, `pipeline/make.rs:1311–1326` ainda pode enfileirar só a variante de um plano apenas quad em modo lazy. Há risco de compilação no primeiro uso. Os contadores continuam medindo tentativas.
- **Timeline — associação corrigida com ressalvas.** `queue.rs:313,349–385,544–545,823` transporta e reinstala a origem. `host.rs:10224–10237` e `timeline.rs:169–184` emitem as fases iniciais com o número definitivo. No síncrono, `submit_send` termina antes do envio real. Usar `sync_issue`, `sync_wait` e `sync_tail` (10824–10838,10915–10918). As camadas GPU síncronas continuam descartadas e `close` mede só o preparo (11427–11443). Atribuição de frame zero ainda é ambígua, pois `timeline.rs:159–162` substitui zero pelo frame atual.
