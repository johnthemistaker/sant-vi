# Sant-VI | PSOs sob demanda

**Candidata offline, sem promoção.** Nos 24 pares principais houve redução do tempo até a submissão nos dois sentidos da alternância. O caso com bytecode pronto passou de 1.812,6 para 976,6 ms por lista, com um pico individual pior. O ganho medido é de tempo de CPU até a submissão e de espera por PSOs em carga independente na RTX 5060 Ti. Não foram medidos FPS da candidata, imagem do jogo, folga de VRAM no save, estabilidade em missão, latência de entrada ou geração de quadros. Nenhum executável do jogo ou do Vereda foi iniciado. Não houve preload ou aquecimento do título.

## Por que escolhi esta intervenção

No arquivo de confirmação de 10 de dezembro, o relógio de retorno do Present permitiu reconstruir 655 intervalos completos (29,864 s dos 30,051 s marcados). A média foi 21,93 FPS e o p99 164,929 ms. Os oito intervalos de pelo menos 100 ms somam 3,829 s. A união das esperas longas de PSO cobre 3,626 s desse tempo (94,7%). A divisão por classe foi 1,718 s compute, 1,789 s de gráficos com profundidade e 0,119 s dos demais gráficos. Os tempos são dos registros de espera do host, arredondados em milissegundos, sujeitos à latência de log. O limiar de log é 50 ms.

O controle registrou 21 esperas e 12 criações na própria thread. Cada uma das 12 teve um único arquivo de blob gravado entre −1 e +5 ms do fim da espera. Uma segunda thread frequentemente aguardava o mesmo trabalho. Houve esperas confirmadas no próprio `ready → start → wait_for → claim → make_here → Pending::make → HostPipeline::new → blobs::pipeline`. O quadro não pode usar o objeto antes da criação. Essa coincidência e a pilha identificam a dependência. Só pelos registros não dá para separar compilação do driver, leitura, tradução e contenção interna em cada episódio. Também não dá para atribuir todo o tempo de um quadro a uma única thread.

Se toda a união pudesse ser retirada sem deslocar trabalho nem expor outra dependência, a conta seria 655 / (29,864 − 3,626) = **24,96 FPS**. Esse é um limite aritmético local para o recorte e as esperas registradas. A meta de 30 FPS exige também trabalho sobre os quadros comuns. A hipótese da GPU continua aberta. Não somei tempo de preparo à GPU, nem o intervalo entre listas à duração da criação.

| Captura anterior | Intervalos completos | Pausas ≥100 ms com espera / total | União de esperas no recorte | Cobertura do tempo dessas pausas |
|---|---:|---:|---:|---:|
| 0.5.2 seletiva, FG off | 341 | 8/8 | 15,948 s | 99,0% |
| 0.5.2 confirmação, FG off | 655 | 8/8 | 3,626 s | 94,7% |
| 0.5.2, DLSS-G solicitado | 1.025 | 21/21 | 21,218 s | 97,9% |

Os recortes não formam pares de desempenho. O erro 39 anterior pertence ao caminho Streamline. Nada nesses dados comprova o comportamento do XeSS-FG. A captura de churn da 0.4.15 registrou 33,67 ms na fila gráfica, 14,26 ms de lacunas com submissão ainda não enviada e 11,80 ms de preparo, em outra sessão. Dos 3.226 mips descartados por pressão, 2.370 voltaram a ser solicitados em até 30 s. Com os milhões de recusas da experiência anterior, descartei limitar o pager como forma de comprar VRAM.

As janelas e os registros por linha estão em [evidence](S:/Sant-VI-dev/pso-20261211/evidence), reproduzíveis por [correlate.py](S:/Sant-VI-dev/pso-20261211/correlate.py) enquanto os logs e metadados históricos estiverem disponíveis. O script não escreve nos caches.

## Base e controle

| Árvore | SHA | Decisão |
|---|---|---|
| Vodka 0.5.2 | `9ce1d887eb00ee79cb7f100540f69634b7e74a04` | Base intacta compilada e testada. Tem XeSS-SR e XeSS-FG nativos, fila lazy relevante para o Vereda e capturas de intervalos disponíveis. |
| Clancy 1.7.5 | `fa05f2fd4d6a73352b525dcd40aa8b2179fa9c86` | Comparei manifesto, retenção e histórico de demanda. Usei apenas identificadores do título como votos. Nenhum blob, tradução, receita de driver ou código de Clancy foi importado. |
| LarpCity | `d93712879cbd6f8f25a11f5d1dede96520385793` | Referência local de manifesto e espera. Não há comparação em rua pareada no mesmo perfil. |
| Controle do ensaio independente | `383f3ec8dc702e64eee9cb754d69234a2a6e78fd` | A base com o suporte de teste e a proteção de perfil nos testes. Sem o algoritmo novo. |
| Candidata | `8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57` | Branch `sant/psos`. O commit local de exportação de intervalos `f4c40ca5` foi reaplicado separadamente em `f078695`. |

As cópias locais trazem a GPL v3. As três declaram GPL-3.0-or-later no workspace. A Vodka original de uso histórico 0.4.15 (`7c48fd88`) e a 0.5.2 cadastrada no Vereda não foram substituídas. A comparação com a versão efetivamente escolhida para jogar será outra etapa. O último registro de uso do Vereda que consultei era Clancy em Series S, inadequado como controle da meta Series X. O catálogo do Vereda usa 2.800 MiB na Vodka e 3.200 MiB no Clancy. Na primeira o valor escala alvos de categorias mantendo o total nativo. No segundo substitui o orçamento total pedido pelo título. Não alterei nenhum desses limites.

## Algoritmo e revisão

1. [Criações e fila](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/make.rs:957) continuam compartilhadas pela chave real dos estágios e estado gráfico. Sob demanda estrita, o histórico local e uma lista opcional ordenam somente objetos que o título realmente criou. Não se recria a lista toda a partir de receitas gravadas. O modo lazy sem histórico aprende ao primeiro uso. Quando a previsão está desligada, não há leitura nem gravação da lista nova.
2. [Admissão](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:183) usa duas threads existentes no máximo, respeitando o limite local de workers. Prioridade para pedidos reais. A previsão aguarda o dispositivo e o heartbeat, exige pelo menos 4 GiB de commit disponível e uso local abaixo do alvo do gerenciador de memória. Para em caso de pressão, no bloco com média de 3.000 draws ou mais ou ao fim de 90 s. A fila especulativa fica fora de WAITING e da barreira de carga. Chamadas ao driver já iniciadas não são canceláveis.
3. [Coordenação por chave](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:349) mantém até 64 sucessos não submetidos em uma lista privada. Se o pedido chega durante a criação, ele pode receber o objeto ao fim dela. O primeiro uso publica em `Pending::made` pelo caminho de produção. O `peek` não enxerga resultados especulativos. A lista de prontos pode soltar somente objetos sem submissão. Os publicados permanecem nos mesmos proprietários de longa duração. A implementação não encurta nenhuma vida útil depois de comandos ou antecipa uma fence. O limite de 64 é de objetos retidos pela lista, não um teto de bytes do driver, de traduções, de assinaturas raiz ou do acervo em disco.
4. [Identidade e falha](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline.rs:435) mantêm a chave do tradutor e do blob. Uma falha especulativa não grava `None` permanente, nem executa o fallback de shader ou geometria antes da demanda. A inicialização fria por shader é serializada. A decisão de recuperar um blob inválido ou rejeitado continua no fluxo original. A publicação do histórico usa arquivo temporário, hash BLAKE3, tamanho máximo e rename sob a trava do escritor. Os pedidos reais treinam o histórico. Quad mask continua no mecanismo original.
5. [Leitura antecipada](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/blobs/stage.rs:15) verifica tamanho e hash antes de guardar bytes em RAM privada. Teto acumulado de 16 MiB de payload, até 128 leituras e 1 MiB por arquivo, além de buffers transitórios e metadados. O driver valida o PSO na demanda. O teste desliga só esta parte para medir seu custo. Não houve transferência de texturas para memória compartilhada.
6. [Controle de concorrência](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/make/ahead.rs:22) aguarda 12 ms na abertura da janela e suspende novas previsões durante um primeiro pedido sem previsão ou previsto mas ainda na fila e por mais 100 ms após sua conclusão. O ajuste nasceu da regressão com previsões incorretas. Não há espera ativa no caminho do draw. A saída cancela a fila residual e concede até 2 s para trabalhos especulativos em curso antes do flush normal. Se houver timeout, pode faltar o último blob. Não é uma garantia de persistência diante de processo encerrado à força.

## O que o histórico prevê

Os dados de entrada vêm de uma cópia física privada de `created-pipelines.bin` e de listas de identificadores de uso. O teste `catalog` recalculou 83.494 chaves distintas pelos descritores da Vodka. O conjunto Clancy anterior contém 932 dispatches e 1.118 draws distintos, dos quais 1.949 chaves correspondem ao catálogo. O posterior tem 1.166 e 2.339, dos quais 3.117 correspondem (1.166 de compute e 1.951 gráficas). O primeiro histórico é prefixo do segundo. Eles não são amostras independentes.

[identity.py](S:/Sant-VI-dev/pso-20261211/identity.py) e [graphics.py](S:/Sant-VI-dev/pso-20261211/graphics.py) extraem os serializadores da base e usam as traduções VSH1 já existentes somente como dados para reconstruir os nomes dos blobs. A configuração de referência usa wave 32, NVIDIA, limites de views 999.999 e 606.782 e priming fixo dos 27 samplers. A serialização da descrição de root é feita em CPU. Não criam dispositivo, root signature, shader novo ou PSO do título. O hash de estado, o DXIL já presente e o nome no disco precisam coincidir. Tentei as duas possibilidades de escrita de memória e, nos gráficos, a presença de layout de entrada. Não inferi as substituições que faltam, GS gerado ou variantes quad. A busca gráfica foi restrita às receitas votadas. Outras receitas podem compartilhar um blob. Identificação por horário e hash compatível é evidência indireta, não um log de chave por draw.

Na confirmação, 6 de 6 criações longas de compute e 4 de 6 gráficas deram uma correspondência única no conjunto testado. O histórico menor contém 8 dessas 10. O maior contém as 10. As demais duas seguem sem atribuição. No recorte seletivo houve 11 correspondências em 13 e no de DLSS-G, 19 em 31. [Detalhes por linha](S:/Sant-VI-dev/pso-20261211/evidence/coverage.json)

As chaves compatíveis da confirmação apareciam nas posições 1.666 a 2.596 da lista genérica. [rank.py](S:/Sant-VI-dev/pso-20261211/rank.py) antecipa as 40 chaves correspondentes das três capturas, intercalando compute e gráficos por maior espera histórica dentro de cada classe. As 40 ficam entre as primeiras 48 posições, e as 10 da confirmação entre a 8ª e a 46ª. A lista contém exatamente as mesmas 3.117 chaves. O dado de custo é treinamento. Nem a ordem nem as taxas de acerto reais foram validadas em uma rota nova. Onde o arquivo já está em disco, a fila evita compilar de novo. Uma missão inteiramente inédita pode ter pouca cobertura.

## Prova offline

O código está em [replay.rs](S:/Sant-VI-dev/pso-20261211/src/crates/larp-gpu/src/pipeline/replay.rs). O teste compara a mesma base com e sem a intervenção. A compilação de controle com suporte de ensaio usa a fila e a publicação da tag intactas. Um desvio exclusivo de teste no construtor fornece HLSL sintético com parâmetros distintos e um dispositivo D3D12 independente, sem swap chain. O benchmark percorre `created`, `shared`, a fila real, `ready`, a obtenção de blobs e as chamadas D3D12 de compute e gráficos. No teste, a consulta de memória usa diretamente o adaptador do dispositivo independente. A política de admissão é a mesma. A primeira passada usa os PSOs em ordem, a segunda em ordem inversa. Cada comando grava uma palavra independente. Uma transição antecede a cópia para readback, seguida de sinalização e espera da fence. Todas as palavras são verificadas contra uma função de referência da CPU e os hashes são comparados entre braços. Isso detecta resultados ausentes, incorretos ou de PSO trocado. Não é um teste de dependências entre passes reais, de todos os caminhos de tradução nem de equivalência visual.

O benchmark usa processos novos, caches privados, perfis de teste ausentes, a mesma GPU e a mesma entrada dentro do par. A ordem alterna AB e BA. As sementes mudam entre pares. Não limpei nem desativei o cache implícito do driver ou o cache do Windows. O estado inicial controlado é o dos blobs do aplicativo e dos dados de entrada. No cenário de cache já preenchido os arquivos vêm da mesma cópia do braço A com bytecode pronto. Uma cópia recente em NTFS pode ter custo diferente do cache de uso.

- **FXC e PSO** usa 48 primeiros usos, 36 previstos, 6 previsões incorretas e 750 ms de folga. A compilação FXC faz o papel de um frontend custoso. Seu tempo não equivale ao do tradutor do jogo.
- **PSO com bytecode pronto** usa 64 primeiros usos, 48 previstos, 8 previsões incorretas e 120 ms de folga. O DXBC sintético é produzido por CPU uma vez para o par fora do intervalo medido. O custo dominante deste caso é criar os objetos no driver.
- **Blobs presentes** usa 64 pedidos cobertos, 120 ms de folga e 64 blobs válidos. O teste complementar usa a mesma candidata nas duas pontas com a leitura antecipada desligada e ligada. A cobertura de 100% é um cenário de repetição.
- **Sem folga e erro total** usam 24 primeiros usos. No primeiro há 18 acertos e 3 previsões falsas. No segundo há 12 previsões falsas e zero acertos. O ensaio adicional de 12 pares por caso emprega sementes novas. O cenário de cobertura completa sem blobs usa 32 acertos com 800 ms de folga.

A espera é a soma serial do tempo em `ready` no primeiro uso. O envio começa a ser medido antes das criações e termina imediatamente antes de `ExecuteCommandLists`. Inclui a folga fixa, a barreira e a gravação dos comandos. Não inclui a criação inicial do dispositivo nem o tempo real de GPU. A CPU do processo e o trabalho acumulado nos workers são custos que podem se sobrepor à espera e ao tempo de parede. Em cada linha, uso a mediana e o desvio absoluto mediano (MAD) dos processos. O p99 por processo, pelo posto superior com menos de 100 primeiros usos, coincide com seu máximo. Informo também o pior individual e os percentis agrupados. Nenhum desses números é p99 de gameplay.

## Resultado e limites de engenharia

Nos 24 pares principais, a candidata antecipou o envio em **24 de 24**, inclusive nas duas ordens. No cenário mais isolado, com DXBC pronto e sem blobs de aplicação, a espera cumulativa passou de 1.689,0 para 850,0 ms e o tempo até o envio de 1.812,6 para 976,6 ms. A queda de 46,1% no envio supera os MADs de 67,5 e 53,0 ms. Isso ocorreu em uma lista com 64 primeiros usos e 64 repetições. O p99 dos 512 pedidos por braço passou de 77,48 para 37,07 ms. O pior individual **piorou de 85,39 para 118,82 ms**. O cronômetro inclui possível sobreposição e contenção no driver. O teste não prova que todos os hitches ficam menores.

A leitura foi isolada mantendo o mesmo binário e os mesmos blobs. Oito de oito pares favoráveis, 185,0 → 37,5 ms de espera e 309,9 → 162,9 ms até o envio. O consumo de CPU do processo subiu de 335,9 para 343,8 ms nessa comparação. A soma de trabalho no driver não inclui leitura antecipada e a soma de tempo nas chamadas não mede ciclos de CPU. O ensaio geral com blobs prontos teve criação inicial de dispositivo e recursos de 312,8 → 521,3 ms, antes de iniciar a previsão, e processo completo de 919,1 → 873,9 ms. Não há ganho de boot estabelecido.

Com bytecode pronto houve em mediana 66 criações para 64 usos. Commit de processo +12,13 MiB. Com FXC, 50 para 48 e +14,62 MiB. O registro das criações custou aproximadamente 2,2–2,5 ms extras por execução nos cenários principais. A barreira permaneceu abaixo de 0,1 ms em mediana e o trecho após a fence, incluindo leitura e gravação, acrescentou perto de 1,6–1,7 ms. Não incluir esse intervalo no tempo da GPU. Os dados DXGI são o maior de quatro snapshots por processo, sem amostragem contínua, de uma cena sintética pequena. Não demonstram economia de VRAM, deslocamento relevante para memória compartilhada ou viabilidade de FG na rua.

**Regressões e correções.** A primeira abordagem continuava compilando previsões inúteis. A versão com uma pausa apenas para chaves ausentes ainda permitia concorrência quando a demanda alcançava a fila antes do worker. Em um ensaio diagnóstico sem folga houve uma espera de 1.681,8 ms. O commit `654bc4e` passou a tratar também esse caso como erro de previsão. Nas duas séries finais adversas a mediana de criações foi 24 para 24 usos. No primeiro grupo de quatro pares, o envio piorou 8,2 ms sem folga e 12,1 ms com nenhum acerto. Nos 12 pares adicionais, 968,2 → 929,4 ms e 923,7 → 903,6 ms, respectivamente. A dispersão do controle supera essas diferenças. Considero os dois casos sem ganho demonstrado. Melhorou a proteção contra trabalho inútil. Não garanto que todo outlier tenha sido causado pelo algoritmo nem que não voltará.

**Validade.** As 68 comparações finais verificadas abrangem 5.632 comandos por braço. Os 13 processos de estresse e o teste de integração da lista privada são adicionais. Descartei as séries iniciais com perfil divergente. Outra série diagnóstica com o mesmo executável nas duas pontas mostrou forte efeito de ordem na criação fria do driver. Por isso a comparação principal usa programas de teste distintos sem associação de perfil e alterna a ordem. A leitura isolada usa blobs já presentes e o mesmo executável. Não extrapolar acertos de 75% ou 100% para missões. Não somei ganhos das duas partes.

[Dados principais](S:/Sant-VI-dev/pso-20261211/evidence/final/pairs.csv) · [Leitura isolada](S:/Sant-VI-dev/pso-20261211/evidence/final-reads/pairs.csv) · [Piores casos adicionais](S:/Sant-VI-dev/pso-20261211/evidence/final-tails/pairs.csv) · [Log de execução](S:/Sant-VI-dev/pso-20261211/logs/final-measured-20261211-181342.log). Os JSONL adjacentes guardam a ordem, os tempos individuais e os hashes. Cada linha das tabelas é A → B. Na linha de leitura, A é a própria candidata com a antecipação de leitura desligada. Os valores com ± indicam mediana e MAD. As demais colunas são medianas, exceto p99 agrupado, maior individual e contagem total ≥50 ms.


### Tempo no caminho crítico, ms

| Carga | Pares | Espera A → B | Até o envio A → B | Até o fim do flush A → B | B mais rápido até o envio |
|---|---:|---:|---:|---:|---:|
| Bytecode pronto | 8 | 1689,0 ± 67,6 → 850,0 ± 52,5 | 1812,6 ± 67,5 → 976,6 ± 53,0 | 1815,8 → 981,3 | 8/8 |
| FXC e PSO | 8 | 2427,4 ± 89,1 → 778,1 ± 38,2 | 3179,9 ± 89,1 → 1532,2 ± 38,4 | 3182,4 → 1536,5 | 8/8 |
| Com blobs | 8 | 187,8 ± 37,3 → 22,6 ± 1,7 | 310,6 ± 37,3 → 147,2 ± 2,4 | 313,7 → 152,3 | 8/8 |
| Só leitura, off → on | 8 | 185,0 ± 24,0 → 37,5 ± 16,6 | 309,9 ± 24,4 → 162,9 ± 17,6 | 314,2 → 168,2 | 8/8 |
| Todos previstos | 4 | 1395,3 ± 103,3 → 0,1 ± 0,0 | 2197,1 ± 103,6 → 803,5 ± 0,2 | 2199,4 → 807,9 | 4/4 |
| Sem folga, inicial | 4 | 921,3 ± 21,7 → 927,3 ± 75,8 | 922,5 ± 21,8 → 930,7 ± 75,8 | 924,7 → 934,3 | 2/4 |
| Nenhum acerto, inicial | 4 | 902,6 ± 47,5 → 912,3 ± 79,6 | 903,8 ± 47,6 → 915,9 ± 79,7 | 906,2 → 919,6 | 2/4 |
| Sem folga, adicional | 12 | 966,8 ± 87,0 → 926,0 ± 29,4 | 968,2 ± 87,1 → 929,4 ± 29,4 | 971,1 → 933,5 | 9/12 |
| Nenhum acerto, adicional | 12 | 922,6 ± 69,7 → 900,3 ± 16,4 | 923,7 ± 69,7 → 903,6 ± 16,4 | 925,9 → 907,7 | 7/12 |

### Cauda de espera por PSO, ms

| Carga | Pares | p95 da execução | p99 da execução | p99 agrupado | Maior individual | Pedidos ≥50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Bytecode pronto | 8 | 33,29 → 27,42 | 76,56 ± 7,41 → 35,61 ± 6,80 | 77,48 → 37,07 | 85,39 → 118,82 | 16 → 2 |
| FXC e PSO | 8 | 62,82 → 58,66 | 89,68 ± 3,85 → 60,72 ± 5,88 | 91,63 → 68,97 | 106,64 → 74,80 | 158 → 59 |
| Com blobs | 8 | 3,75 → 0,46 | 10,66 ± 5,13 → 0,85 ± 0,12 | 13,72 → 0,96 | 479,51 → 378,73 | 5 → 2 |
| Só leitura, off → on | 8 | 3,42 → 0,59 | 11,14 ± 7,76 → 2,50 ± 1,78 | 13,34 → 3,22 | 470,98 → 386,25 | 5 → 2 |
| Todos previstos | 4 | 56,26 → 0,02 | 83,16 ± 4,29 → 0,04 ± 0,00 | 85,63 → 0,04 | 95,89 → 0,04 | 18 → 0 |
| Sem folga, inicial | 4 | 46,84 → 47,88 | 68,32 ± 9,94 → 56,82 ± 1,23 | 80,28 → 58,14 | 80,28 → 58,14 | 3 → 5 |
| Nenhum acerto, inicial | 4 | 47,11 → 46,20 | 82,00 ± 6,05 → 57,13 ± 1,74 | 92,83 → 63,47 | 92,83 → 63,47 | 5 → 7 |
| Sem folga, adicional | 12 | 48,85 → 47,01 | 87,08 ± 8,87 → 62,88 ± 11,78 | 94,58 → 78,83 | 101,81 → 82,24 | 28 → 11 |
| Nenhum acerto, adicional | 12 | 46,40 → 44,46 | 83,76 ± 16,91 → 61,66 ± 7,59 | 103,95 → 67,89 | 107,51 → 75,68 | 16 → 13 |

### Inicialização e custos deslocados

| Carga | Pares | Dispositivo e recursos, ms | Criações antes da folga, ms | Barreira, µs | CPU total, ms | Após fence, ms |
|---|---:|---:|---:|---:|---:|---:|
| Bytecode pronto | 8 | 247,0 → 284,4 | 0,082 → 2,599 | 3,5 → 17,0 | 2718,8 → 2531,2 | 0,033 → 1,741 |
| FXC e PSO | 8 | 236,1 → 245,8 | 0,080 → 2,333 | 3,0 → 17,5 | 3226,6 → 3203,1 | 0,032 → 1,605 |
| Com blobs | 8 | 312,8 → 521,3 | 0,101 → 2,447 | 4,0 → 18,5 | 367,2 → 351,6 | 0,035 → 1,653 |
| Só leitura, off → on | 8 | 237,1 → 246,4 | 2,345 → 2,486 | 17,5 → 17,0 | 335,9 → 343,8 | 1,480 → 1,736 |
| Todos previstos | 4 | 234,7 → 241,6 | 0,066 → 2,357 | 3,0 → 16,5 | 2015,6 → 1929,7 | 0,030 → 2,027 |
| Sem folga, inicial | 4 | 256,4 → 236,0 | 0,053 → 2,266 | 3,0 → 18,0 | 1390,6 → 1375,0 | 0,032 → 1,531 |
| Nenhum acerto, inicial | 4 | 285,8 → 296,1 | 0,073 → 2,534 | 3,0 → 14,0 | 1453,1 → 1367,2 | 0,030 → 1,486 |
| Sem folga, adicional | 12 | 242,2 → 245,2 | 0,063 → 2,280 | 3,0 → 17,5 | 1484,4 → 1390,6 | 0,034 → 1,486 |
| Nenhum acerto, adicional | 12 | 238,8 → 507,6 | 0,073 → 2,305 | 3,0 → 15,5 | 1375,0 → 1359,4 | 0,032 → 1,534 |

### Trabalho fora e dentro da demanda

| Carga | Pares | Prontos antes do pedido | Criações com sucesso | Soma no driver, ms | Soma FXC, ms | Processo, ms |
|---|---:|---:|---:|---:|---:|---:|
| Bytecode pronto | 8 | 0,0 → 8,0 | 64,0 → 66,0 | 1671,4 → 1560,9 | 0,0 → 0,0 | 2269,1 → 1497,3 |
| FXC e PSO | 8 | 0,0 → 30,0 | 48,0 → 50,0 | 949,4 → 1015,0 | 1464,4 → 1427,0 | 3529,7 → 1882,8 |
| Com blobs | 8 | 0,0 → 0,0 | 64,0 → 64,0 | 26,9 → 21,0 | 0,0 → 0,0 | 919,1 → 873,9 |
| Só leitura, off → on | 8 | 0,0 → 0,0 | 64,0 → 64,0 | 25,2 → 22,1 | 0,0 → 0,0 | 719,3 → 515,9 |
| Todos previstos | 4 | 0,0 → 32,0 | 32,0 → 32,0 | 605,8 → 609,3 | 778,3 → 746,2 | 2564,2 → 1155,5 |
| Sem folga, inicial | 4 | 0,0 → 0,0 | 24,0 → 24,0 | 410,9 → 404,1 | 500,6 → 516,6 | 1334,9 → 1266,0 |
| Nenhum acerto, inicial | 4 | 0,0 → 0,0 | 24,0 → 24,0 | 406,1 → 400,4 | 502,5 → 505,8 | 1292,0 → 1420,4 |
| Sem folga, adicional | 12 | 0,0 → 0,0 | 24,0 → 24,0 | 432,0 → 403,9 | 523,5 → 512,7 | 1360,4 → 1287,6 |
| Nenhum acerto, adicional | 12 | 0,0 → 0,0 | 24,0 → 24,0 | 413,5 → 389,4 | 511,4 → 504,3 | 1297,6 → 1531,1 |

### Memória, MiB

| Carga | Pares | Working set | Commit | DXGI local | DXGI não local | Arquivos de blob |
|---|---:|---:|---:|---:|---:|---:|
| Bytecode pronto | 8 | 138,10 → 134,51 | 194,48 → 206,61 | 13,59 → 13,53 | 26,11 → 26,11 | 0,827 → 0,853 |
| FXC e PSO | 8 | 129,16 → 127,33 | 185,43 → 200,05 | 13,34 → 13,28 | 25,86 → 25,73 | 0,559 → 0,582 |
| Com blobs | 8 | 91,34 → 92,02 | 172,63 → 170,80 | 13,59 → 13,59 | 26,11 → 26,11 | 0,827 → 0,827 |
| Só leitura, off → on | 8 | 91,55 → 92,77 | 169,99 → 171,68 | 13,59 → 13,59 | 26,11 → 26,11 | 0,827 → 0,827 |
| Todos previstos | 4 | 128,97 → 124,64 | 183,31 → 193,82 | 13,16 → 13,09 | 25,61 → 25,61 | 0,331 → 0,331 |
| Sem folga, inicial | 4 | 125,60 → 116,41 | 181,32 → 176,16 | 13,03 → 13,03 | 25,61 → 25,61 | 0,218 → 0,218 |
| Nenhum acerto, inicial | 4 | 125,77 → 115,82 | 180,47 → 175,16 | 13,03 → 13,03 | 25,61 → 25,61 | 0,218 → 0,218 |
| Sem folga, adicional | 12 | 128,15 → 118,52 | 181,54 → 176,10 | 13,03 → 13,03 | 25,61 → 25,61 | 0,218 → 0,218 |
| Nenhum acerto, adicional | 12 | 128,53 → 118,80 | 180,77 → 175,88 | 13,03 → 13,03 | 25,61 → 25,61 | 0,218 → 0,218 |


## Validação, rastreabilidade e reversão

A árvore está em [src](S:/Sant-VI-dev/pso-20261211/src) e o controle em [control-src](S:/Sant-VI-dev/pso-20261211/control-src). Os commits de ensaio `1fe9d79` e `16dd0bd` são separados das alterações funcionais `078c3ce`, `b05b8b2`, `4540f91` e `654bc4e`. A proteção de testes `383f3ec` no controle corresponde a `cf2f4e5` na candidata. A instrumentação opcional de intervalos veio da cópia local por cherry-pick isolado. O commit final `8edf6cd` altera apenas o módulo de testes de blobs. A comparação em release foi feita em `654bc4e` com os mesmos fontes de produção da entrega. O arquivo [verify.py](S:/Sant-VI-dev/pso-20261211/verify.py) exige essa igualdade, a presença dos módulos novos na lista de dependências do executável e dos identificadores no PE, e a ausência do teste no binário distribuído. Isso verifica o vínculo estático. Na sessão autorizada, ainda será necessário observar `pipeline ahead: live lazy creations only`, o número de votos, tentativas, reaproveitamentos e expirações nos logs.

**Controle de ambiente.** Num ensaio inicial, o decodificador de estados gráficos da base consultou o dispositivo ao resolver três formatos e chamou a rotina automática de perfil da NVIDIA. A associação de `base-ab.exe` ao perfil existente `larp` foi uma alteração indevida. Interrompi a série afetada. Confirmei a ausência desse nome no banco anterior e a presença no ativo. A associação anterior do teste `larp_gpu-88b6559415f011d8.exe` já constava no banco antigo. Reverti exclusivamente o registro de `base-ab.exe` pela [função oficial da NVIDIA](https://raw.githubusercontent.com/NVIDIA/nvapi/main/nvapi.h), sem remover perfis ou alterar o valor de heap do jogo. [Consulta inicial](S:/Sant-VI-dev/pso-20261211/evidence/nvapi-check.txt) · [Comparação disponível](S:/Sant-VI-dev/pso-20261211/evidence/drs-difference.txt) · [Reversão e consulta](S:/Sant-VI-dev/pso-20261211/evidence/restore-registration.txt).

A releitura mostrou `base-ab.exe` sem associação e `vodka.exe` com `0x40000000`. O banco regravado voltou ao tamanho anterior, com hash diferente. Não afirmo restauração byte a byte. Nos testes finais `nvprofile::apply` retorna sem gravar, e o catálogo e o benchmark falham se entrarem no inicializador gráfico do runtime. O catálogo com as substituições de formato 86→28, 115→28 e 67→10 preservou o SHA-256 `F3F0D6E09DCAF9EB89B740B86DCA684F54CD0D4E2B33F5B43703F380B7AE7070`. Os executáveis de medição finais `sant-a.exe` e `sant-f.exe` estavam sem vínculo DRS. A release mantém o comportamento de inicialização original da Vodka. Antes de qualquer abertura futura, conferir o caminho privado por consulta somente leitura. Não atribuir automaticamente o perfil de uma instalação a outro caminho.

**Testes e outliers.** Build MSVC x64 com Rust 1.98.1, release com ThinLTO, `--offline --locked`, seis jobs via fila pesada. O linker informou a criação da import library e do arquivo de exportação. O controle intacto passou nos 272 testes ativos. Os ensaios adicionais de estresse ficaram fora da contagem dos testes unitários. A candidata passou em 279 testes da GPU e 141 do tradutor. Ficaram marcados como ignorados 14 e 7 nos respectivos comandos gerais, incluindo ensaios opcionais usados separadamente. Os testes D3D12 aqui citados são independentes. Não houve uso do carregador do jogo.

A rotina de teste `flush_waits_for_writes_on_every_shard` encontrou erro 145 ao remover o diretório temporário após validar os 32 blobs, a substituição e a fila zerada. Houve ocorrência em S: e em C:. Restaram diretórios vazios. O motivo preciso de o Windows ter informado que estavam ocupados é desconhecido. A alteração em `#[cfg(test)]` só repete `remove_dir` nesse código de erro, em passos de 5 ms por até 500 ms. Não remove novos arquivos e não mascara falha persistente. O [ensaio final](S:/Sant-VI-dev/pso-20261211/logs/validation-qa-20261211-181416.log) passou nas 24 repetições isoladas desse teste, 12 no SSD e 12 no HDD.

[Estresse](S:/Sant-VI-dev/pso-20261211/evidence/final-stress/stress.json) inclui cinco colisões com oito solicitantes e uma falha proposital na primeira tentativa, criações duplicadas, expiração, ausência de orçamento consultável, desativação, blob danificado, seed ausente, reaprendizado, extrapolação da retenção e encerramento em voo. Danifiquei um único blob entre 12 e apenas ele foi refeito e os demais 11 foram carregados. Ao exceder a retenção, 80 compilações originaram 16 cargas adicionais. O teste com a lista final leu 3.117 votos, não iniciou trabalhos para chaves sem correspondência e antepôs os 12 primeiros usos realmente pedidos. O teste não reproduz remoção física de dispositivo, bloqueio indefinido em driver ou mudança de driver no meio da sessão.

[Diff integral](S:/Sant-VI-dev/pso-20261211/sant-vi.patch) · [Diferenças para o controle com ensaio](S:/Sant-VI-dev/pso-20261211/production-vs-control.patch) · [Build privada](C:/Sant-VI-dev/pso-20261211/candidata/bin/vodka.exe) · [Manifesto e opções](C:/Sant-VI-dev/pso-20261211/candidata/manifest.json) · [Verificação](S:/Sant-VI-dev/pso-20261211/evidence/verified.json).

Os arquivos auxiliares da release foram copiados fisicamente do binário privado compatível e verificados por SHA-256. As três DLLs de XeSS 3.0.2 foram conferidas contra os hashes configurados pelo Vereda. Não há cópia dos saves, jogo ou cache ativo nesse pacote. O manifesto é um registro de laboratório, sem instalador ou atalho. As pastas de trabalho e a fila permanecem separadas das instalações. Não publiquei a branch.

### Reprodução local sem abertura

No PowerShell, executar a partir deste laboratório. Os comandos usam as ferramentas e a fila já instaladas neste Windows. Cada repetição cria outra pasta. Uma segunda execução com as mesmas constantes pode encontrar o cache interno do driver já preenchido. Para medir outro conjunto de entradas emparelhadas, usar um novo valor de `-SeedOffset` no modo AB.

```powershell
Set-Location -LiteralPath 'S:\Sant-VI-dev\pso-20261211'
pwsh -NoProfile -File .\reproduce.ps1 -Mode Audit
pwsh -NoProfile -File .\reproduce.ps1 -Mode Checks
pwsh -NoProfile -File .\reproduce.ps1 -Mode AB -SeedOffset 16000000
pwsh -NoProfile -File .\reproduce.ps1 -Mode Tails
pwsh -NoProfile -File .\reproduce.ps1 -Mode Catalog
pwsh -NoProfile -File .\reproduce.ps1 -Mode Build
```

O modo Audit verifica os dados já gravados. Checks repete testes e estresse. AB inclui o caso de leitura isolado e usa os binários de teste cujos hashes estão fixados. Tails repete 12 pares adicionais em cada cenário sem folga. Catalog reproduz a interseção genérica do catálogo. Build recompila a release em S: sem executá-la. Os logs completos estão em [logs](S:/Sant-VI-dev/pso-20261211/logs). O cálculo completo das tabelas está em [tabulate.py](S:/Sant-VI-dev/pso-20261211/tabulate.py).

**Reversão.** Não houve promoção. Basta continuar usando a instalação anterior. Para desativar o algoritmo dentro da candidata, definir `LARP_PSO_AHEAD=0` antes de uma futura execução. Para desligar só a leitura antecipada, usar `LARP_PSO_READ_AHEAD=0`. Para voltar exatamente à tag, usar a base `9ce1d887` em uma árvore separada. O laboratório inclui o [binário intacto](S:/Sant-VI-dev/pso-20261211/bin/upstream/vodka.exe) como referência de build. Não executar o jogo pelo HDD. Os blobs conservam sua identidade de descrição e não há migração obrigatória. O histórico de primeiro uso é um arquivo independente que o controle ignora.

## Primeiro teste útil, somente após autorização explícita

Fazer um par curto de 60 s em movimento no save de 70%, mesma câmera, direção, trânsito comparável, Series X, 1080p, Full, RT, DLSS Qualidade K, Reflex Boost e FG desligado. Controle com o exportador `f4c40ca5` e candidata com a mesma instrumentação. Clonar fisicamente a mesma semente de cache e o mesmo save para cada braço em C: após verificar espaço, destinos reais e ausência de escritores. Se o resultado for promissor, repetir na ordem inversa. Não misturar menu, carregamento, ociosidade ou divergência de rota. Medir intervalos do título, 1% low, p50/p95/p99, piores engasgos, preparo, GPU, esperas, descartes e recusas, orçamentos DXGI, memória compartilhada, streaming, ponto de entrada e qualidade visual.

Validar depois XeSS-SR com FG desligado e só então XeSS-FG 2× no mesmo perfil. Confirmar multiplicador durante o movimento e separar FPS reais dos exibidos. Usar 6.400 MiB locais sem FG como referência histórica. Não propor substituição sem uma missão longa, imagem pareada e resultado contra a versão de uso. Abertura permanece condicionada ao “pode abrir” do João.
