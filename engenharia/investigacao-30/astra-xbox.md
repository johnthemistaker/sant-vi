# Sant-VI · Contratos Xbox D3D12, custo de gravação e meta de 30 FPS

**Parecer de 13/12/2026** — Primeiro medir quanto custa contar a própria tradução. Para otimização permanente, testar a fusão da contabilização de pendências com a construção da tabela. O código prova uma varredura adicional de aproximadamente 110 mil entradas por quadro. O tempo recuperável na última lista que atrasa o envio permanece desconhecido. Não há base para prometer 30 FPS nem para alterar qualidade, sincronização ou retenção.

## Alcance e procedência

Caminhos relativos a `S:/Sant-VI-dev/engenharia`. A = `auditoria-32-20261212`, P = `01-cpu/evidence/population.csv`. Código relativo a `01-cpu-r2/src/crates/larp-gpu/src`, árvore limpa em `ed6e32966383067ad6b8753065082a1a40dc76cf`. Os logs são de **0175fa2**. Conferi a diferença entre as revisões nessa pasta. Só mudaram `descriptor/host.rs` e `descriptor/stage.rs`. Os trechos de gravação e contagem abaixo continuam iguais. O custo de retirada de descritores pode mudar. Nenhum dado aqui mede uma partida de ed6e329.

Usei as referências locais do projeto. O inventário da coordenação `investigacao-30/sdk-paths.txt:1–144` aponta para arquivos de runtime e shims de outros checkouts em D, unidade indisponível nesta sessão. Não encontrei referência acessível ao SDK/GDK nos documentos consultados do checkout e da engenharia. Sem busca global própria, montagem, instalação, consulta externa, build, jogo ou GPU. Trato os contratos a seguir como implementação local e inferências sobre este título, sem certificação oficial de ABI Xbox.

## Medição reconstituída

Recalculei em memória as 138 linhas de P, perfis B, UI2, UIW, U e I. Critérios de `A/measure.py:4–12` e `01-cpu/population.py:4–25`. A partir de 10 s após a referência DLSS, pelo menos 2.000 draws, foco em metade ou mais do bloco, sem espera PSO identificada nem intervalo acima de 100 ms. UI1 e Reflex ficam fora. Para cada par de perfil e `end`, localizei `raw end_unix_us` em `A/<perfil>/play.err`, li os relatórios seguintes até a próxima janela e conferi contagens de frames, campos de tabela, vias de criação e tempo de Execute com P. Acrescentei os campos que P omite, conforme `tablefill.rs:500–551`. Exemplo completo em `A/B/play.err:3940–3949`. Médias por quadro ponderadas por `frames`, FPS pela soma de quadros dividida pela soma de segundos. Contadores arredondados com saldo por thread entre janelas (`tablefill.rs:445–507`).

19.200 intervalos, **27,319 FPS**, 36,605 ms, faltam 3,271 ms em média para 33,333 ms. Nos 114 blocos abaixo de 30 faltam 4,792 ms. Fila gráfica 27,673 ms, sem envio 6,813 ms, Execute 18,303 ms em 8,007 chamadas por quadro, com sobreposição. Não somar. A média limpa tampouco cobre os dez intervalos acima de 500 ms associados a PSO no recorte de decisão de `A/ANALISE-32.md`.

| Eventos por quadro, arredondados | 5 perfis | B isolado |
|---|---:|---:|
| Draws host | 8.213 | 8.187 |
| Fills anotados | 14.950 | 14.813 |
| Construções transitórias / persistentes | 13.671 / 109 | 13.521 / 109 |
| Entradas construídas / carregadas da anterior | 109.977 / 32.791 | 108.806 / 32.291 |
| Construções sobre a anterior / sem mudar palavra | 9.265 / 509 | 9.152 / 521 |
| Binds de tabela existente sem trabalho de leitura / com trabalho | 14.953 / 7.667 | 14.665 / 7.613 |
| Entradas trabalhadas nesses últimos binds | 36.560 | 36.138 |
| Entradas por posição em bytes / views feitas no bind | 36.618 / 290 | 36.230 / 293 |
| Views de buffer colocadas pelo título / caminho direto | 19.059 / 18.959 | 18.798 / 18.690 |
| Root tables enviadas / suprimidas | 2.813 / 13.577 | 2.796 / 13.442 |
| Root views enviadas / suprimidas | 9.586 / 17.557 | 9.504 / 17.365 |
| Blocos de constantes enviados / suprimidos | 16.108 / 285 | 15.956 / 284 |

**Cuidado com as unidades.** `P.byte_views` corresponde a `N::Bytes`, e não a `N::ByteViews`. A primeira mede palavras que indicam posição no heap. A segunda conta materializações depois do cache de `draw.rs:7221–7239`. A criação pelo título é outro ponto de medição (`descriptor/stage.rs:2457`). As 36.560 são tentativas de trabalho em binds de tabelas já de pé, inclusive retornos rápidos ou pendentes, sem contar o trabalho das recém-construídas (`draw.rs:6663–6711,6792–6819`). A diferença entre fills e construções não mede descarte. Draws vêm de `host.rs:14400–14405` e `draw.rs:1936–1948`. Os argumentos incluem vários estágios e compute. Os 59.926 argumentos examinados e 28.507 enviados equivalem a 7,30 e 3,47 por draw como escala, sem afirmar essa razão por chamada gráfica individual.

**Contraexemplo dentro do mesmo perfil.** Em U, blocos 163 e 168 (`A/U/play.err:3920–3929,4013–4022`), 7.265 e 7.258 draws, 111.736 e 109.631 entradas, 15.869 e 16.461 blocos de constantes enviados. O primeiro ficou 11,279 ms sem envio contra 5,999 ms no segundo, mesmo com fila gráfica menor (28,64 contra 29,77 ms). O segundo fez mais views no bind (511 contra 105). A diferença de 5,280 ms impede usar volume isolado como estimador do atraso. Par ilustrativo selecionado retrospectivamente, sem igualdade de cena ou de dependências.

## Contratos que limitam a otimização

1. **Interface do título.** `list.rs:2864–2908` identifica explicitamente a mudança de posição dos métodos por inferência de chamadas. `list/thin.rs:1657–1702` aplica o mesmo mapa ao gravador. A máscara de amostras muda transições e fades até a próxima definição do pipeline. Suprimir um setter do título por igualdade de ponteiro pode alterar o estado observável. Ver `list.rs:2077–2080` e `draw.rs:2954–2973`. A deduplicação do PSO host já ocorre depois, em `draw.rs:3887–3905`.
2. **Momento da captura.** A/B/play.err:53 confirma seis tradutores. Em `list/thin.rs:25–39,269–278,1182–1195,1357–1393,1419–1439,1590–1604`, arrays, constantes e registros RTV/DSV são copiados durante a chamada. O opcode TABLE leva cabeçalho e três u64, incluindo a nota da thread que fez o fill. Um handle igual com nova nota invalida a construção (`draw.rs:3120–3135`). A tabela persistente depende de escritas por interseção (`tablefill.rs:15–27,353–366`). Manter a ordem por lista, a leitura protegida quando devida e a distinção entre endereços e registros copiados.
3. **Duas vidas de recursos.** O gravador retém argumentos COM tipados, com último ponteiro e janela de PIN_CACHE, e transfere as referências aos chunks. A gravação mantém as referências entre chunks até terminar a tradução ou ser descartada (`list/thin.rs:213–265,303–327,592–606,661–684,1057–1059,1079–1083`). TABLE usa números, sem AddRef por entrada. Do lado host, raiz e PSO ficam deduplicados por lista, com transferência nos cortes e fechamento (`draw.rs:2870–2886,3875–3905`, `list.rs:439,535,926–932`, `host.rs:12939–12964,11515–11525`). O fim da tradução não autoriza reciclar o que a GPU ainda lê. P não mede AddRef, Release nem objetos distintos. O ensaio sintético de `01-cpu/RELATORIO.md:117` não dá uma taxa em jogo.
4. **Reenvio e espera.** `queue.rs:276–290,840–848`, `list.rs:169–182` e `draw.rs:990–1014` distinguem envio imediato, partes sob espera e devolução dos descritores dinâmicos. O próprio código alerta para reexecução sem reset depois da devolução. O retorno antecipado em 1003 antecede o aviso em 1008. A ausência desse aviso não prova ausência de reenvio. Contar por identidade e geração antes de devolver ou reaproveitar qualquer memória. Não há evidência de falha dessa natureza nas capturas.

## Hipóteses e provas discriminantes

Todos os limites abaixo são de escala. Se N eventos por quadro poupam t ns cada e a fração que encurta o caminho crítico é f, a contribuição direta idealizada é N × t × f / 1.000.000 ms. Para explicar 3,271 ms sozinho, cada caminho precisa dos valores abaixo com f = 1. Com f = 0,25 o requisito quadruplica. O modelo exclui efeitos indiretos de escalonamento. As linhas se sobrepõem.

| Caminho observado | N por quadro | ns necessários por evento | Efeito direto se poupar 5 ns e f = 1 |
|---|---:|---:|---:|
| Adições de telemetria reconstruídas, subconjunto | 180.579 | 18,1 | 0,903 ms |
| Revisita de entradas na construção | 109.977 | 29,7 | 0,550 ms |
| Trabalho em entradas de tabelas já existentes | 36.560 | 89,5 | 0,183 ms |
| Preparação de blocos de constantes, enviados ou não | 16.393 | 199,5 | 0,082 ms |
| Construções que gravam palavras em scratch | 13.272 | 246,5 | 0,066 ms |

### 1. Separar a perturbação dos contadores

O modo da captura liga o caminho `cardzones.rs:105–120` e `tablefill.rs:458–498`. Cada incremento comum chama uma função marcada fria e sem inline, atualiza TLS e, a cada 256 adições por thread, percorre os contadores e soma atomicamente os valores não nulos. Reconstrução em adições, não em valores somados, pelos pontos `tablefill.rs:76–93`, `draw.rs:2599–2668,6165–6169,6575–6583,6653–6659,6704–6711` pela expressão abaixo.

```
fills + 3 × (transient + persistent) + 3 × Carries
+ Found + Skipped + 2 × Worked
+ tabelas, views e blocos de constantes examinados (enviados e suprimidos)
≈ 180.579 incrementos/quadro, equivalentes a ~705 lotes de 256
```

Inclui inclusive somas de valor zero executadas nesses pontos. Exclui, entre outros, materializações e invalidações. Os 705 são uma escala de lotes, não uma contagem de operações atômicas. B isolado dá 178.600 e os blocos abaixo de 30 dão 194.685. **Contraexemplo** — Em release sem `LARP_CARD_TIMES` os incrementos comuns já retornam antes de TLS. Tirar o custo da medição pode apenas corrigir a estimativa do controle.

**Prova** — Em ensaio futuro, manter timestamps GPU, zonas, exportação de intervalos e diagnósticos obrigatórios de descarte e layout. Intercalar A/A e A/B mudando exclusivamente a coleta comum de `tablefill`, com mesmo binário e seleção fora do laço. Medir tempo de CPU por thread, término da última lista, início do envio, intervalos e p95/p99. Se baixar só CPU agregada, não creditar FPS. Desligar todas as zonas ao mesmo tempo confundiria as causas.

### 2. Fundir a reconstrução das pendências no laço já obrigatório

`tablefill.rs:117–169` decodifica o layout. `draw.rs:6467–6485` valida forma e contexto. Em 6507–6567 cada entrada recebe seu estado final, seja reaproveitada, seja decodificada. Em 6568, `Built::owe` (8173–8189) percorre **todas de novo** para obter quantidade, bitmap e máscara de validade. Cada construção bem-sucedida passa por isso. A fração carregada da construção anterior é 29,8%, ainda sujeita à comparação do registro de 32 bytes (`descriptor.rs:1575–1586`) quando presente. Das 9.265 construções com base anterior, só 509, cerca de 5,5%, preservam todas as palavras. A diferença `transient + persistent − CarriesInPlace` estima 13.272 gravações do caminho 6569–6571. Há outras gravações em 6323–6325 e cópias entre chunks, estas últimas só 0,273 por quadro na média. Não atribuir um GetDesc a cada gravação, pois a view já é reaproveitada em 6895–6920.

**Experimento** — Inicializar o bitmap antigo com o tamanho correto uma vez. Acumular a máscara de validade de todas as entradas e a contagem das pendências pelo estado final, inclusive antes do `continue` de 6539. Preservar `found`, a ordem de `at`, contagens por entrada e bits por índice. Conservar `owe` nas invalidações independentes e como oráculo. Não alterar os registros, as palavras escritas nem o momento das cópias. **Contraexemplo** — O laço isolado lê só cerca de 440 kB lógicos de u32 por quadro, provavelmente em parte quentes. Pressão de registradores, novos desvios e alias no laço maior podem custar mais que essa passagem. A 5 ns efetivamente poupados por entrada, fica muito aquém da meta.

**Prova** — Comparar em replay CPU os dois estados após cada construção e após a próxima leitura. Incluir layout modificado no mesmo endereço, registros nulos e iguais, índices repetidos e esparsos, limites de 64 bits, falha parcial e nova tentativa, nova geração, mudança de heap, invalidações por objeto/textura/buffer, seleção dinâmica e passagem de lista. Exigir igualdade de palavras, bitmap, contagem, máscara, ações de leitura e retenções. Cronometrar sem oráculo no caminho medido. P contém volumes, sem a sequência de registros para sustentar esse replay real.

### 3. Distinguir mudança de offset de redundância do setter

`draw.rs:3823–3931` já compartilha o contexto dos estágios, respeita heaps antes das raízes e invalida por assinatura. `Sent` distingue gráficos e compute e suprime 82,8% das tentativas de tabela e 64,7% das de views. Em constantes são só 1,7%, com envio parcial entre a primeira e a última diferença (`draw.rs:2549–2581,2599–2678`). A mesma view de scratch pode alimentar vários offsets distintos que entram em `made` e depois em `user_data` (6407–6408,4001–4044). Igualdade do handle de tabela não prova igualdade das constantes. Também pode haver primeiro uso após invalidação. A captura não separa as razões.

**Prova** — Por amostra de listas, classificar blocos em primeiro uso, assinatura invalidada, tamanho diferente, só offsets, outros campos ou misto. Contar dwords comparados e enviados e tempo de montar versus enviar. Se dominar montagem por estágio, testar um mapeamento pré-calculado de fontes para índices preservando o fallback de `user_value`, o bias, índices dinâmicos e os offsets atuais. Exigir o mesmo fluxo de parâmetros e valores por draw. Se dominar o driver ou o conjunto de fontes for pequeno, descartar. Não repetir o agrupamento de comandos BIND_RUNS já negativo em `01-cpu/RELATORIO.md:120`.

## Critério para continuar

Vincular gravação, chunk, geração da lista host, número da chamada e término da última dependência. O evento de `list/thin.rs:653–655` fornece duração, endereço, palavras e chamadas, mas um endereço reutilizado sozinho é ambíguo. Separar execução antecipada de tradução que efetivamente atrasou o envio (`list/thin.rs:825–870`). Só priorizar uma mudança com efeito acima da dispersão A/A nesse caminho e melhora dos intervalos acima de 33,333 ms, sem piorar a cauda. Manter DLSS Quality, RT, mips, resolução, shaders e FG desligado como no controle, com comparação de imagens e transições de LOD em futura validação integrada. Nenhum teste visual ou de desempenho novo foi executado.
