# Sant-VI · Fechamento técnico da Fase 2

**Ajuste de 12/12/2026.** A base de otimização é DLSS Quality, preset K, sem FrameGen. Os atalhos 01, 02 e 03 pedem 30, 30 e 40 FPS respectivamente. XeFG fica para depois da otimização. A configuração anterior foi preservada em [histórico](evidence/historico-base-xess). A revisão e os executáveis continuam iguais. Para esta mudança foram verificados os perfis, o manifesto, o PE e os hashes dos 415 arquivos. Os dados de hardware e testes da entrega original continuam identificados abaixo.

**Candidata privada para A/B, revisão 9d90fec.** A entrega reúne 22 commits sobre 3ebf188 na branch local `sant/fase2`. A base upstream continua sendo Vodka 0.5.2, `9ce1d887`. Não houve rebase. A montagem, os testes e a auditoria foram feitos offline em 11/12/2026 à noite, horário de São Paulo. A identificação da pasta segue a data UTC. Hardware verificado no fechamento, Ryzen 5 8400F, RTX 5060 Ti de 8 GB e driver 621.40.

**Decisão.** Levar ao A/B a seleção de PSOs pelo catálogo, o recorte seguro das janelas e as proteções de RT. Manter a alocação do controle e as três mudanças novas de CPU desligadas. O catálogo reduziu o tempo até o envio nos 12 pares com retenção. Os outros mecanismos têm custos dependentes da carga ou ainda carecem de prova. Não existe resultado de FPS, ganho líquido de VRAM em cidade ou aprovação visual da Fase 2. A meta de 1,0–1,5 GiB segue em aberto.

## Arquivos entregues

| Item | Caminho absoluto |
|---|---|
| Cópia Git | [S:/Sant-VI-dev/fase2-20261212/src](S:/Sant-VI-dev/fase2-20261212/src) |
| Candidata | [C:/Sant-VI-dev/fase2-20261212/AB/candidata/bin/vodka.exe](C:/Sant-VI-dev/fase2-20261212/AB/candidata/bin/vodka.exe) |
| Controle privado | [C:/Sant-VI-dev/fase2-20261212/AB/controle/bin/vodka.exe](C:/Sant-VI-dev/fase2-20261212/AB/controle/bin/vodka.exe) |
| Manifesto e perfis | [C:/Sant-VI-dev/fase2-20261212/AB/candidata/manifest.json](C:/Sant-VI-dev/fase2-20261212/AB/candidata/manifest.json) |
| Receitas | [C:/Sant-VI-dev/fase2-20261212/AB/candidata/priority.f2](C:/Sant-VI-dev/fase2-20261212/AB/candidata/priority.f2) |
| Atalhos | [C:/Sant-VI-dev/fase2-20261212/AB](C:/Sant-VI-dev/fase2-20261212/AB) e [opções](C:/Sant-VI-dev/fase2-20261212/AB/opcoes) |
| Patch desde o controle | [S:/Sant-VI-dev/fase2-20261212/patches/fase2.patch](S:/Sant-VI-dev/fase2-20261212/patches/fase2.patch) |
| Patch desde 0.5.2 | [S:/Sant-VI-dev/fase2-20261212/patches/sant-vi-integral.patch](S:/Sant-VI-dev/fase2-20261212/patches/sant-vi-integral.patch) |
| Série dos commits | [S:/Sant-VI-dev/fase2-20261212/patches/serie.mbox](S:/Sant-VI-dev/fase2-20261212/patches/serie.mbox) e [índice](patches/commits.txt) |
| Relatório | [S:/Sant-VI-dev/fase2-20261212/RELATORIO.md](S:/Sant-VI-dev/fase2-20261212/RELATORIO.md) |
| Protocolo | [S:/Sant-VI-dev/fase2-20261212/PROTOCOLO-AB.md](S:/Sant-VI-dev/fase2-20261212/PROTOCOLO-AB.md) |
| Reprodução | [S:/Sant-VI-dev/fase2-20261212/reproduzir.ps1](S:/Sant-VI-dev/fase2-20261212/reproduzir.ps1) |
| Auditoria | [S:/Sant-VI-dev/fase2-20261212/evidence/auditoria.json](S:/Sant-VI-dev/fase2-20261212/evidence/auditoria.json) e [415 SHA-256](evidence/AB.sha256) |

Usar [01 A · controle 30](C:/Sant-VI-dev/fase2-20261212/AB/01%20A%20-%20Controle%2030.cmd), [02 B · candidata 30](C:/Sant-VI-dev/fase2-20261212/AB/02%20B%20-%20Fase%202%2030.cmd) e, em contraste separado, [03 B · candidata 40](C:/Sant-VI-dev/fase2-20261212/AB/03%20B%20-%20Fase%202%2040.cmd). O executável avulso exige argumentos e não aplica o manifesto. Para voltar ao comportamento original, 01 executa uma cópia byte a byte do controle. Uma combinação de flags no binário novo não substitui o controle binário.

## Perfil e decisões

| Recurso | B30 e decisão |
|---|---|
| Apresentação | Series X, Full, orçamento 2800, 1920 × 1080, DLSS Quality (K) a 2/3, pedido de 30 FPS. FG e RR desligados. Limites de 40/60 em passagens próprias |
| Integridade | `LARP_WINDOW_GAP=1`, `LARP_RT_GUARDS=1`, `LARP_NVPROFILE_READONLY=1`. Inicialização de alias `LARP_ALIAS_INIT=0` |
| PSOs | `LARP_LAZY_PIPELINES=1`, `LARP_PSO_AHEAD=1`, semente do controle, `LARP_PSO_CATALOG={base}/priority.f2`, `LARP_PSO_DISK_CREATE=1`, `LARP_PSO_HOLD_MIB=48`, `LARP_PSO_READ_AHEAD=1`. Esperas `LARP_WAIT_PIPELINES=1` e `LARP_QUAD_VARIANT_WAIT=1` mantidas |
| Caminhos herdados | `LARP_RT_INDEXED=1` com fallback, `LARP_TABLE_PAGES=staged`, `LARP_CARD_HEAPS=ends128`. O custo de leitura intensiva de RT já observado na Fase 1 continua sendo risco comum a A e B |
| Memória | `LARP_TEX_BLOCK_MB=32` em ambos, `LARP_TILE_HEAPS=off`, `LARP_GEOMETRY_MIB=4`. Desligados `LARP_HELD_FIT`, `LARP_GEOMETRY_MOVE`, `LARP_TEX_COMPACT`, `LARP_COPY_POOL` e `LARP_TWIN_SCRATCH` |
| CPU e envio | Desligados `LARP_RETIRE_OUTSIDE`, `LARP_THIN_BATCH`, `LARP_FEED_SWEEP` e `LARP_SUBMIT_AHEAD` |
| Observação | Em A e B, tempos da placa, intervalos crus e log de memória. `LARP_F2_TRACE=0` e sem `LARP_TIMELINE_PATH` no padrão. Atalhos 08 e 09 para diagnosticar sem misturar a sobrecarga com o contraste principal |

Não entraram `pressure_tick`, pager elástico, redução de margem, encolhimento de alvos, alterações de mips, LOD, distância, iluminação, reflexos ou qualidade de RT. `cardmem.rs` mantém a margem de 1/16 com piso. A chave do tradutor, o arquivo de cache de shaders e os shaders substitutos foram preservados. Não entrou `shed_slot`. Preservar o código e verificar bytes protege a referência técnica. A paridade em movimento ainda precisa de inspeção em jogo.

## P0-A · Integridade e observação

- `414ff8e` associa a chave do título, base ou quad, estágios, frame, hash do host, fila, tradução, root signature, I/O, validação, criação com e sem blob, HRESULT, gravação e destino do objeto. A memória reporta capacidade, ocupação, maior intervalo contíguo e blocos livres. Os eventos de devolução e as fences ajudam a separar folga de saída física. Os tempos de threads concorrentes não devem ser somados para inferir espera do usuário.
- `cb19e54` e `951e3ad` tratam as janelas especulativas de 4 MiB. Nas ocorrências de R3, frames 4420 e 8934, os pedidos de 92 bytes em `0x15cf874a0` e de 1412 em `0x15d9b45e0` cabiam antes do vizinho. A janela pode encolher se o pedido inteiro continuar válido. Pedidos sem extensão preservam o alcance conservador. Uma interseção real sem dono único continua sinalizada no caminho visível, sem devolver uma view nula silenciosa. A leitura na placa coincidiu nas três gerações de propriedade. Confirmar a ausência das mensagens nesses pontos durante a rota ainda é necessário.
- `0fab0c1` protege índices e limites de despacho da decodificação de RT e ordena acessos entre filas. A base já continha barreiras de cópia do #5484. Os seis leitores exigem a identificação correta e posições FP32. Um leitor ausente ou alterado desativa o formato indexado. `71e6dc0` só admite descarte inicial de alvos placed novos e fisicamente disjuntos. Fica opcional até haver evidência de benefício e paridade.
- `f3e9bf0` bloqueia a tentativa de atualização DRS na inicialização da candidata. A consulta dos dois executáveis confirmou o mesmo perfil preexistente. O controle não foi recompilado.

## P0-B · Catálogo de PSOs

`2a4d102` usa um índice esparso sobre os arquivos privados de criação. O leitor espera o dispositivo existente e a primeira atividade. Busca só os registros indicados, valida chave, hash do registro e identificadores de cada contêiner. O índice tem checksum BLAKE3. As 63 receitas consumiram 2.848.611 bytes de registros na validação, em um universo de 83.510 descrições. São 25 compute, 33 gráficas base e 5 quad. Incluem os 11 compute de R3 com pelo menos 1 s. A fase e o custo definem a ordem de prioridade, sem relógio preditivo de entrada na cidade. [Seleção por chave](evidence/selection.json).

O objeto pendente é compartilhado por identidade, incluindo a variante quad. A demanda tem precedência na retirada de trabalhos. Uma chamada ao driver já em curso não pode ser interrompida. O catálogo deixa de depender de criações ao vivo dentro da janela de 90 s, 64 retidos e entrada no mundo do modo antigo. Sem catálogo utilizável, a política ao vivo permanece disponível. Uma receita inválida é descartada e a demanda pode criar o objeto normalmente.

A especulação usa no máximo duas vagas, exige pelo menos 4 GiB de folga de commit e uso DXGI abaixo do alvo. A retenção admite até 128 objetos e 48 MiB estimados no perfil. O custo usa payload, contêineres e piso por objeto. Não é uma medição de RAM interna do driver. A pré-leitura tem limite próprio de 16 MiB e 128 arquivos. A gravação não obriga a reter o objeto. Os ensaios já realizados cobriram recusa de blob, falha especulativa concorrente e falta de margem.

**Resultados sintéticos em D3D12.** Seis pares alternados por cenário, 24 objetos de demanda por processo, shaders gerados e hashes de saída iguais. A e B aqui designam políticas no ensaio isolado. Não são sessões de jogo nem uma execução dos 63 PSOs do título. O intervalo vai do início do ensaio ao instante anterior ao envio da lista. Inclui a espera programada de 500 ms ou de 850 ms na série com blobs. A mediana das diferenças por par pode divergir da diferença entre as medianas.

| Cenário | A mediano | B mediano | Mediana B−A por par | B menor |
|---|---:|---:|---:|---:|
| Entrada tardia no 3D | 1694,22 ms | 809,20 ms | −858,05 ms | 6/6 |
| Blobs disponíveis | 1547,72 ms | 1036,09 ms | −456,28 ms | 6/6 |
| Gravar sem reter | 1141,59 ms | 1140,94 ms | +27,79 ms | 1/6 |

Na primeira série o tempo acumulado de espera de demanda foi de 1192,32 para 307,37 ms. Sem retenção, as chamadas medianas subiram de 24 para 44 e a duração total do processo foi de 1664 para 2109 ms. O padrão mantém a retenção limitada. Ver [dados pareados](evidence/p0b-matrix1/pairs.jsonl), [resumo das 43 séries](evidence/pares.csv) e [gráfico](psos.html).

## P0-C · VRAM e custos de redistribuição

As medições abaixo representam cargas distintas. Não somar economias nem converter diferenças em FPS. O guia aponta 864 MiB livres dentro dos heaps de R3, maior buraco de 100 MiB e déficit vivo no pico de 595 MiB. A soma dos espaços livres não determina quantos heaps podem sair. O conjunto de dados offline não estabelece um teto físico de economia para a cidade.

- **Heaps.** `20bed8c` separa tiles fixos de RT de até 4 MiB e, em split, geometria de até 16 MiB em blocos dedicados de 16 MiB. Um spare DEFAULT é compartilhado. No caso sintético pins, o DXGI ocioso foi de 524,91 para 156,91 MiB com RT separado, mas a reutilização passou de 29,2 para 3200,5 µs. Em small, o DXGI ocioso subiu 16 MiB. Manter ends128.
- **Geometria.** `5b9a33d`, `a3d996d` e `0b54ab8` separam encaixe, granularidade e realocação. A reserva é transacional, com cópia ordenada, limite de 16 MiB por plano e manutenção da VA. Não mover AS vivas. A correção liberou referências temporárias do teste antes do DXGI. Em cada granularidade, seis execuções do braço ativo preservaram 80 MiB palavra a palavra e a VA. Queda mediana local de 47,9375 MiB para 48 MiB devolvidos pelo alocador. Com espera explícita de fence, 4,1425 ms em 1 MiB e 4,4745 ms em 4 MiB.
- **Recriação e cópia com geometria mapeada.** `9ec7114` comparou seis configurações em 36 processos. A tabela considera quatro ciclos após o inicial por processo. O ciclo de movimento é medido à parte. Os primeiros ciclos estão em [memory.json](evidence/memory.json). A queda de 96 MiB na série split com movimento veio com aumento de 116% no tempo mediano de recriação e cópia.
- **Texturas.** `096a2b5` mantém o bloco superior de 32 MiB e compacta somente recursos completos, em pools já existentes, quando há pressão e espaço fragmentado. O caminho cede se outra submissão puder usar o descritor, se a trava estiver ocupada ou se a cópia não for segura. Até 32 MiB, 48 texturas ou quatro recusas por rodada. O teste de alocações reais liberou um bloco físico de 16 MiB em cada cenário. Em seis passagens por formato, BC7 com duas camadas e cinco níveis conferiu 5.586.944 bytes por passagem, RGBA8 3D com cinco níveis conferiu 4.793.344. Cópia mais leitura de volta levou 0,954 e 1,173 ms, respectivamente. O teste não determina a frequência de ativação nem o custo de republicar descritores em gameplay.
- **Cópias e twins.** `03d55d8`, `d5b2a6e` e `9ec7114` medem janelas e donos, permitem alocar intermediários integralmente sobrescritos no pool e compartilhar apenas o temporário de transferência de stencil, com referência fraca e ordenação entre filas. O ensaio de 16 transferências verificou todas e reduziu o delta local de 128,06 para 8,06 MiB. Não demonstra duplicação eliminável dos cerca de 764–822 MiB de cópias do título ou 1,12 GiB de objetos e twins. Não houve redesenho desses conjuntos.

| DEFAULT / tiles / chunk / movimento | DXGI local mediano | Ciclo mediano |
|---|---:|---:|
| ends128 / off / 4 / não | 605,91 MiB | 3,498 ms |
| ends128 / RT / 4 / não | 621,91 MiB | 3,404 ms |
| ends64 / off / 4 / não | 541,91 MiB | 5,697 ms |
| ends64 / split / 4 / não | 557,91 MiB | 5,821 ms |
| ends64 / split / 4 / sim | 509,91 MiB | 7,564 ms |
| ends64 / split / 1 / sim | 509,91 MiB | 7,574 ms |

Ver [distribuições de heaps, geometria e stencil](evidence/baseline-results.json), [matriz de heaps](evidence/heap1/rows.json), [log do teste de geometria](logs/move2-20261211-224921.log) e [ensaio combinado](logs/memmix1-20261211-225903.log).

## P1 · Limite, caminho crítico e benchmarks finais de CPU

`d8d3a10` testou o campo oficial em 0x660. O teste do bloco de configuração escreveu 30, 40 e 60 sem alterar `desired_fps`. A configuração é por processo. Não foi portado `apply_live_fps`. Falta provar que o título pede e mantém o intervalo correspondente. `7ca0e0d` correlaciona execute, gravação diferida, sendprep, grupos, heapfeed, aquisição da trava de envio, COPY, fences e RT. A [linha do tempo sintética](evidence/timeline-c2f4deed660f44cfb489b7d468425cbc.tsv) tem 1.280 eventos e nenhum descarte. A fila de 8192 mensagens é limitada. Verificar perdas e eventual truncamento em partidas longas. Os eventos de GPU usam ticks próprios e os de CPU usam relógio monotônico.

**Três mudanças, todas opcionais.** Reaproveitei os pares válidos de `cpu1` e concluí a medição que faltava de retirada de buffers e os casos adversos de upload em `9d90fec`. Doze pares alternados por linha. Os tempos são medianas do trecho sintético. O número de pares mais rápidos está no [CSV](evidence/pares.csv). Os vetores do [resumo de CPU](evidence/cpu-F2-CPU-20261211-232246-914.json) contêm mediana, desvio absoluto mediano, mínimo, máximo e p95 da série.

| Trecho | Controle | Opção | Interpretação |
|---|---:|---:|---|
| Retirar 32 buffers, sem leitor | 2,40 µs | 2,60 µs | Custo em lote curto |
| Retirar 8192, sem leitor | 639,25 µs | 659,40 µs | O caminho de retirada tem custo próprio |
| Retirar 8192 com leitor | 1108,10 µs | 1643,00 µs | +48,3% no escritor |
| p95 de espera do leitor, mesmo caso | 24,25 µs | 0,30 µs | Menor nos 12 pares |
| Retirar 4096 com destrutor mais caro e leitor | 6299,10 µs | 6394,35 µs | Espera p95 do leitor de 502,75 para 0,10 µs |
| Descritores em séries de 1 | 475,5 µs | 495,0 µs | +4,1% |
| Séries de 2 / 4 / 8 | 474,5 / 460,5 / 456,5 µs | 379,5 / 326,0 / 318,5 µs | Melhora nos 12 pares de cada série |
| Séries de 64 | 459,5 µs | 293,0 µs | 49.152 para 1.536 aquisições |
| Uploads 8 × 4, abaixo do limiar | 66,5 ns | 69,0 ns | A seleção cai no algoritmo anterior |
| Uploads 32 × 32, no limiar | 916 ns | 639 ns | Melhora em 12/12 |
| Uploads 512 × 128, sem interseção | 6319 ns | 6279 ns | Só 7/12 melhores |
| Uploads 512 × 128, cobertura total | 3229,5 ns | 13.172 ns | Piora em 12/12 |
| Uploads 4096 × 512, intervalo de 4 milhões de bytes | 7840,24 µs | 141,48 µs | −98,2% no trecho |

- `4a1c319` mantém a invalidação sob trava e chama a retirada depois de destravar. O teste usa a função real de retirada sem voo GPU, um objeto sintético e custo de destrutor controlado. O leitor pôde adquirir a trava muito mais vezes. O p95 é calculado sobre populações diferentes, com resolução limitada do relógio. Não inferir ganho de frame. Confirmados contagem de destruições, esvaziamento da tabela e ordem da invalidação.
- `2602a1b` agrupa somente TABLE e ROOT_VIEW consecutivos, respeita consultas de abandono e usa armazenamento local para grupos pequenos de barreiras. O ensaio verifica estados equivalentes em 49.152 operações por passagem. Ele mede a lógica isolada de prefixo, atualização e trava. Não mede separadamente a economia das barreiras pequenas nem reproduz todo o despacho real de comandos unitários.
- `287eee6` separa componentes de escritas sobrepostas por varredura. Exige pelo menos 32 escritas pequenas, 8 grandes e produto de pelo menos 1024. As sequências são ordenadas para o consumidor. A suíte verifica 3000 casos gerados e encadeamento transitivo. Os casos adicionais usam o filtro real de admissão e conferem saídas iguais. A cobertura total favorece a saída rápida do algoritmo antigo.
- O FIFO `72f9fef` já estava integrado quando a terceira conta assumiu. O [log anterior](logs/fifo1-20261211-231211.log) registra seis pares de fila isolada. O retorno mediano caiu de 7,136 para 4,549 ms, mas a conclusão foi de 7,163 para 7,608 ms. Ficou desligado, sem novo ensaio e sem atalho. O patch parcial de GPU_UPLOAD não foi aplicado. Não houve port de detiling BC na GPU.

Evidências de CPU em [cpu1](logs/cpu1-20261211-230853.log) e [F2-CPU](logs/F2-CPU-20261211-232246-914-20261211-232247.log). A mudança de custo no leitor ou no escritor não explica por si só os 7,09 ms do trecho denso medido na Fase 1.

## Auditoria de fechamento

- **448 testes ativos passaram.** GPU 299, tradutor 141 unitários mais 8 de integração. Zero falhas. Os conjuntos de documentação não tinham testes. O executor marcou 30 ensaios de GPU e 7 do tradutor como manuais. Eles incluem benchmarks, dispositivos e fixtures especiais. Os resultados manuais já existentes foram reaproveitados. Não se reivindica execução dos 37 no fechamento. Houve ainda o teste separado da compatibilidade dos leitores no pacote final e os dois benchmarks complementares. [Log da suíte e do build](logs/F2-Final-20261211-232409-222-20261211-232409.log).
- **Release.** Rust 1.98.1, MSVC x64, Cargo release com lockfile e offline. A única advertência final foi a saída informativa do linker ao gerar vodka.lib e vodka.exp. O PE tem 27.863.552 bytes e o identificador do commit. A auditoria comparou o arquivo de dependências, 17 módulos esperados, 8 entradas exclusivas de teste ausentes, 20 marcadores presentes no binário de testes e ausentes da release e marcadores do executor Rust. Nenhum teste, PDB ou ferramenta de compilação integra os diretórios de execução. Isso é verificação de dependências e marcadores, sem alegar uma prova formal de cada instrução de máquina.
- **Conteúdo.** 190 arquivos do controle copiados e conferidos. No braço B há 191 arquivos de execução mais o manifesto. Em relação a A, apenas o executável mudou e o catálogo foi acrescentado. O inventário completo de 415 arquivos inclui os dois braços, o manifesto, 29 atalhos e quatro arquivos auxiliares. [SHA-256 de cada arquivo](evidence/AB.sha256). Os scripts verificam nomes e conjunto exato, além do hash de cada arquivo.
- **RT e cache.** Nos 176 arquivos de substituição, a recompilação divergiu só por fim de linha em 64 arquivos .views e 5 .interface. O pacote conserva todos os metadados do controle byte a byte. Os seis DXIL FP32 são idênticos aos anteriores e aos recompilados. O dump DXC confirmou bindings e grupos de execução. O teste rejeitou leitor ausente, alterado e o conjunto sem suporte. Os 62 arquivos de larp-shader são idênticos e CRLF. O inventário de 29.693 arquivos do cache privado bateu integralmente, com 25.946 VSH1 e 3.736 blobs VICBLOB1 validados por cabeçalho, tamanho e BLAKE3. A impressão original de 3.529 confere, mais 207 posteriores. Os outros 19 arquivos de dados e saves conferem com o inventário de montagem.
- **Isolamento.** Consultas somente leitura para os dois caminhos confirmaram o ajuste 0x40000000. SHA-256 dos bancos nvdrsdb0.bin e nvdrsdb1.bin iguais antes e depois desta retomada. O primeiro também confere com o registro inicial da Fase 2. Nenhum perfil ou junção foi alterado. A montagem e a correção de perfil não iniciaram o jogo, o Vereda ou operações de preload e aquecimento. A preparação da cópia real por sessão só acontece após o usuário iniciar um atalho de jogo.
- **Reversibilidade.** Árvore limpa, ancestralidade verificada e patches testados para aplicação sobre cada base em índice temporário e reversão sobre o HEAD. O nome da série Git e a ordem dos 22 commits constam no índice. Os registros históricos de tentativas com falha foram preservados. A dependência do shim C++ foi corrigida no trabalho de texturas. A falha de codificação de uma mensagem no script de reprodução foi corrigida e a nova comparação do pacote passou.

| Identidade | Valor |
|---|---|
| Commit | `9d90fec28b803b53b115f2bcd6a392302dd454e8` |
| Executável | `fe5f93380032a9294e29b722a322386dfbc1aa30403638e357f5fbe50aa58f7a` |
| Manifesto | `1a53fb095d803b9eba850e5ce23fba67e67a8702e892b925bf1c362d153c4b89` |
| Índice AB.sha256 | `ba4200a3962d0e891c0f5c46435f45c9551897914dafa06b5cc9b1e835057b00` |

[Perfis DLSS sem FG](logs/DLSS-Quality-sem-FG.log) · [Auditoria inicial](logs/F2-Auditar-20261211-233231-902-20261211-233232.log) · [Atalhos antes da correção](logs/F2-Seco-20261211-232959-148-20261211-232959.log) · [Conferência posterior do pacote](logs/F2-Pacote-20261211-233605-050-20261211-233605.log)

## Reproduzir sem iniciar o título

Os comandos abaixo usam PowerShell 7.5 na máquina local, a fila já instalada, toolchain e dependências existentes em S:. Cada linha é independente. A entrada padrão é Auditar. O script rejeita árvore alterada, passa pela fila pesada e não executa vodka.exe. Os caminhos de compilação e dados são locais e privados.

```powershell
Set-Location -LiteralPath 'S:\Sant-VI-dev\fase2-20261212'
pwsh -NoProfile -File ./reproduzir.ps1 Dados
pwsh -NoProfile -File ./reproduzir.ps1 Auditar
pwsh -NoProfile -File ./reproduzir.ps1 Seco
pwsh -NoProfile -File ./reproduzir.ps1 CPUBase
pwsh -NoProfile -File ./reproduzir.ps1 CPU
pwsh -NoProfile -File ./reproduzir.ps1 Final
pwsh -NoProfile -File ./reproduzir.ps1 Pacote
```

- Dados reprocessa e confere PSOs, heaps, geometria, texturas, CPU e os registros de FPS e timeline sem repetir medições. O CSV usa ponto decimal e ponto e vírgula como delimitador. CPUBase contém as séries longas e de descritores. CPU executa os casos adversos e de retirada. Os logs identificam data e revisão.
- Final recompila os testes, roda as suítes e produz outra saída datada em bin. Não substitui a candidata. Pacote confere o pacote fechado se ele já existe. Para a montagem inicial, usa a saída fixada em `bin/F2-Final-20261211-232409-222` e recusa sobrepor uma árvore divergente. A referência e os dois bancos são parte das verificações de identidade. Uma alteração posterior legítima deve ser investigada, sem editar hashes para contornar a verificação.
- Seco chama cada CMD com `verificar` e proteção adicional de ambiente. Auditar verifica o pacote, compara a série Git, o PE e os hashes, executa só o teste do leitor sobre os arquivos e confere a imagem original. Não há dependência de uma rodada de jogo. [Scripts e relatório selados](ENTREGA.sha256).

## Pendências para Fase 2.5 / 3

**Código e investigação**

1. Quantificar a cobertura útil e a evolução da seleção, custo de objetos retidos, comportamento de pressão, descarte e concorrência na carga real. Separar a criação de objetos já presentes em disco da retenção zero com maior precisão experimental. Validar fila de escrita saturada, cancelamentos e encerramentos sob carga. Um objeto compartilhado por chave não garante uma única chamada ao driver se houver falha, descarte ou reconstrução.
2. Verificar janelas sem extensão e interseções verdadeiras que nenhum proprietário cobre. Avaliar as proteções de fila RT e o descarte inicial em transições e cenas com alias. Concluir a análise de duplicação por faixa, proprietário e tempo de vida antes de redesenhar cópias ou twins.
3. Medir por classe quanto sai fisicamente após o pico. Determinar o piso de volume vivo sob paridade visual. Rever custo de recriação e spares, taxa de elegibilidade de compactação, remapeamentos e garantias em falhas de submissão. Não ativar os modos de realocação com base apenas em espaço devolvido pelo alocador.
4. Medir em tráfego real a distribuição de sequências unitárias, alcance dos uploads, concorrência nas travas e barreiras curtas. Evitar os casos de cobertura total antes de promover a varredura. Correlacionar os picos de 208–324 ms de RT, COPY, notSent e as 28 travadas sem PSO da Fase 1. O gargalo de 7,09 ms continua sem atribuição causal.
5. Só reavaliar FIFO com conclusão, latência, fences, fechamento e cancelamento. GPU_UPLOAD segue sem integração e exigiria o par 505b2e6 com ddc2baa. Detiling BC na GPU depende de demonstrar ausência de piora em blocos já limitados pela GPU. Não houve troca ao vivo de FPS nem trabalho novo de FG.

**Validação real**

1. A/A, custo dos medidores, ordem AB/BA e comparação 30 × 30. Conferir a primeira clonagem integral em execução, perfil, áudio, resolução, carga do save, pausas, fechamento e imagens. Os atalhos foram validados em modo seco somente.
2. Separar regime pós-R4, rota reservada e teste com imagem parcial anterior ao percurso, ainda não preparada. Exigir redução total de esperas por PSO incluindo o boot, p95/p99 consistentes e resultados por chave e fase.
3. Medir DXGI, folga, memória compartilhada e duração dos picos no trecho denso e ao voltar. Comparar cada opção de memória isoladamente. Não há confirmação de 1 GiB líquido nem prova de impossibilidade.
4. Isolar 40 e 60 após o controle. Confirmar o intervalo pedido pelo título e >30 efetivos em cada janela de 60 s, sem FG. Confirmar DLSS Quality e preset K, inspecionar regressões visuais, estabilidade de 30 minutos e encerramentos. Deixar FG para etapa posterior. O [protocolo](PROTOCOLO-AB.md) contém os marcos, os pares e os critérios completos.
