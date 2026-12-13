# Sant-VI Fase 2.5 · P0-C

Base isolada `9d90fec`. Na sessão 09, o máximo local foi 7.620 MiB para orçamento de 7.067 MiB. Havia 161 MiB livres no DEFAULT e 301 MiB em texturas no pico. A folga posterior chegou a 566 MiB no DEFAULT e 619 MiB em texturas, com maior vão DEFAULT de 44 MiB. Mesmo devolver toda a folga no pico ainda deixaria 91 MiB acima do orçamento. A conta de bytes vivos e o custo de preencher a memória no retorno têm de acompanhar a medição de blocos devolvidos.

## Opções da Fase 2.5

| Opção | Caminho e contraste |
|---|---|
| `LARP_TEX_COMPACT=adaptive` | Comparar desligado, `1` da Fase 2 (atalho 15) e `adaptive`. O modo adaptativo limita o bloco superior a 32 MiB. Usa o índice por heap alimentado pelo drain existente dos handles e exige os bytes e a quantidade de alocações do C++ para evacuar um bloco inteiro. |
| `LARP_HELD_FIT=packed` | Comparar desligado, `1` da Fase 2 (22) e `packed`, primeiro com chunks de 4 MiB. Prefere menos chunks novos, depois menos chunks ociosos reativados e menos fronteiras cruzadas. Mantém as alocações anteriores onde estão. O limite da busca é 128 posições por buffer em até 12 buffers. |
| `LARP_GEOMETRY_MIB=1` | Contraste 23. Medir separadamente com o encaixe antigo e com `packed`. Chunks de 1 MiB permitem liberar porções menores, mas podem aumentar mapeamentos e a carga de gravação. |
| `LARP_TILE_HEAPS=rt`, depois `split` | Contrastes 24 e 25. Isolam primeiro tiles fixos de RT e depois geometria. Mantêm a reserva DEFAULT compartilhada entre classes. O efeito sobre capacidade mínima e recriação precisa ser medido em cada braço. |
| `LARP_HEAP_SPARE=adaptive` | Em `split`, uma reserva vazia de 16 MiB pode servir para RT fixo ou geometria. O empréstimo exige heap vazio, do mesmo tamanho e com o mesmo tipo. Continua havendo uma reserva DEFAULT para as classes. Se outra classe acaba de esvaziar, a política favorece a reserva que acabou de ser usada. Uma falha ao criar heap em DEFAULT aguarda 250 ms na classe afetada antes de tentar outra criação. |
| `LARP_GEOMETRY_MOVE=adaptive` | Comparar 25 (sem mover), 26 com `1`, e 26 com `adaptive` mantendo `split`. Seleciona só um heap de geometria por rodada, com até 8 MiB vivos e destino em heaps já mais cheios. Recua durante expansão da geometria e acima do intervalo de trabalho. Mantém a VA e a ordem COPY → graphics → COPY usadas pela produção. |
| `LARP_CARD_HEAPS=ends64` | Contraste 16. Manter `ends128` para avaliar primeiro as outras flags. Na Fase 2, reduzir a capacidade e mover geometria melhoraram a reserva da carga sintética, mas o braço com 96 MiB a menos teve +116% no ciclo mediano de recriação e cópia. O ensaio de retorno é parte do critério para avançar com 64 MiB. |

As opções novas são independentes e opt-in. RT, mips visíveis, formato, qualidade gráfica e a margem da Fase 2 seguem o perfil de controle. O realocador de texturas trabalha em pools de streaming. Ele copia o recurso inteiro, incluindo todas as camadas e todos os mips. Recursos de alvo, formatos multiplanares, texturas graváveis e mudanças de mip em andamento ficam fora da seleção. Não há descarte extra do cache da camada para compactar.

### Ordem e custo da compactação

- A sondagem de texturas roda no máximo a cada 250 ms em uso acima do alvo. Examina até oito blocos candidatos por tentativa, com até 12 texturas e 8 MiB num bloco. Usa um limite de 24 handles, 64 slots contados antes da reserva e 650 µs entre chamadas de colocação. Uma chamada individual do driver pode ultrapassar esse tempo. Reserva em heaps existentes e desfaz todo o lote se faltar destino ou a ocupação mudar antes do envio.
- Para republicar uma textura visível, a submissão deve observar conclusão anterior nos contadores do host ou nas fences de graphics e compute. Enquanto a janela está armada, um teste barato das fences pode aproveitar uma submissão posterior sem esperar pela GPU nem refazer a sondagem nativa. A cópia vai na fila graphics antes dos uploads de mip e das listas. Descritores de listas já gravadas podem continuar usando a referência antiga. As duas alocações ficam retidas pela fence.
- Um lote exclusivamente de cache pode copiar com outros trabalhos em voo. A fila graphics ordena a cópia após os consumidores anteriores. A entrada de cache só troca de recurso depois da conclusão da cópia e se ainda tiver a mesma identidade e zero usuários. Se a textura voltar à demanda nesse intervalo, o cache serve a versão original e descarta a substituição.
- O modo de texturas recua por 500 ms após uma reserva fracassada, por 750 ms após um envio e por 1,5 s quando a procura por blocos novos indica repovoamento. O scanner não remove recursos de outros heaps nem força uma reinicialização de cache. D3D12MA pode manter o primeiro bloco vazio de cada pool enquanto houver orçamento. `submitted=true` registra trabalho enviado. A devolução física precisa aparecer na capacidade do pool e na leitura DXGI, considerando fences e referências pendentes.
- `LARP_F2_TRACE=1` inclui `texture_probe`, `texture_evacuation`, `texture_kept_copy`, `texture_publish` e `geometry_evacuation`. Correlacionar com `texpool`, `default`, `heap_exit`, mips descartados/recriados, uploads, p95/p99 e marcos equivalentes. Os tempos das sondagens são de CPU e o tempo de publicação de descritores sai em evento próprio.

## Testes que a coordenação pode executar

Comandos a partir da raiz da árvore isolada, com o mesmo toolchain, adaptador e flags não listadas por braço. Executar uma instância de cada vez. Os ensaios de GPU criam um dispositivo próprio. Os helpers de geometria e heaps desta base selecionam a 5060 Ti da bancada. A pressão é sintética e delimitada, sem forçar exceder o orçamento real da placa.

```powershell
cargo test --offline --locked -p larp-gpu --lib transient_growth_postpones
cargo test --offline --locked -p larp-gpu --lib packs_inside_live_chunks
cargo test --offline --locked -p larp-gpu --lib does_not_count_a_chunk_twice
cargo test --offline --locked -p larp-gpu --lib only_empty_compatible_tile_spares
cargo test --offline --locked -p larp-gpu --release --lib texture_compaction_d3d12_replay -- --ignored --nocapture
cargo test --offline --locked -p larp-gpu --release --lib texture_compaction_pressure_ab -- --ignored --nocapture
$env:SANT_MEM_BA = '1'
cargo test --offline --locked -p larp-gpu --release --lib texture_compaction_pressure_ab -- --ignored --nocapture
Remove-Item Env:SANT_MEM_BA
$env:LARP_CARD_HEAPS = 'ends128'
$env:LARP_TILE_HEAPS = 'split'
$env:LARP_HEAP_SPARE = 'off'
cargo test --offline --locked -p larp-gpu --release --lib d3d_tile_spare_ab -- --ignored --nocapture
$env:LARP_HEAP_SPARE = 'adaptive'
cargo test --offline --locked -p larp-gpu --release --lib d3d_tile_spare_ab -- --ignored --nocapture
$env:LARP_HEAP_SPARE = 'off'
cargo test --offline --locked -p larp-gpu --release --lib d3d_packed_working_set -- --ignored --nocapture
$env:SANT_MEM_BA = '1'
cargo test --offline --locked -p larp-gpu --release --lib d3d_packed_working_set -- --ignored --nocapture
Remove-Item Env:SANT_MEM_BA
$env:SANT_MIX = '1'
foreach ($mode in 'off', '1', 'adaptive') {
    $env:LARP_GEOMETRY_MOVE = $mode
    cargo test --offline --locked -p larp-gpu --release --lib d3d_relocate -- --ignored --nocapture
}
```

- `texture_compaction_pressure_ab` usa BC7 com duas camadas e RGBA8 3D, ambos com cinco mips. Os dois braços usam metadados nativos para montar a mesma fragmentação. A usa as texturas originais. B realoca em blocos já existentes, confere o estado da fonte e verifica todos os bytes úteis após a fence e após cada ciclo de retorno. Mantém 256 MiB auxiliares no dispositivo. Registra a capacidade dos pools e DXGI com duração de colocação, cópia, readback e retorno.
- `d3d_packed_working_set` usa o seletor de produção e a trilha da primeira posição livre sobre um fixture com buracos nas fronteiras. Espera um conjunto de 48 MiB mapeados em A e 16 MiB em B. Verifica cada palavra das regiões mapeadas, VA e tempos com buffers DEFAULT concorrentes no mesmo dispositivo. Isso é uma regressão física sintética para encaixe, sem representar a distribuição de peças da sessão 09.
- `d3d_tile_spare_ab` alterna RT e geometria e confronta os IDs de criação dos heaps. Espera sete gerações no controle e uma com empréstimo, com uma reserva de 16 MiB, padrão de 1 MiB conferido byte a byte em cada passo e mapeamentos desfeitos antes da devolução.
- `d3d_relocate` verifica 80 MiB, VA, cancelamento pré-envio e ordenação COPY/graphics. Com `SANT_MIX=1` mede ciclos de pressão por RT e buffers e confere 8 MiB de cópias transitórias por ciclo. Repetir com `LARP_GEOMETRY_MIB=1` e `4`. Para comparar com os números da Fase 2 é preciso reexecutar o controle desta suíte, que agora inclui o readback transitório.
- O ensaio de texturas verifica os pools, as reservas e a cópia D3D12, mas o índice de handles e a republicação de descritores dependem da execução integrada. Os limites e as decisões de ativação ainda precisam dos dados pareados de 02 × 15. Para uma redução de uso local demonstrada, exigir queda no pico e após retorno, menos reconstruções por byte devolvido e p95/p99 dentro da faixa A/A.

## Integração

O ponto atual em `host.rs` já consulta `compaction::enabled()` antes de `texture_send` em submissões graphics do título. Basta manter esse ponto e chamar a rotina sob a trava de submissão, antes das listas do título e antes dos novos uploads de mip. A seleção adaptativa usa `mips::sent` a partir do drain e a atualização dos descritores usa a mesma entrada de `host/compact.rs`. Nenhuma alteração de integração é necessária para o patch atual. A compilação, os testes e as medições D3D12 ficam pendentes para a coordenação.
