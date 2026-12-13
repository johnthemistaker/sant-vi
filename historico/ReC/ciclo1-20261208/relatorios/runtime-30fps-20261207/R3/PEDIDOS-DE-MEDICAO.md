# R3 — Pedidos de medição

## 1. Primeiro braço — `r3-fifo`, caminho crítico na base R1b

Executar com o binário Tracy da revisão `48ecee0` (`--profile tracy --features tracy`, Tracy **0.14.1**). A fila R1b já prevê esse binário com o rótulo `tracyb`. O perfil só deve ser coletado quando o coordenador tiver a janela para rodar o jogo. Usar a mesma instância de teste, save 70%, cache quente, 1920×1080 DLSS Qualidade, FG off, DXR ligado e textura `full`. Confirmar 8 workers, resolução e FG nos logs e overrides efetivos. O INI salvo pode conter os valores usados antes dos overrides. [Fila R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-r1b.ps1) · [Protocolo Tracy do build](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/wt-r1b/crates/larp-tracy/Cargo.toml:11)

| Braço | Sobrescritas no harness | Janelas |
|---|---|---|
| `r3-fifo` | `LARP_RESOLUTION=1920x1080;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8` | `r3-carregar-parado.txt`, `-Tracy '178,20'`. Repetir com `r6-andar-cidade.txt`, `-Tracy '180,25'`. |
| `r3-fed` | Mesmo que `r3-fifo` mais `LARP_FEDHEAP_DIRECT=1` | Mesmas duas janelas. Controle pareado para o próximo braço. |
| `r3-p1-tabelas` | Mesmo que `r3-fed` mais `LARP_FAST_TABLE_REBUILD=1` | Mesmas duas janelas e o mesmo executável de `r3-fed`. |

Deixar os outros knobs experimentais ausentes no ambiente, incluindo `LARP_FEDHEAP_FAST_DIRECT`, `LARP_FAST_DRAW_STATE`, `LARP_ASYNC_SUBMIT` e `LARP_CARD_TIMES`. Reaproveitar capturas existentes quando coincidirem revisão, flags, percurso e janela. O formato de braço no `lote-andar.ps1` é `rótulo|instância|exe||sobrescritas`. Usar `-AndarSegundos 0 -Segundos 232` nos dois roteiros, conforme a coleta original. [Harness](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/ferramentas/lote-andar.ps1:7) · [Roteiro parado](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r3-carregar-parado.txt) · [Roteiro andando](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/roteiros/r6-andar-cidade.txt) · [Coleta original](/C:/ReC-relatorios/_work/runtime-30fps-20261207/fila-tracy.ps1:40)

Exportar zonas individuais com `tracy-csvexport -u` 0.14.1. Por quadro completo, medir início de P1 em relação a `frame_run_render_phases`, rank dos callbacks, duração de P1, a diferença entre o último e o penúltimo worker, o tempo até P64, e a passagem para `title: submits`. Em P1, separar `draw: bind`, `draw: stage_lists`, `draw: input_buffers` e `draw: rebuild table list` por tempo inclusivo e exclusivo, sem somar duas vezes zonas aninhadas. Comparar `r3-fed` e `r3-p1-tabelas` em A–B–A. Se as capturas de R1b já tiverem o par correspondente, levantar os dados existentes primeiro. [Pedidos da R1b](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R1/PEDIDOS-DE-MEDICAO-2.md:56)

## 2. Medição de dependências — manter o escalonamento original

A captura atual mede início e fim do callback. Antes de liberar um braço de reordenação, uma coleta com instrumentação de observação precisa registrar as etapas abaixo no mesmo quadro. Pode ser limitada a uma janela curta em r3 e repetida em r6. Ligar o registro em separado do teste de FPS.

| Ponto no PE | Campos ou eventos mínimos |
|---|---|
| `04FF0443`, `043C3B15`, `043C3C67`, `043C3CB5` | Quadro, onda, ID, ordinal do registro, slot nativo, inline/paralelo e timestamp de publicação. |
| `043C42D1`, `043C42F1`, `043C4337`, `043C458C` | Worker, slot, timestamp de pop, identidade de `[record+0]`, entrada/saída da espera, sinal correspondente e início/fim do callback. Resolver também alvos dos calls indiretos dos passes envolvidos. |
| `055CC030`, `04DEB5A0`, `04DEB640`, `050BB3F0` | Estado de `slot+0x24/+0x28`, donos das reservas, saldo, redistribuição e acordadas. Guardar a sequência para verificar progresso e ocupação dos workers. |
| `043C4318`, `043C3D58`, `043C3D69`, `002A44AB` | Slot pronto, espera, liberação em ordem e ordem de entrega dos pacotes, incluindo subdivisões, filas, sinais e waits. |

Correlacionar P1/P47/P66/P71 pelos objetos efetivos e pela região tocada. Os acessos CPU devem incluir escritas de preparação, alocação, publicação e callbacks de submissão. Onde a instrumentação conseguir observar as regiões, guardar identidade, deslocamento, tamanho e tipo de acesso, sem despejar conteúdo. Começar pelos sites compartilhados de `00369A80` e pelos alvos indiretos resolvidos para a cena. Repetir com cenas que exercitem sombras direcionais por RT e as variantes do g-buffer. A coleta delimita o grafo observado. A autorização para permutar depende ainda de revisar os caminhos que a captura não exercita ou de restringir explicitamente o seletor a casos validados com fallback antes do despacho. [Análise dos pontos e riscos](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/ANALISE.md)

## 3. Critérios para um futuro braço de prioridade

Primeiro validar **FIFO nativo × seletor novo em FIFO** no mesmo build, com identidade de ordinais e comandos por passe, mesma sequência de entrega, sinais/waits e cobertura das variantes inline. Depois medir **seletor em FIFO × P1 antecipada apenas quando pronta**. Acrescentar outras fases longas individualmente. Guardar o evento em que o slot tornou-se elegível, início real do callback, tempo aguardando o predecessor no repasse, bloqueio por reserva e qualquer mudança do último worker. O cenário precisa passar os mesmos controles de paridade visual para iluminação, sombras, materiais, geometria e água, incluindo movimento e reinício da sessão. A coleta Tracy explica a mudança. O A/B de desempenho usa o build release sem Tracy, janelas aquecidas e controles repetidos. Registrar FPS mediana e p10, p99 e máximo de frametime, e qualquer espera sem progresso ou Device Removed. A referência do objetivo é 33,3 ms por quadro, p10 ≥ 27 FPS, p99 ≤ 50 ms e zero quadros acima de 100 ms.
