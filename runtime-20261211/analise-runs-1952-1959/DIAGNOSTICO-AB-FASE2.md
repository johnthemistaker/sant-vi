# Sant-VI · diagnóstico A/B da Fase 2

**Atualização após o 09 B.** [Ir à análise da telemetria e à decisão da Fase 2.5](#5-sessão-09-b--diagnóstico-com-trace-e-timeline). A passagem solicitada abaixo foi realizada. A recomendação atual é iniciar a implementação sem exigir outro ensaio. As seções 1–4 documentam o diagnóstico anterior dos atalhos 01–03.

12/12/2026 · horário de Brasília · [guia das três partidas](GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md) · [protocolo A/B](S:/Sant-VI-dev/fase2-20261212/PROTOCOLO-AB.md) · [manifesto](C:/Sant-VI-dev/fase2-20261212/AB/candidata/manifest.json)

**Decisão.** A candidata ainda falha no critério de jogabilidade. Recomendo uma passagem [09 B · Telemetria e timeline 30](C:/Sant-VI-dev/fase2-20261212/AB/opcoes/09%20B%20-%20Telemetria%20e%20timeline%2030.cmd) antes da implementação, pela rota de B30, com a mesma imagem inicial e DLSS K sem FG. Já há evidência para definir o P0. A passagem serve para decidir como separar preparação, retenção e custo do driver e para localizar o atraso de submissão. Nenhuma das três pastas tem esse perfil. Não usaria uma segunda passagem para mudar RT ou alocação nesta etapa.

**P0 da Fase 2.5.** Atacar primeiro a criação bloqueante de PSOs caros fora da seleção. Pré-construir os blobs ausentes a partir de receitas já disponíveis, com prioridade por custo e fase de primeiro uso. Separar essa tarefa da manutenção de objetos vivos. Corrigir a perda coletiva de objetos sob pressão, preservando um limite de memória e medindo cada chave. Em paralelo, tratar o acesso misto residual de 72 bytes como pendência de integridade. Mesmo zerando aritmeticamente todas as esperas visíveis de PSO, o melhor resultado seria 25,61 FPS. A segunda frente necessária é reduzir o atraso antes do envio nas cenas pesadas.

## 1. Integridade e comparação

| Medida | 01 A30 | 02 B30 | 03 B40 |
|---|---:|---:|---:|
| Revisão | 3ebf188 | 9d90fec | 9d90fec |
| Início e fim do processo | 00:04:24–00:10:07 | 00:11:05–00:15:45 | 00:16:40–00:26:12 |
| Processo completo, s | 342,654 | 280,217 | 572,563 |
| Do início à criação DLSS, s | 213,081 | 54,946 | 321,085 |
| Primeiro e último limite do recorte | 00:07:59,197–00:10:01,494 | 00:12:03,166–00:15:42,357 | 00:22:05,699–00:26:05,427 |
| Intervalos / blocos | 2.356 / 23 | 4.271 / 40 | 5.005 / 43 |
| **Tempo analisado, s** | **122,296** | **219,189** | **239,726** |
| **FPS efetivo / otimista sem PSO** | **19,26 / 22,81** | **19,49 / 23,48** | **20,88 / 25,61** |
| FPS dos primeiros 120 s completos¹ | 19,63 | 20,01 | 20,41 |
| Melhor janela de pelo menos 60 s | 22,02 | 21,81 | 28,28 |
| p50 / p95 / p99 em ms | 39,83 / 82,15 / 365,25 | 41,05 / 81,29 / 245,68 | 39,00 / 72,03 / 128,46 |
| Maior intervalo, s | 2,341 | 8,257 | 13,763 |
| >100 ms, total (com / sem PSO) | 65 (47 / 18) | 126 (89 / 37) | 72 (52 / 20) |
| >500 ms, total (com / sem PSO) | 14 (12 / 2) | 16 (14 / 2) | 12 (11 / 1) |
| >1 s, total (com / sem PSO) | 5 (5 / 0) | 6 (5 / 1) | 4 (4 / 0) |
| >100 ms por minuto, com / sem PSO | 23,06 / 8,83 | 24,36 / 10,13 | 13,01 / 5,01 |
| Segundos em intervalos >100 ms, com / sem PSO | 19,441 / 4,633 | 37,157 / 7,098 | 42,350 / 3,219 |
| União de esperas PSO no recorte, s | 18,990 | 37,281 | 44,300 |
| União PSO / duração de intervalos >1 s, s | 7,138 / 7,262 | 14,880 / 16,349 | 27,867 / 28,049 |
| Máximo DXGI local / orçamento / excesso, MiB | 7.528 / 7.063 / +465 | 7.278 / 7.081 / +197 | 7.286 / 7.073 / +213 |
| DEFAULT livre / texFree / no pool no pico, MiB | 362 / 340 / 875 | 146 / 434 / 888 | 133 / 301 / 957 |
| Acima do orçamento / amostras | 3 / 12 | 15 / 22 | 14 / 23 |
| Alerta de janela sobre buffer tomado | 0, proteção ausente | 0, proteção ligada | ≥1, proteção ligada |
| Código de saída / suspensão excedeu prazo | 0 / sim | 0 / sim | 0 / sim |

¹ Só intervalos completos terminados até 120 s. As janelas móveis de 60 s começam a cada intervalo e acabam no primeiro fim que completa 60 s. Os três resultados falham até na melhor janela. O ganho aparente de B30 sobre A30 é de 0,22 FPS com durações e percursos distintos. Sem A/A, 05 × 02, repetições AB/BA, marcos de rota e capturas visuais, não há estimativa confiável do efeito causal do catálogo, da paridade de imagem ou do benefício líquido de 9d90fec. Os tempos até DLSS incluem toda a permanência prévia em telas e transições. Não medem isoladamente o custo de boot.

**Perfil efetivo.** As variáveis previstas pelo manifesto coincidem com as configurações salvas. Console Series X confirmado em play.log, 1920×1080, DLSS Quality 1280×720, preset K, RR e geração de quadros desligados, texturas Full, orçamento de streaming 2800, RT_INDEXED ligado, table pages staged, ends128. Prevalece a configuração de ambiente sobre os valores antigos do INI. Excluídas as sessões anteriores com XeSS ou pedido de XeFG.

**Atenção ao 03.** Em A30 e B30 as cinco chamadas de intervalo pediram 33,333 ms. Em B40 o runtime aplicou a configuração 40 sobre 30, mas as cinco chamadas registraram **16,667 ms** nos quadros 0, 1, 2, 77 e 78. Nenhuma de 25,000 ms. A última antecede o 3D. O [relógio](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/frame.rs:87) usa o pedido em microssegundos. Isso não mede FPS entregue nem exclui outro limitador interno. O bloco final de 43,18 FPS também contraria um teto rígido de 40 durante toda a sessão. Reprovar 03 como teste controlado de cadência a 40 até reconciliar os dois controles.

### Conferência dos arquivos

- **01 · 20261212-000346-6a504ebd1401** [inicio.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/inicio.json) · [fim.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/fim.json) · [config.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/logs/config.json) · [exit.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/logs/exit.json) · [delta.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/logs/delta.json) · [play.log](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/logs/play.log) · [play.err](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-000346-6a504ebd1401/logs/play.err)
- **02 · 20261212-001033-3c69b3798726** [inicio.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/inicio.json) · [fim.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/fim.json) · [config.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/logs/config.json) · [exit.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/logs/exit.json) · [delta.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/logs/delta.json) · [play.log](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/logs/play.log) · [play.err](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001033-3c69b3798726/logs/play.err)
- **03 · 20261212-001613-0ef42c3e7cea** [inicio.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/inicio.json) · [fim.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/fim.json) · [config.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/config.json) · [exit.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/exit.json) · [delta.json](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/delta.json) · [play.log](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/play.log) · [play.err](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/play.err)

O controle declara build dev no log. A revisão foi conferida pela configuração e pelo SHA-256 do executável contra o inventário de controle do manifesto (bcb9d90f…ad5e). B registra o próprio SHA Git e seu executável confere com o manifesto (fe5f9338…58f7a). As duas revisões completas são 3ebf188afbcecbce7f0cce92e796d2a3874000ef e 9d90fec28b803b53b115f2bcd6a392302dd454e8.

- As três imagens de início coincidem com [estado.json](C:/Sant-VI-dev/fase2-20261212/AB/estado.json) e com o campo image de cada configuração, SHA-256 12e39879877923884be573a0f061a646eb6c7d2664b45a6872220747363acee0. São 29.712 arquivos, incluindo **3.736 blobs** pós-R4. Os 3.529 do guia são anteriores. Nenhuma partida herdou o delta da anterior. Estado global do driver e ordem continuam como variáveis.
- Releitura de tamanho e SHA-256 de todas as entradas de fim.json contra os arquivos privados em disco. Zero divergências nas 89.387 entradas. Os dois hashes DRS de cada config e exit coincidem. Os arquivos de saída e inventários existem nas três sessões.
- Windows, Application e System, 00:03–00:28 local. Apenas dois eventos Brave-Browser 256, dois Security-SPP e um DistributedCOM 10016. Sem AppHang, Application Error, WER ou reset de vídeo registrado nesses canais e período. As três janelas receberam pedido de fechamento, excederam o prazo de suspensão do título cerca de 1 s depois e saíram com código 0. Linhas 1737/1740, 1718/1723 e 2886/2889 de play.err. O processo terminou e a auditoria fechou. A suspensão interna ficou incompleta, sem evidência suficiente para afirmar perda de save.

| Diferença entre inventários | A30 | B30 | B40 |
|---|---:|---:|---:|
| Arquivos finais / changed de delta.json | 29.759 / 65 | 29.807 / 113 | 29.821 / 126 |
| Adicionados / ausentes / alterados no mesmo caminho | 53 / 6 / 6 | 101 / 6 / 6 | 115 / 6 / 5 |
| Blobs finais / novos | 3.778 / **42** | 3.826 / **90** | 3.836 / **100** |
| Novos com gravação dentro do recorte | 39 | 90 | 100 |

Os seis caminhos ausentes por sessão pertencem aos dados privados. Os 3.736 blobs anteriores mantiveram nome, tamanho e SHA-256 em cada braço. O delta conta diferenças gerais. A contagem de blobs usa a diferença por caminho sob cache/pipelines/blobs. B30 e B40 compartilham 41 nomes novos, oito repetem nas três sessões.

**Regra de cálculo.** Usei os blocos inteiros de title present intervals raw posteriores a DLSS: feature made e anteriores a title: suspending. Alinhei samples_us pelo retorno end_unix_us. Descontinuidade máxima entre blocos de 67 / 64 / 102 µs. FPS = N / soma dos intervalos em segundos. Percentil de posto superior. Cada stall on draw/dispatch cobre o instante final menos ms até o fim registrado. Uni sobreposições entre threads antes de intersectar cada Present. Qualquer interseção conta. Os limiares são estritos e cumulativos. Deslocamentos de ±1 e ±5 ms preservam as contagens nos três cortes. [wait_for](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make.rs:550) só anuncia a partir de 50 ms. “Sem PSO” significa sem sobreposição registrada. A estimativa otimista subtrai a união sem recalcular o restante. A transição anterior ao recorte teve seis registros made_here ≥1 s em A no quadro 5475, vários paralelos, e nenhum em B. Mantive essa transição fora da tabela principal.

## 2. Por que o catálogo não resolveu os congelamentos

| Contador | A30 | B30 | B40 |
|---|---:|---:|---:|
| Receitas selecionadas / oferecidas | sem catálogo | 63 / 63 | 63 / 63 |
| Tentativas / puladas por índice / construídas / falhas | 2.052 / 2.052 / 0 / 0 | 63 / 0 / 63 / 0 | 63 / 0 / 63 / 0 |
| taken / soma de expired | 0 / 0 | 16 / 47 | 5 / 58 |
| Fração tomada das 63 | — | 25,4% | 7,9% |
| Trabalho acumulado dos workers, s | 5,412 | 5,089 | 2,305 |
| Registros made_here ≥1 s no recorte, gráficos / compute | 3 / 1 | 7 / 0 | 3 / 5 |
| Com novo blob único a ±2 ms do fim | 4 / 4 | 7 / 7 | 7 / 8 |
| Com chave reconstruída nessa associação | 3 / 4 | 7 / 7 | 6 / 8 |

**Não faltou espaço inicial para as 63.** [priority.f2](S:/Sant-VI-dev/fase2-20261212/catalog/priority.f2) é idêntico ao arquivo empacotado. O [mapa de seleção](S:/Sant-VI-dev/fase2-20261212/evidence/selection.json) contém 38 gráficos e 25 compute, incluindo cinco variantes quad entre os gráficos. Todos os 63 blobs associados já constavam do inventário inicial. Em B, make_cached=true permite construir mesmo havendo blob. on_disk=0 conta criações puladas pelo índice e não mede ausência de blobs. A soma taken + expired fecha 63 nas duas sessões. Não sobrou saldo para rejeição inicial por retention_limit. taken registra a retirada do objeto, sem garantir latência zero.

**Houve descarte coletivo antes de parte das demandas.** O campo expired é local a cada [save](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/ahead.rs:493). Ler apenas o último checkpoint produziria zero incorretamente.

- B30, linhas 54/58/207/452/576/1725. Já havia 63 construídos às 00:11:33. Seis tomados às 00:12:13. Às 00:12:33,887 o checkpoint registra 2.180 pedidos base, 16 tomados e **47 descartados**. Nenhuma nova tomada até 2.724 pedidos.
- B40, linhas 55/59/200/1628/2891. Construção completa às 00:17:06. Às 00:22:07,941 havia 1.554 pedidos base, 5 tomados e **58 descartados**. Sem novas tomadas até 2.795 pedidos.
- [open e world](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/ahead.rs:249) mantêm o catálogo fora do temporizador antigo de 90 s. Com catálogo ativo antes do encerramento, o ramo de pressão em save esvazia a prateleira. [room](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/ahead.rs:376) exige pelo menos 4 GiB de commit disponível e uso local abaixo do alvo interno, com leituras válidas. No entorno do descarte, B30 registrou 6.849/6.639 e 6.888/6.636 MiB de uso/alvo. B40 registrou 6.705/6.628 MiB às 00:22:11. A pressão local é compatível com o gatilho, inclusive abaixo do orçamento DXGI. Sem a leitura exata de commit e orçamento no instante da decisão, não se distingue qual condição disparou.
- [note e merge](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/ahead.rs:119) preservam primeiro os pedidos recentes e depois o histórico. Verifiquei o cabeçalho BLAKE3 de first-use-v1.txt e limitei a leitura aos primeiros asks finais. Após o índice do descarte ainda aparecem **16 chaves base selecionadas em B30** (8 compute e 8 gráficas) e **28 em B40** (14 de cada). Excluí as variantes quad dessa conta. É evidência de demanda tardia por receitas selecionadas. Sem trace não é possível converter essas ocorrências em segundos de espera.

### Evidência por criação longa

**O principal padrão nas pausas extremas foi trabalho fora da seleção.** Nas duas B, 14 de 15 registros made_here de pelo menos 1 s têm um único arquivo novo a até 2 ms do fim. Treze têm também chave reconstruída e todas essas chaves estão fora das 63. Em B40, os cinco compute desse grupo estavam fora da seleção. Isso sustenta priorizar cobertura. Não prova que todo o tempo foi gasto dentro do driver.

Método independente do trace. Cruzei os horários de última gravação dos blobs novos verificados com o horário final dos stalls. Para restringir a identidade, recalculei chaves de blob em memória a partir dos metadados de criação, DXIL e serialização da assinatura raiz, usando a lógica estática de [compute](S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z/link_compute.py) e [gráficos](S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z/link_graphics.py) sobre a lista de pedidos de cada sessão. Sem criar dispositivo, shader ou PSO. O [catálogo de descrições](S:/Sant-VI-dev/fase2-20261212/catalog/catalog.tsv) corresponde ao arquivo created-pipelines.bin inicial, SHA-256 d9e4b322930f7e4d5d1d4e2beba0be155205f424f8cda44fe324080324b535a6. As 16 associações com receita abaixo têm descrição e tradução base dos estágios no inventário inicial. A variante quad requer verificar também a tradução específica. O blob de driver e a tradução DXIL são artefatos diferentes.

A gravação é assíncrona. A atribuição temporal é um indício forte, sujeito a colisão, fila de escrita e variantes não reconstruídas. Para as chaves recuperadas houve um candidato por blob na busca. Cada linha referencia play.err do respectivo braço. Δ = mtime menos fim da espera. O identificador de blob é abreviado. O tempo mede wait_for no chamador que assumiu a criação.

| Braço · linha | Quadro | Tipo | ms | Blob · Δ µs | Receita base candidata |
|---|---:|---|---:|---|---|
| A · 1086 | 5690 | G | 1.036 | a1c6454b · +425 | 9b6aebb1dd2e1e635b420cf9a0677677 |
| A · 1311 | 6615 | G | 1.674 | f879ffa1 · +1930 | não resolvida |
| A · 1511 | 7368 | G | 1.243 | 63fa7052 · +813 | 047b5f69190073a3cc98f8e903b5d077 |
| A · 1714 | 7831 | C | 2.151 | 17540b66 · +1063 | 37bf9b0f40599d120cfb1e3028812c2d |
| B30 · 1121 | 3340 | G | 1.041 | 9faff442 · +270 | 5c629c2ebc3e09a4b4bf0b17e183f8a3 |
| B30 · 1364 | 4447 | G | 3.433 | 378270f6 · +1311 | 0094aaa5f93ab77a4530978fc6193664 |
| B30 · 1367 | 4447 | G | 3.499 | 0a2aa465 · +464 | afe1bfe108e2e2f0708425181db8282b |
| B30 · 1370 | 4448 | G | 2.887 | 18fbf956 · +769 | e62aceef55820e66bf62bb929f524d7e |
| B30 · 1373 | 4448 | G | 1.845 | c32e6a9e · +719 | 75e318643b7a07cc5e85806849e477a5 |
| B30 · 1655 | 5459 | G | 1.434 | 2d96fcf0 · +921 | 7e90f399ec57d186f9afb71a15108587 |
| B30 · 1700 | 5578 | G | 1.214 | f77980ba · +280 | f6463c3d42e4d51121fd0507fbbd669e |
| B40 · 1685 | 18727 | G | 3.918 | sem par | indeterminada |
| B40 · 1840 | 19307 | G | 1.108 | 5fb2978b · +724 | não resolvida |
| B40 · 2114 | 20068 | C | 2.042 | 17540b66 · +344 | 37bf9b0f40599d120cfb1e3028812c2d |
| B40 · 2307 | 20736 | C | 3.967 | f69413e9 · +833 | 61f46b4cf1a4eb961b4ed9899a9c40c5 |
| B40 · 2310 | 20736 | C | 4.230 | 5bf01225 · +608 | 991410535ae3e30e4558a1180922f4f0 |
| B40 · 2360 | 20882 | G quad | 1.023 | 983ff713 · +683 | 6757263c4a094baddfadc0245516a4f8 |
| B40 · 2418 | 21074 | C | 6.758 | dde829a1 · +1100 | 6b695e6e9bf661b09ea530d43f009e9f |
| B40 · 2421 | 21074 | C | 6.951 | 7154259d · +1451 | bbc4af277d1b4adc575c78f2d040699e |

- B30, 00:14:43,075. Dos 8,257 s entre apresentações, 8,227 s cobertos. Os gráficos de 4447 se sobrepõem. Os de 4448 prolongam a pausa. Somar tempos dos workers superestimaria a travada.
- B40, 00:24:07,874 e 00:24:38,276. Os pares de compute de 20736 e 21074 cobrem 8,198 de 8,236 s e 13,709 de 13,763 s. A chave 37bf9b0f… também aparece com o mesmo blob novo em A. É uma boa verificação de repetibilidade na imagem pós-R4.
- O gráfico 18727 aparece após os 58 descartes, sem gravação nova próxima. Objeto descartado, recriação com blob, contenção ou trabalho sem escrita continuam possíveis. A ausência de arquivo novo não demonstra acerto de cache. No corte ≥500 ms só 20/24 criações B30 e 9/12 B40 têm arquivo novo próximo. Não generalizar a explicação dos casos extremos para todos os stutters.

### Limite da evidência de fase

O perfil B-timeline ativa LARP_F2_TRACE=1 e define LARP_TIMELINE_PATH. Ambos os B recebidos têm o primeiro em zero e o segundo ausente. A também não produz esse trace. Não há timeline.tsv nem eventos F2 associados às três sessões. **dropped e truncamento são indetermináveis.** Não há arquivo do qual extrair uma última linha, nem evidência de falha do gravador. Os blocos raw do log comum são independentes.

O [evento detalhado](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/f2.rs:99) separaria queue_us, translate_us, root_us, io_us, validate_us, cached_create_us, cold_create_us, enqueue_us, source, hr e outcome. Todos indisponíveis aqui. made_here distingue o responsável de quem esperou. Não informa a duração de Create*PipelineState, se o driver aceitou o blob ou se houve recusa e nova tentativa. O DXIL já existente reduz a plausibilidade de tradução inédita como explicação geral, mas não mede o custo real da tradução.

## 3. Pausas residuais, ritmo e memória

Há 75 intervalos acima de 100 ms sem PSO sobreposto. A única pausa de mais de 1 s desse grupo foi em B30 às 00:12:04,879, com 1.405,58 ms. A amostra de memória mais próxima ainda tinha 425 MiB de margem DXGI. Não há base para atribuir toda pausa à saturação de VRAM.

| Indicador dos intervalos >100 ms sem PSO | A30 | B30 | B40 |
|---|---:|---:|---:|
| Ocorrências | 18 | 37 | 20 |
| Em bloco com ExecuteCommandLists máximo ≥100 ms | 15 | 34 | 17 |
| Com amostra DXGI mais próxima acima do orçamento | 12 | 28 | 12 |
| Em bloco inteiro sem PSO | 0 | 15 | 0 |
| Em bloco com pico de fence reportado ≥100 ms | 6 | 0 | 0 |

Amostra de memória mais próxima do fim de cada intervalo, distância máxima de 5,18 s. Os picos de ExecuteCommandLists são por bloco de vários segundos, podem incluir outra travada e podem englobar a própria criação de PSO. Não há como decompor trava, tradução, espera pelo título e driver por chamada. Os picos de fence medem o caminho sinal–valor das fences relatadas, não uma espera cronometrada da CPU.

- B30, blocos raw 1402, 1427 e 1517. Os 15 intervalos sem PSO em blocos também sem PSO somam 2,689 s, em grupos de 7, 2 e 6. Máximos de ExecuteCommandLists de 594,08 / 68,94 / 149,09 ms. Builds RT máximos de 0,93 / 0,57 / 23,24 ms. No bloco 429, que contém a pausa residual de 1,406 s e outras pausas com PSO, o máximo de ExecuteCommandLists foi 1.209,42 ms.
- **Defasagem demonstrável.** O bloco B30 1380 cobre 13,19 s de Present e só 4,93 s ao multiplicar graphics + gap pelos quadros reportados. No bloco 1402 seguinte a conta inverte, 5,42 s contra 13,65 s. O notSent de 102,81 ms/quadro ali provavelmente carrega parte da espera anterior. Em B40 2429, são 14,52 s contra 0,80 s. Não imputar a pausa anterior ao bloco seguinte por data de emissão.
- A30 1544 contém seis intervalos residuais, build RT máximo 107,22 ms, cópias de posições 2,53 ms/quadro e fence máxima 270,30 ms. Em 1568 as cópias chegam a 4,46 ms/quadro. Existe risco pontual de RT e sincronização. Em B40 1667 a pausa residual foi 624,63 ms com ExecuteCommandLists máximo de 491,35 ms e build máximo de 0,58 ms. A assinatura varia.
- heapfeed avisou uma vez por processo sobre espera por threads copiando, 2,23 / 2,06 / 9,18 ms. Os resumos de sendprep não reportaram violação de ordem nem envio com dependência pendente. A acusou espera de valor e fence pendentes antes do DLSS, linhas 969–970. O trim de driver reportou operações longas em A e B30 (até 27,54 e 32,51 s), mas a duração da tarefa não é bloqueio de Present. Em B40 as cinco operações terminaram antes do DLSS, portanto não são condição necessária para os piores congelamentos.

### Orçamento de tempo sem as pausas grandes

Seleção explícita de blocos com zero interseção PSO, nenhum intervalo >100 ms e taxa inferior a 30. Médias ponderadas por quadros, em ms/quadro. A segunda seleção usa graphics ≥24 ms como aproximação de carga gráfica alta. Não há marcador geográfico para chamar esses blocos de rota idêntica na cidade.

| Seleção | Blocos / quadros | FPS | Gráficos | Entre listas | notSent | Enviado sem iniciar | Deste, atrás de COPY | Builds RT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A30 | 4 / 553 | 27,17 | 21,18 | 15,51 | 12,52 | 2,15 | 1,95 | 0,45 |
| B30 | 6 / 740 | 24,13 | 24,65 | 17,29 | 14,73 | 1,73 | 1,57 | 0,52 |
| B40 | 7 / 936 | 26,23 | 19,85 | 18,25 | 15,84 | 1,63 | 1,53 | 0,85 |
| B30 · alta carga | 5 / 597 | 23,33 | 26,47 | 17,00 | 14,47 | 1,68 | 1,51 | 0,54 |
| B40 · alta carga | 2 / 234 | 22,86 | 25,54 | 18,18 | 15,70 | 1,62 | 1,47 | 0,98 |

Blocos pelos números das linhas raw em play.err. A30 1121, 1212, 1434, 1483. B30 813, 890, 1161, 1211, 1332, 1541. B40 2221, 2478, 2525, 2615, 2639, 2686, 2798. Nos dois B a seleção pesada usa os cinco e os dois primeiros respectivamente.

**Déficit comprovado.** Em B30 pesado faltam cerca de 9,5 ms por quadro para 33,33 ms, e em B40 cerca de 10,4 ms. A GPU ocupa 25–26 ms. A maior parte da lacuna é tempo sem submissão disponível, 14–16 ms. O tempo atrás de COPY é uma parcela do tempo já enviado e este é parte da lacuna. Mesmo eliminando hipoteticamente essa categoria de COPY, a conta não fecha. O custo de builds já integra gráficos. As cópias de posições não aparecem entre as zonas destacadas dos sete blocos pesados, o que não equivale a zero. Não inferir que todo notSent seja recuperável, que seja só trava de CPU ou que RT_INDEXED seja a causa. Os dados não separam pacing, produção do título, preparação, tradução e dependências.

### Residência e integridade

| MiB no máximo de uso local, salvo indicação | A30 · linha 1583 | B30 · 1492 | B40 · 2843 |
|---|---:|---:|---:|
| Horário | 00:09:42,226 | 00:15:04,278 | 00:26:00,344 |
| Alvo interno / acima dele | 6.621 / 907 | 6.639 / 639 | 6.631 / 655 |
| Amostras acima do alvo | 11/12 | 22/22 | 23/23 |
| DEFAULT capacidade / livre / maior vão | 2.304 / 362,38 / 124 | 2.048 / 146 / 121,81 | 2.048 / 133,25 / 40 |
| Livre agregado / parte texFree | 702 / 340 | 580 / 434 | 434 / 301 |
| Geometria / streaming / objetos de textura | 1.388 / 1.227 / 1.110 | 1.336 / 1.117 / 1.113 | 1.320 / 1.170 / 1.102 |
| Cópias do título / RT | 781 / 512 | 785 / 526 | 780 / 544 |
| Máximo compartilhado no recorte | 1.255 | 1.355 | 1.281 |
| Máximo DEFAULT livre / máximo texFree, independentes | 414,56 / 364 | 246,38 / 535 | 207,50 / 414 |
| Economia de payload de posições frente a expanded | 38,5% | 38,3% | 31,2% |

Máximos observados, memória até 100 ms após o recorte. DEFAULT usa heap_free da linha RT vizinha (diferença inferior a 0,1 ms nos picos). texFree já integra o livre agregado e no pool já integra o uso local. O valor sem pool reúne driver, DLSS, swap chain e outros custos. Não é atribuível isoladamente ao DLSS. A economia de payload é 1 − soma(payload)/soma(expanded), sem inferir economia física ou benefício líquido de leitura.

Nos picos de B, texFree supera o excesso DXGI. Para voltar ao orçamento só por essa via seria necessário liberar fisicamente cerca de 45% e 71% desse espaço. Já para voltar ao alvo interno faltariam 59 e 221 MiB mesmo devolvendo todo o livre agregado, com carga restante fixa. Nenhum maior vão DEFAULT nos picos chega aos 128 MiB de um heap inteiro. Não há eventos por heap, saídas ou mapas dos pools D3D12MA para quantificar blocos evacuáveis. O volume livre agregado é um teto hipotético. Não demonstra vazamento ou ganho garantido do atalho 15.

**Janela de 4 MiB.** Em B40, [play.err:2811](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-001613-0ef42c3e7cea/logs/play.err:2811) às 00:25:51,802 registra at=0x15cfaf000 len=72 com proteção ligada. Quando não encontra recorte seguro, [shadow.rs](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/shadow.rs:5311) avisa e mantém o espelhamento. 72 bytes é o alcance informado, não o tamanho da janela. O aviso é emitido uma vez, não conta ocorrências. Não implica corrupção visual comprovada. Não declarar essa frente encerrada.

## 4. Decisão e critérios para a Fase 2.5

1. **Uma passagem diagnóstica agora, 09 B a 30.** Repetir a entrada, a travessia densa por pelo menos 120 s, a transição que acumulou gráficos e o retorno. Conservar a imagem pós-R4, registrar marcos e horário. O 09 tem sobrecarga própria. Se houver margem para um segundo ensaio, usar 08 apenas para separar o custo adicional da timeline no contraste 08 × 09. A decisão de prioridade já independe dessa segunda rodada.
2. **Critério do trace.** Em play.err ligar wait, demanda, operação de criação, origem, receita base/quad, blob, HRESULT, resultado, discard e ordem de uso. Separar hit retido, hit em disco, ausência, recusa e reconstrução. Contabilizar intervalos concorrentes por união e reportar fila e custos de cada fase separadamente. No [gravador](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/timeline.rs:34) conferir 14 campos por linha, último registro completo, proximidade do fechamento e progressão de dropped. Delimitar trechos com perda. Cruzar frame, call, submission, lista e grupo. Em submit separar aquisição da trava do registro. Em gap separar notSent e enviado. Casar copy_signal, copy_wait e fence por valor e fila. Não subtrair ticks da GPU de microssegundos da CPU. Usar gpu_zone para builds, posições e cópias. Relacionar default, heap_exit e texpool com alvo, orçamento e liberações físicas.
3. **P0 de PSO.** Em [catalog.rs](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/catalog.rs), [ahead.rs](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/make/ahead.rs:426) e [blobs.rs](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/blobs.rs), incorporar aprendizado por custo observado, reutilização e distância até a demanda. Começar pelos pares 21074, 20736, 4447–4448 e pela chave recorrente 37bf9b0f. Confirmar identidades no trace antes de fixar a lista. Priorizar materializar blobs ausentes antes da travessia, depois reter objetos próximos e caros. Trocar o descarte coletivo por redução progressiva com margem de segurança, retomada após recuperação e controle separado de commit e VRAM. Não elevar cegamente o limite de 48 MiB. Medir carga total, segundos bloqueados e zero pausas >1 s por PSO conhecido, inclusive em rota reservada.
4. **P0 de integridade e P1 de ritmo.** Capturar o acesso misto em shadow e regions, validar limites e conteúdo antes de alterar a decisão de espelhamento. Reconciliar o intervalo de 03. Investigar produção das listas e serialização em host/sendprep, fila e heapfeed pelos tempos por submissão. Confirmar redução de notSent sem introduzir espera em outro estágio, violações de dependência ou piora de cauda.
5. **Ordem dos ensaios posteriores.** Entre os opcionais de memória, 02 × 15 tem melhor justificativa se texpool revelar blocos evacuáveis. 22 depende de evidência de folga aproveitável nos chunks mapeados. 26 isolado mistura mudanças, exige 02 × 24, 24 × 25 e 25 × 26. Reservar 02 × 12 para custo de leitura RT se o trace apontar as zonas correspondentes. Preservar Full, RT_INDEXED e a qualidade visual na referência.
6. **Aceitação.** Medir A/A e custo da instrumentação, 05 × 02 para o catálogo e base atual contra revisão futura em imagens idênticas. Quatro pares AB, BA, AB, BA por contraste, mesmos marcos, câmera, áudio, clima e entrada. Não treinar na rota reservada. Exigir melhora além do ruído, menor tempo total perdido, p95/p99 sem regressão, margem de residência sustentada e verificação visual de transparências, sombras, reflexos, cabelo, geometria distante e mips. Para alegar >30, confirmar intervalo adequado e superar 30 em cada janela móvel de 60 s com pausas, sem FG, e repetir o finalista por 30 min ou mais.

Auditoria somente leitura das sessões, fontes e configuração. Única saída produzida em disco nesta etapa, este diagnóstico. Nenhuma execução do título, Vereda, build ou mudança de estado operacional.

## 5. Sessão 09 B · diagnóstico com trace e timeline

**Decisão atualizada.** O 09 foi concluído. Já há evidência para iniciar a Fase 2.5. Priorizar os PSOs que bloqueiam a primeira utilização, incluindo variantes quad e objetos caros de recriar mesmo com blob. Tratar em paralelo a conclusão de listas diferidas e as demoras dentro de submit. Manter a retenção seletiva sob pressão, com prioridade menor que a cobertura. O ensaio 15 é útil para memória em uma rodada separada. Nenhum novo atalho é pré-requisito para o P0.

### 5.1 Integridade, comparabilidade e recorte

Sessão [20261212-005039-135fbe1ec9c4](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4) · [config](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/config.json) · [console](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/play.log) · [trace](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/play.err) · [timeline, 722 MB](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/timeline.tsv) · [delta](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/delta.json) · [saída](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/exit.json).

B-timeline, 9d90fec, Series X, DLSS Quality K 1280×720 para 1920×1080, FG e RR desligados. Cinco pedidos de 33,333 ms. LARP_F2_TRACE=1 e LARP_TIMELINE_PATH presentes. Mesmo inventário inicial pós-R4, SHA-256 idêntico ao da seção 1. Todos os 29.822 arquivos finais conferem em tamanho e SHA-256. Diferenças de inventário 116 entradas novas, seis ausentes e cinco alteradas, total 127. Os 3.736 blobs iniciais permaneceram idênticos. Entraram 93, total 3.829. DRS final idêntico ao inicial. De 00:51:12,329 a 00:57:27,512, saída 0, pedido de fechamento às 00:57:24,285 e suspensão interna fora do prazo. Sem eventos em Application e System de 00:50 a 00:59.

DLSS criado às 00:53:18,503. Mesmo método da seção 1, com 46 blocos completos de 00:53:21,100 a 00:57:22,519 e descontinuidade máxima de 75 µs. O 09 tem instrumentação adicional e percurso não controlado. Não serve como repetição equivalente do 02 para alegar ganho.

| Medida | 09 B |
|---|---:|
| Intervalos / tempo | 5.238 / 241,416 s |
| FPS efetivo / melhor janela móvel de 60 s | **21,70 / 28,17** |
| FPS otimista, critério anterior ≥50 ms / todos os waits F2 | 24,56 / 25,95 |
| p50 / p95 / p99 | 33,93 / 76,98 / 135,93 ms |
| Maior congelamento | 3,985 s |
| União das esperas, critério anterior / todos os waits | 28,126 / 39,588 s |
| Tempo em pausas >100 ms, com / sem PSO pelo critério anterior | 27,185 / 11,226 s |
| Pausas >100 ms por minuto, com / sem PSO pelo critério anterior | 14,66 / 10,94 |
| Pico local / orçamento / excesso | 7.620 / 7.067 / **+553 MiB** |

| Corte estrito | Total | Com / sem PSO ≥50 ms | Com / sem qualquer wait F2 |
|---|---:|---:|---:|
| >100 ms | 103 | 59 / 44 | 79 / 24 |
| >500 ms | 20 | 13 / 7 | 16 / 4 |
| >1 s | 8 | 6 / 2 | 7 / 1 |

**O log comum omitia parte do custo.** Reconstituí também a união de intervalos de wait_us até o horário do evento F2, incluindo chamadas curtas em paralelo. Vinte das 44 pausas antes classificadas sem PSO continham esperas curtas, 2,076 s de interseção. Restam 24 pausas somando 6,493 s sem qualquer wait F2 sobreposto. A mera interseção não prova que a operação ocupou o caminho crítico. As duas taxas otimistas mantêm o resto do trabalho fixo.

### 5.2 O que o trace resolve sobre o catálogo

- **63 selecionados, 63 oferecidos, 63 construídos e retidos** até 00:51:54,540. Todos vieram de disco. Os workers acumularam 19,95 s de trabalho, incluindo duas chamadas com blob de 4,699 e 5,351 s antes do recorte. O tempo acumulado dos workers não equivale ao atraso de inicialização.
- **16 tomadas**, seis antes do recorte e dez dentro dele. **47 descartes explícitos por budget** a partir de 00:53:43,873, quadro 2917, linhas 9262–9309. Sem descarte inicial por falta de vaga. O motivo não separa commit de pressão local. O uso local excedeu o alvo interno nas 24 amostras, mesmo nas oito abaixo do orçamento DXGI.
- **25 chaves descartadas voltaram a ser pedidas.** Todas foram reconstruídas de disco, com 734,9 ms de trabalho acumulado, máximo individual de 69,85 ms e maior wait de 69,96 ms. Nenhuma delas explica uma criação de segundos. A espera mais longa já estava em curso quando veio o descarte.
- **Todas as 39 publicações de pelo menos 100 ms ficaram fora das 63**, tanto pela chave quanto pela base. As 19 de pelo menos 500 ms foram gráficas, incluindo sete variantes quad. Quinze das 19 não tinham blob e quatro usaram disco. Não generalizar a predominância de gráficos para B40, na qual os compute foram relevantes.
- No recorte, havia 1.616 eventos de publicação. Excluí os invólucros outcome=demand para evitar dupla contagem. Houve 1.513 de disco, 93 por ausência e dez por objeto retido. Das leituras de disco, 1.510 usaram blobs iniciais e três reutilizaram blobs gravados na própria sessão. O conjunto de 93 nomes com source=absent coincide exatamente com o delta de blobs. São 58 gráficos base, 25 quad e dez compute. Não houve HRESULT de recusa, blob danificado ou fallback após recusa registrado.

**Sete publicações ≥1 s, todas gráficas.** Valores em ms por operação, arredondados a 0,001. Quadro de início do evento, que pode diferir do quadro de retorno. Referência por linha do play.err. A coluna fila precede begin. Total é elapsed_us do evento, com demais custos internos. Create usa o ramo indicado. A fila de gravação foi medida à parte.

| Linha · quadro | Chave abreviada | Variante | Fila | Tradução | Root | I/O | Validação | Create com blob | Create sem blob | Enfileirar gravação | Total |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 9256 · 2917 | 17e385993b | base | 0,011 | 8,305 | 0,007 | 0,243 | 0,031 | **3.857,272** | 0 | 0 | 3.865,992 |
| 9328 · 2917 | 881e8773bc | quad | 0,007 | 17,919 | 0,004 | 0,076 | 0 | 0 | **4.018,416** | 0,018 | 4.036,991 |
| 11798 · 4024 | 571afc1633 | quad | 0,005 | 174,869 | 0,006 | 0,081 | 0 | 0 | 1.595,772 | 0,019 | 1.772,397 |
| 12057 · 4065 | 1a980e41db | base | 0,008 | 49,952 | 0,192 | 0,150 | 0 | 0 | 1.086,980 | 0,018 | 1.138,622 |
| 13551 · 5270 | c7495ed5f6 | base | 0,010 | 48,070 | 0,070 | 0,192 | 0 | 0 | 1.413,984 | 0,035 | 1.463,535 |
| 13558 · 5270 | 047b5f6919 | base | 0,007 | 9,524 | 0,005 | 0,128 | 0 | 0 | 1.348,450 | 0,020 | 1.359,387 |
| 14725 · 7729 | ba70488142 | base | 0,007 | 7,007 | 0,004 | 0,109 | 0 | 0 | 2.303,218 | 0,015 | 2.312,064 |

Em 2917, duas operações paralelas, uma de cada ramo, acompanharam o intervalo de 3.984,662 ms. A operação quad continuou depois do retorno do Present. A união das esperas longas cobre 3.979,397 ms. Não somar os dois tempos. O blob b3752884117297836dc4becc51212780 estava na imagem inicial, foi validado e aceito. O novo 78b45b12a0fe851155a1db0f0ce722a3 pertence ao quad. O trace mede tempo dentro de Create, sem distinguir compilação interna, contenção ou escalonamento do driver. A chave 047b5f6919 e o blob 63fa7052 confirmam diretamente uma associação antes inferida em A30.

Custos acumulados das publicações no recorte, sem descontar paralelismo, foram 19,840 s em Create sem blob, 16,570 s com blob, 15,061 s em tradução, 0,626 s em I/O, 0,048 s em validação, 0,019 s em root e 0,013 s em fila. A tradução é relevante no conjunto e chegou a 178,71 ms em uma operação. Os piores casos individuais ficam dentro de Create. Ver [instrumentação dos blobs](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/pipeline/blobs.rs) e [campos do trace](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/f2.rs:99).

### 5.3 Timeline e pausas residuais

**9.251.509 registros com 14 campos e quebra de linha.** A última linha é do quadro 7827, tempo 340.911.898 µs. O último dropped é 140.366 e coincide com timeline end lost=140366 no play.err:14788. Cerca de 1,49% das tentativas foram perdidas. Não há corte de linha ou sinal de truncamento final, mas existem lacunas internas. O gravador é assíncrono e anota o contador ao escrever. Um valor constante em um intervalo não certifica integridade dos eventos daquele quadro.

Alinhamento pelo relógio F2 do host, usando a mediana de horário de emissão menos time_us, e pela sequência raw 2518–7755. Há 5.235 eventos present correspondentes. Faltam os de 4173, 4485 e 5091. Mantive seus intervalos raw na estatística, sem inferir duração interna de present nesses casos. Os ticks GPU têm frequência registrada de 1 GHz. Usei diferenças GPU com GPU e CPU com CPU. O horário de emissão de gap ou gpu_list pode vir segundos depois da execução. Cruzei frame, call, submission, fila e ID de lista quando disponível.

**Das oito travadas >1 s**, todas tiveram ExecuteCommandLists acima de 100 ms e sete incluíram thin_pending acima de 100 ms. Na maioria, esse trecho contém a própria espera de PSO. Os 76 gaps desses quadros têm correspondência em gpu_list pela chave composta. A maior parcela individual já enviada e em fila foi 9,43 ms. O maior intervalo entre listas antes de enviar atingiu 3.946 ms. Abaixo, exemplos selecionados. Os tempos de CPU são inclusivos. Não somar colunas. O gap é da submissão indicada, não o total do quadro.

| Quadro · call · submission | Present ms | União wait F2 ms | Execute ms | Diagnóstico de CPU em ms | notSent / em fila ms | COPY / fence gráfica |
|---|---:|---:|---:|---|---:|---:|
| 2716 · 20085 · 12059 | 1.044,38 | 0 | 910,50 | submit 910,46, dos quais 842,73 após a trava até o registro | 972,94 / 0,19 | 4127 / 12913 |
| 2768 · 20366 · 12268 | 1.276,40 | 442,56 | 1.267,74 | thin_pending 1.255,68 para 19 listas pendentes | 1.258,98 / 9,43 | 4244 / 13163 |
| 2917 · 23716 · 13780 | 3.984,66 | 3.980,10 | 3.949,50 | thin_pending 3.944,30 com os PSOs paralelos | 3.946,04 / 1,65 | 5333 / 14764 |
| 4958 · 60856 · 36014 | 701,84 | 11,90 | 533,30 | submit 533,26, dos quais 163,00 antes do registro | 631,10 / 2,18 | 21703 / 37968 |
| 7034 · 93784 · 55739 | 636,34 | 0 | 443,77 | submit 443,70, dos quais 144,84 antes do registro | 510,56 / 1,85 | 34764 / 59394 |
| 7036 · 93828 · 55762 | 564,87 | 0 | 499,71 | thin_pending 469,31 | 498,89 / 2,84 | 34784 / 59417 |
| 7038 · 93880 · 55785 | 572,34 | 0 | 508,59 | thin_pending 503,76 | 535,03 / 4,00 | 34807 / 59442 |

**Dois caminhos distintos sem wait de PSO.**

1. Em 2716, o mutex levou cerca de 1 µs. A lista 109087, grupo 0, chegou à fence 12913 no registro de envio. O atraso ocorreu depois da aquisição. A região até o registro inclui planejamento, dependências, settle e sweep em [Host::submit](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/host.rs:10026). Em 4958 e 7034 também há demora na etapa posterior ao registro. O evento não permite escolher uma subfunção culpada. A amostra de memória mais próxima de 2716 estava 215 MiB abaixo do orçamento.
2. Em 7036 e 7038, o cruzamento thin_back por chamada e endereço com thin_chunk sobreposto mostra lotes de 474,68 e 553,98 ms, ambos com 98 chamadas. Em 2768 houve 178 waits curtos sobrepostos ao intervalo, máximo de 35,05 ms, e dois lotes paralelos de cerca de 1,26 s. [thin_pending](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/list/thin.rs:793) inclui promover, executar e aguardar gravações. Não é tempo puro de tradução DXIL. Em 2917, 32 listas têm grupo, 13 também têm ID correspondente em gpu_list. A lista 172445 está no grupo 0 da submissão 13780. Há listas internas com ID zero, portanto não se deve atribuir cada zona a uma lista do título por posição.

Entre os 24 quadros acima de 100 ms sem wait F2, 14 têm Execute acima de 100 ms, oito têm thin_pending acima de 100 ms e dois têm submit acima de 100 ms. O maior heapfeed observado nesses quadros durou 2,45 ms, copy_send 1,34 ms e rt_record 6,59 ms. A maior zona de RT chegou a 37,61 ms no quadro 7036. A fila já abastecida chegou a 79,06 ms nesse conjunto, contribuindo em alguns casos. Em 22 dos 24 a leitura DXGI mais próxima excedia o orçamento. Isso é associação, sem medida de paginação ou prova de causalidade.

**COPY e fences.** Os 35.977 copy_wait do recorte têm copy_signal do mesmo valor. Mediana de 29 µs e p95 de 82 µs entre os registros dessas duas chamadas no host. Não medem o custo no dispositivo. No quadro 2716, o sinal 4127 já vem perto do fim do submit e o wait foi enfileirado 29 µs depois. A fence gráfica 12913 foi sinalizada depois. A série de fences observada da fila 0 é crescente com uma lacuna na sessão. O [sinal](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/src/host.rs:9464) não registra a conclusão. Os 24 quadros residuais têm 202 gaps em 21 quadros, com 191 chaves correspondentes a gpu_list, e zonas em 22 quadros. Ausência de linha não equivale a custo zero. O trim de 46,234 s encerrado às 00:54:33 foi uma tarefa concorrente. Não há evidência para converter sua duração em tempo bloqueado do jogo.

### 5.4 O déficit abaixo de 30 FPS

Nos **21 blocos com graphics ≥24 ms e média abaixo de 30 FPS**, 2.007 intervalos, a média efetiva foi 17,99 FPS. Nos resumos completos, por quadro, gráficos 26,70 ms e lacunas 28,78 ms, com 26,02 ms de notSent, 1,89 ms enviados sem iniciar e 1,68 ms desse último grupo atrás de COPY. Incluem pausas e os contadores de GPU podem transbordar de um bloco para outro.

- Dentro desses blocos, os 1.634 intervalos de até 100 ms sem qualquer wait F2 ainda rendem **23,22 FPS**. Seleção de quadros dispersos, não trecho contínuo. Por quadro selecionado, os eventos disponíveis somam 8,78 ms em thin_pending, 14,61 ms em submit, 11,45 ms em notSent, 1,27 ms em fila, dos quais 1,09 ms atrás de COPY, 0,23 ms em posições RT e 1,27 ms em builds. Os gaps cobrem 1.418 desses quadros. Os tempos de CPU e GPU se sobrepõem e os registros parciais não fecham um orçamento exato.
- Só um bloco pesado inteiro cumpre também zero waits F2 e zero pausas >100 ms, linha 14602. Seus 151 intervalos renderam 29,94 FPS. Ampliando explicitamente para graphics ≥22 ms, há quatro blocos limpos, linhas 14556, 14602, 14625 e 14671. São 588 intervalos a **29,06 FPS**, com 23,94 ms gráficos e 10,37 ms entre listas, incluindo 7,09 ms sem envio e 2,22 ms em fila, 2,06 atrás de COPY. Esses blocos são curtos e o próprio pedido é 30. Não permitem prever desempenho destravado.
- A lacuna de envio é o principal componente recuperável a investigar. Não há suporte para tratar o mutex, COPY ou RT_INDEXED como causa única. Antes de alterar paralelismo, medir a parte de thin que executa trabalho, a parte esperando workers e as subfases antes e depois do registro em submit.

### 5.5 VRAM, alocação e integridade

Máximo às 00:55:31,437, [linha 13153](C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/play.err:13153). Uso local acima do orçamento em 16/24 amostras e do alvo em 24/24. Máximo compartilhado 1.391 MiB. Geometria 1.552, streaming 1.282, objetos de textura 1.083, cópias do título 802, RT 550 e no pool 943 MiB. Economia de payload de posições de 28,9% frente ao expandido.

| Pool D3D12MA no pico | Blocos | Capacidade MiB | Ocupado MiB | Livre MiB | Maior vão MiB |
|---|---:|---:|---:|---:|---:|
| 0 | 38 | 608 | 483,75 | 124,25 | 15,25 |
| 1 | 0 | 0 | 0 | 0 | 0 |
| 2 | 68 | 544 | 464,72 | 79,28 | 3,30 |
| 3 | 23 | 368 | 289,69 | 78,31 | 11,88 |
| 4 | 2 | 64 | 44,63 | 19,38 | 11,75 |

- DEFAULT no pico, 18 heaps com 2.304 MiB e 161,19 MiB livres. O heap 61237 estava inteiramente livre e saiu às 00:55:36,288. O 51952 já havia saído às 00:55:08,687. Dois heap_exit de 128 MiB, sem comprovação de queda líquida equivalente no DXGI. Nenhum pool de texturas indicou bloco inteiro livre no pico. O campo empty do [shim](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/d3d12ma/shim.cpp:333) é um indicador por pool.
- **Limite aritmético.** Os 462 MiB livres já incluem os 301 MiB texFree. Mesmo devolvendo todos, faltariam 91 MiB para o orçamento ou 532 MiB para o alvo de 6.626. Reduzir também o conjunto de recursos vivos e as cópias simultâneas.
- **Fragmentação posterior.** Às 00:56:43,987, linha 14447, eram 1.185 MiB livres, 566,25 em DEFAULT com maior vão de 44 MiB e 619 em texturas sem indicação de bloco inteiro vazio. Às 00:56:02,724 texFree chegou a 670 MiB. A oportunidade de compactação é real, mas o 09 não registra a ocupação individual dos blocos de streaming que [15 selecionaria](S:/Sant-VI-dev/fase2-20261212/src/crates/larp-gpu/d3d12ma/shim.cpp:363). O ensaio acrescenta trabalho sob a trava de submissão e cópias. Comparar com 02, medindo residência, recriações e cauda.
- **Janela de 4 MiB.** Duas verificações em 4965 para o mesmo endereço 0x15da09120, ambas com clip=Some, linhas 12924–12925. Nenhum aviso de sobreposição não resolvida. Continua pendente o acesso distinto de 72 bytes de B40.

### 5.6 Ordem de implementação recomendada

1. **P0 · Tirar a criação cara do primeiro uso.** Usar custo real de Create com e sem blob, fase de uso, recorrência e variante base/quad. Começar pelas sete chaves acima e pelas anteriores repetidas. Verificar em rota reservada. Exigir zero pausas >1 s nas chaves conhecidas, sem deslocar todo o custo para o boot. Retenção com limite e descarte gradual, medindo custo de reconstrução evitado. As 25 recriações após descarte não justificam simplesmente ampliar os 48 MiB.
2. **P0 · Reduzir bloqueio antes de enviar.** Cronometrar promoção, tradução e espera de listas em thin e separar dependências, settle, sweep e trabalho depois do registro em submit. Preservar ordem e integridade. Comparar notSent e os 24 casos residuais por minuto. Reduzir perdas do gravador antes de exigir rastreamento exaustivo.
3. **Memória e integridade.** Investigar recursos vivos e fragmentação separadamente. Se houver uma rodada específica de memória, usar 02 × 15 antes de 22 ou 26. Manter 12 para uma questão isolada de RT. Não há necessidade de outra partida para iniciar o código. Continuam valendo os critérios de paridade, repetições e validação da seção 4.

A sessão 09 resolve a distinção entre ausência de blob, custo com blob e descarte para este percurso. Não identifica o motivo interno da demora do driver nem reconstrói retroativamente as fases das outras sessões. Trabalho de auditoria somente leitura, com atualização exclusiva deste documento.
