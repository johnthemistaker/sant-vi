# Sant-VI 3ebf188 · duas sessões de 11/12/2026

A candidata merece ser preservada para comparação. Reprovo a fluidez desta versão. As maiores interrupções coincidem quase integralmente com criação e espera por PSOs. A pressão de VRAM persiste inclusive nos trechos fluidos. As duas sessões usam a mesma candidata e configurações idênticas. Faltam controle pareado, trajeto idêntico e marcação de menus para atribuir o ganho percebido a uma mudança específica.

## Console, imagem e execução

Os dois config.json têm SHA-256 idêntico. O argumento --console series-x chega a [run.rs](S:/Sant-VI-dev/runtime-20261211/src/apps/larp/src/run.rs:81), que configura e consulta o estado utilizado pelo runtime. A linha 4 dos [logs da primeira](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195237-073/play.log:4) e da [segunda](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.log:4) confirma Xbox Series X. O mapeamento do dispositivo [distingue X de S](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-hle/src/modules/xsystem.rs:163). O jogo propôs 3840×2160 e o runtime aplicou 1920×1080, motion blur desligado, desired_fps 40, iluminação alta e reflexos médios. O parâmetro 40 não prova uma taxa efetiva de 40. Texturas Full no arquivo privado.

O ambiente substituiu DLSS e FG 2× gravados no INI por XeSS e FG desligado. Os contextos XeSS indicam renderização máxima de 1280×720 e saída 1920×1080. A escala 2/3 é chamada de Ultra Quality neste [mapeamento XeSS](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/xess.rs:319). A mensagem antiga do atalho dizia Qualidade. Corrigi o texto, mantendo os parâmetros. As linhas de Streamline informam disponibilidade. Nenhuma ativação de FG aparece depois.

## Recortes e métricas

Usei blocos completos de intervalos entre retornos de Present após a inicialização do XeSS, anteriores ao pedido de fechamento. Isso exclui a transição inicial com uma pausa de 26 s na primeira sessão e o bloco de encerramento de 5,7 s da segunda. Há trechos possivelmente em menus ou transições. FPS = quantidade de intervalos / soma das durações. Percentis por posto superior. O relógio estimado divergiu em até 73 µs entre blocos vizinhos. As amostras de memória foram associadas por horário com tolerância final de 100 ms.

| Métrica | 19h52 | 19h59 |
|---|---:|---:|
| Recorte local | 19:54:21–19:58:25 | 20:02:00–20:08:05 |
| Intervalos / segundos | 4.314 / 243,89 | 6.230 / 364,87 |
| FPS efetivos com pausas | 17,69 | 17,07 |
| Mediana / p95 / p99 em ms | 34,81 / 64,43 / 350,03 | 36,57 / 76,95 / 327,24 |
| Maior intervalo em s | 13,664 | 17,667 |
| Acima de 100 ms, com PSO / total | 103 / 115 | 101 / 168 |
| Tempo com PSO nesses intervalos | 85,15 de 91,72 s | 102,93 de 120,00 s |
| Acima de 1 s, com PSO / total | 16 / 16 | 15 / 15 |
| Tempo com PSO acima de 1 s | 59,23 de 60,90 s | 75,03 de 76,74 s |
| União das esperas em todo o recorte | 86,90 s | 104,27 s |
| VRAM local máxima observada | 7.235 MiB | 7.871 MiB |
| Maior excesso sobre orçamento DXGI | 196 MiB | 873 MiB |
| Leituras acima do orçamento | 20 / 23 | 31 / 32 |

O trecho de 20:05:01,494 até 20:05:16,793 entregou 459 intervalos em 15,30 s, cerca de 30 FPS, sem espera de PSO registrada. Às 20:05:06 havia 817 MiB de excesso. A partir de 20:05:21,889 a janela seguinte caiu para 13,2 FPS. Mesmo sem pausas de PSO registradas, entre 20:06:56,557 e 20:07:01,695 a taxa foi de 19,27 FPS com 46,05 ms de trabalho gráfico médio por quadro reportado no bloco. Os blocos de timestamps GPU podem chegar atrasados.

Subtrair toda a união de esperas e manter o resto fixo daria 27,48 e 23,91 FPS nesses recortes. É uma conta otimista de sensibilidade. Parte das esperas coincide com outros trabalhos e as filas mudariam. A mediana dos tempos médios de XeSS nos blocos que o listam ficou em 0,91 e 0,915 ms. Trocar o upscaler ajuda a comparar imagem e custo, mas dificilmente explica pausas em segundos.

## Por que a antecipação falhou em proteger as partidas

O [caminho de espera](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make.rs:539) permite que a própria thread crie o PSO. Outras podem esperar o mesmo resultado. O log só registra esperas a partir de 50 ms. Reconstituí os intervalos pelo horário final menos a duração inteira em ms, uni sobreposições e interseccionei com os intervalos de Present. Isso mede simultaneidade e não determina quanto é tradução de shader, tempo no driver, I/O ou tempo de GPU.

- Na primeira, o frame 5774 acumulou duas criações compute de 6.050 e 7.568 ms. O frame 6306 do trecho enviado ficou depois do último bloco de Present exportado. Uma única janela de cerca de 7,15 s explica as quatro linhas simultâneas. Não a somei à estatística.
- Na segunda, o [frame 5119](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1187) teve três criações compute em sequência de 4.907, 6.735 e 5.854 ms, além de esperas menores. Do intervalo de 17,667 s, 17,582 s coincidem com PSOs.
- A [janela de antecipação](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:17) dura até 90 s, guarda até 64 objetos e também fecha a partir de [3.000 draws por quadro](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/host.rs:13992). Aceita criações que o título já apresentou. Na primeira, 92 construídos, 6 retirados diretamente, 58 expirados. Na segunda, 70 construídos, nenhum retirado diretamente, 64 expirados às 20:01:39 e XeSS inicializado às 20:01:56. Os demais podem beneficiar o disco. O contador taken não mede acertos de cache em disco.
- O inventário encontrou 2.588 blobs de referência e 3.159 privados. Nas 43 criações made_here=true de pelo menos 1 s, houve exatamente um arquivo por término em ±5 ms, todos distintos e ausentes na referência. Maior diferença absoluta de 1,459 ms. É correlação temporal forte. O log não traz a chave do PSO para identificação definitiva. Os 43 eventos são criações, enquanto as 31 pausas são intervalos apresentados. Uma pausa pode reunir várias criações.
- O Windows registrou AppHangTransient às 19:57:51, AppHangB1 às 19:58:38 e Application Hang 1002 às 19:58:41. O código -805306369 isolado não identifica a causa. Na segunda houve AppHangTransient às 20:03:14 e fechamento de janela às 20:08:11, seguido de timeout de suspensão. Não encontrei evidência de remoção do dispositivo ou falha de alocação que explique o encerramento.

## VRAM e decisões de engenharia

A opção de streaming 2800 altera metas de categorias. O pool nativo continua em 6.236 MiB e a VRAM total abrange também outros recursos. A [contabilidade](S:/Sant-VI-dev/runtime-20261211/src/crates/larp-gpu/src/hostmem.rs:335) inclui espaço livre dentro de heaps em uso. Memória compartilhada do sistema não é automaticamente paginação. As amostras não provam vazamento nem fornecem contadores de residência.

Às 20:04:25 o consumo era de 7.819 MiB para 6.946 de orçamento. Mesmo uma devolução hipotética dos 524 MiB livres nesses heaps deixaria 349 MiB de excesso. Geometria ocupava 1.776 MiB, RT 677 e mips guardados zero. Às 20:05:27 houve [pico de uso de 7.871 MiB](C:/Sant-VI-dev/runtime-20261211/partida/logs/20261211-195930-905/play.err:1746) com 1.006 MiB livres dentro dos heaps, dos quais 348 em texturas. A meta interna era 6.592 MiB, diferença de 1.279 MiB. Entre 20:04:25 e esse pico, a geometria e RT caíram 462 MiB juntos enquanto o espaço livre interno subiu 482 MiB. Isso justifica investigar retenção após picos e quais blocos podem ser efetivamente devolvidos.

A representação indexada reduziu os bytes computados para cópias auxiliares de posições em 38,7% e 37,5% frente ao equivalente expandido desses registros. Isso não mede redução da VRAM residente nem ganho líquido de FPS. As capturas não isolam o custo extra de leitura. Houve 67 intervalos acima de 100 ms sem sobreposição de espera registrada na segunda, inclusive três acima de 500 ms.

1. Priorizar a identificação por chave, custos por fase e predição por tempo de criação e primeiro uso. Separar o fim da admissão da expiração de objetos e testar a chegada ao mundo com atraso variável. Preservar a renderização correta. Desligar esperas pode perder trabalho gráfico.
2. Medir ocupação por heap, maiores intervalos contíguos, vida de tiles, fences, residência e pressão após mudanças de cena. Avaliar alocação e devolução com a sequência real e atacar também o volume vivo de geometria e cópias. Reduzir apenas os mips retidos oferece pouca margem aqui.
3. Comparar DLSS e XeSS sem FG na mesma rota e com cache equivalente. O novo atalho usa o cache privado já enriquecido pelas duas runs. Uma terceira passagem isolada tem viés de aquecimento. Alternar a ordem e avaliar p95, p99, segundos em pausas e orçamento além de FPS. Manter FG fora da primeira comparação.

## Evidências

[Analisador](analisar.py) · [resumo](resumo.json) · [eventos do Windows](eventos.csv) · [hashes dos logs](fontes.csv) · [inventário de cache congelado](inventario-cache.json) · [gráfico](comparativo.html). Há CSVs de intervalos, janelas, PSO, blobs, memória, GPU e RT numerados por sessão. O analisador lê os logs originais e o inventário salvo. Duas execuções reproduziram os hashes do resumo e das correspondências de blobs.

O [atalho DLSS](C:/Sant-VI-dev/runtime-20261211/Jogar%20Sant-VI%20-%20DLSS%20Qualidade.cmd) usa o mesmo pacote, parâmetros, save e cache privados. O modo verificar dos três atalhos passou sem iniciar o jogo. A única diferença da nova configuração contra as duas runs é LARP_UPSCALER=dlss. A inicialização efetiva do DLSS ainda requer uma partida.

