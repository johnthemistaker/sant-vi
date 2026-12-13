# R3 — Medição da fila de fases

Usar save 70%, DLSS Qualidade, DXR ativo, texturas `full`, mesmo INI e cache aquecido. Os dois braços usam o mesmo executável Tracy. O controle serve para medir a perturbação dos probes.

| Roteiro | Duração | Janela de desempenho | Janela Tracy |
|---|---:|---|---|
| `r7-parado-pos-ligacao.txt` | 340 s | 235–335 s | `-Tracy '250,5'` |
| `r8-andar-pos-ligacao.txt` | 340 s | 230–320 s, percurso de movimento | `-Tracy '260,5'` |

## Braços e chamadas

No PowerShell, para o coordenador executar a partir de uma fila livre. O campo de orçamento fica vazio, como no braço `best` da fila final.

```powershell
$root = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'
$inst = 'C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste'
$exe = "$inst\bin-tracy3\larp.exe"
$harness = "$root\ferramentas\lote-andar.ps1"
$comum = 'LARP_RESOLUTION=1920x1080;LARP_FRAME_GENERATION=off;LARP_SUBRENDER_WORKERS=8;LARP_CORES=fast;LARP_FEDHEAP_DIRECT=1;LARP_FEDHEAP_FAST_DIRECT=1;LARP_FAST_DRAW_STATE=1;LARP_FAST_TABLE_REBUILD=1;LARP_DSTORAGE_WORKERS=6'
$ctl = "ctl|$inst|$exe||$comum;LARP_PHASE_TRACE=0"
$fila = "fila|$inst|$exe||$comum;LARP_PHASE_TRACE=1"

pwsh -NoProfile -ExecutionPolicy Bypass -File $harness -Bracos "$ctl,$fila" -Roteiro "$root\roteiros\r7-parado-pos-ligacao.txt" -Segundos 340 -AndarSegundos 0 -Tracy '250,5' -Prefixo 'r3a-r7'
pwsh -NoProfile -ExecutionPolicy Bypass -File $harness -Bracos "$fila,$ctl" -Roteiro "$root\roteiros\r8-andar-pos-ligacao.txt" -Segundos 340 -AndarSegundos 0 -Tracy '260,5' -Prefixo 'r3a-r8'
```

Usar o ambiente base da pilha acima com os demais knobs de diagnóstico no padrão. Confirmar em log a configuração efetiva, os oito workers e `phase trace enabled (phaseq1, native FIFO)` no braço `fila`. O controle fornece as zonas normais para comparar duração de `frame_run_render_phases` e da P1. Se o tempo mudar de modo material entre os braços, repetir a mesma cena na ordem inversa. As mensagens são produzidas sob o lock do FIFO, de modo que a coleta mede uma fila instrumentada.

## Exportação e análise

Executar para cada braço `fila`, na pasta da rodada, com o `captura.tracy` correspondente. O modo `-m` é uma exportação separada em 0.14.1. O script valida a zona que envolve cada quadro quando recebe `--zonas`. O `-f` limita o tamanho do export para o TSV principal. [Código do exportador 0.14.1](https://raw.githubusercontent.com/wolfpld/tracy/v0.14.1/csvexport/src/csvexport.cpp)

```powershell
$x = 'C:\Users\joaop\Projetos\ferramentas-perf\tracy-0.14.1\bin\tracy-csvexport.exe'
$r3 = 'C:\ReC-relatorios\_work\runtime-30fps-20261207\R3'
$c = '.\captura.tracy'
$tab = [string][char]9

& $x -m -s $tab $c | Set-Content -Encoding utf8 .\fase-mensagens.tsv
& $x -u -s $tab -f 'frame_run_render_phases' $c | Set-Content -Encoding utf8 .\fase-zonas.tsv
python "$r3\ANALISAR-FASES.py" --mensagens .\fase-mensagens.tsv --zonas .\fase-zonas.tsv --saida .\fase-quadros.tsv
```

Para inspecionar o corpo de P1, exportar também as zonas individuais com `-f 'title records phase 1:'` e `-f 'draw: bind'`, em chamadas separadas. Os timestamps `ns_since_start` das zonas e `total_ns` das mensagens têm a mesma origem na captura. O TSV traz o início absoluto de cada quadro em ns, a partir do qual os demais tempos em ms são relativos. O TID da coluna `thread` do export de zonas pertence ao Tracy. Os TIDs de produtor/render/worker do TSV são do Windows.

Ler a distribuição de publicação no FIFO, espera até o pop, profundidade, ocupação dos workers e distância até o último worker da onda. Comparar `p1_titulo_ate_fifo_ms` com `p1_espera_fifo_ms` e `p1_pop_ate_callback_ms`. Se a P1 entrar tarde, usar `fase_anterior_titulo`, `title_wait_begin/end`, as fases inline e o repasse da onda anterior para localizar o intervalo perdido. Em quadros que apontem P1 cedo, inspecionar `object_begin/end`, `reserve_init` e `reserve_begin/end` antes de interpretar a estimativa. `reserve_begin/end` mede a rotina nativa de espera, que também pode retornar sem bloquear.

Usar `estado=ok` para as estatísticas da P1 paralela. O TSV também discrimina P1 inline, ausência, repetições e quadros parciais, com contagens no stderr. A estimativa de encurtamento desloca P1 até a publicação no FIFO, mantendo o trabalho dos demais slots fixo. A coluna `estimativa_so_fila_ms` limita o deslocamento à espera entre publicação e pop. Nenhuma delas é uma medição de FPS. [Analisador](/C:/ReC-relatorios/_work/runtime-30fps-20261207/R3/ANALISAR-FASES.py)

