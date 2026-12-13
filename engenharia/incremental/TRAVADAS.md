# Travadas · recontagem independente da média urbana

13/12/2026 · [47 intervalos e linhas de origem](pausas.csv) · [Média urbana](DECISAO.md) · [Handoff](HANDOFF.md)

**Resultado.** A espera longa de entrada e a pausa repetida cerca de 12 s depois da criação do DLSS precisam de diagnósticos distintos. A primeira, nas duas timelines históricas, inclui mais de um segundo de espera pela conclusão de listas. Na segunda, a própria thread que envia participa longamente da tradução. A duração inclui tempo fora da CPU e chamadas internas ainda sem identificação. A captura urbana não deve dar origem a uma conclusão sobre PSOs de primeira visita.

## Recontagem nas seis passagens de 08e3148

Reabri os intervalos absolutos de Present e os eventos de captura da caixa, palmeiras e NW3. Para cada intervalo >100 ms até NW3, separei o que atravessa a criação de DLSS. Confrontei os demais com a união das esperas terminadas em S3 wait, de wait_us ≥2.000, e separadamente com a união da mensagem antiga de ≥50 ms. São dois registros da mesma espera longa. Não os somei. A coluna sens de pausas.csv indica interseção com deslocamentos −5, −1, 0, +1 e +5 ms. Os cinco testes mantêm as contagens. As colunas line_raw, line_hitch e lines2 apontam para o play.err da sessão correspondente em [resultados](../fluxo/resultados).

| Recorte | >100 ms | Com PSO ≥50 ms | Com PSO ≥2 ms | Interseção PSO ≥2 ms |
|---|---:|---:|---:|---:|
| Intervalo de entrada no 3D | 6 | 0 | 0 | 0 |
| Depois da entrada até a caixa | 21 | 1 | 1 | 61,357 ms |
| Caixa até NW3 | 2 | 1 | 1 | 90,554 ms |
| Pós-entrada completo | **23** | **2** | **2** | **151,911 ms de 4.308,506 ms** |

O resultado de 2 em 23 permanece, com cobertura maior dentro de uma pausa. Em B ida, linha 1159, a62d840ad4 cobre 61,357 de 100,323 ms. Em D volta, linhas 1291, 1292, 1296 e 1297, 6dab0c38d2 e 5de46d068c cobrem 90,554 dos 106,091 ms. O limiar anterior mostrava 70 ms. O contador agregado pso_wait_ms chega a 137,8 ms por incluir esperas concorrentes. Não é duração de parede. As demais 21 pausas não têm espera ≥2 ms registrada que as cruze. Não se excluem custos menores, indiretos ou bloqueios no driver fora de [wait_for](../fluxo/src/crates/larp-gpu/src/pipeline/make.rs:979).

## Dois momentos repetidos

| Sessão | Entrada / thin em ms | Fim da outra pausa após DLSS | Pausa / thin em ms | Linhas de hitch |
|---|---:|---:|---:|---:|
| W rejeitada 142854 | 1.937,590 / 1.495,3 | 12,212 s | 422,332 / 376,3 | 23376 / 25757 |
| W rejeitada 143616 | 1.749,023 / 1.300,4 | 12,059 s | 420,762 / 372,4 | 12006 / 14383 |
| W válida 144202 | 1.690,190 / 1.337,2 | 12,030 s | 316,786 / 290,6 | 8516 / 10904 |
| B ida | 1.702,457 / 1.322,0 | 12,072 s | 286,310 / 239,4 | 790 / 835 |
| D ida | 1.732,160 / 1.547,8 | 11,934 s | 284,551 / 241,9 | 740 / 785 |
| F ida | 1.826,317 / fora da sonda | 12,172 s | 310,688 / fora da sonda | 780 / 827 |
| F volta | 1.726,544 / fora da sonda | 12,104 s | 321,645 / fora da sonda | 775 / 833 |
| D volta | 1.682,875 / 1.488,5 | 12,036 s | 310,520 / 277,7 | 796 / 855 |
| B volta | 1.740,033 / 1.313,8 | 12,032 s | 322,671 / 276,2 | 805 / 849 |

As duas W rejeitadas só informam recorrência de sintomas. Em todos esses episódios gpu_wait_ms e pso_wait_ms imprimem 0,0. Isso não mede toda espera no driver nem o custo gráfico. O [contador de thin](../fluxo/src/crates/larp-gpu/src/list/thin.rs:874) envolve front.close, promoção, tradução na própria thread, espera, montagem e retornos. O [caminho F](../fluxo/src/crates/larp-gpu/src/list/thin/flow.rs:61) mede a junção em outro lugar. O zero de thin em F não prova que o trabalho desapareceu. A pausa permaneceu. A manutenção do cache do driver não coincide de forma estável com o evento de 12 s, inclusive em Rua. Não há justificativa para alterá-la por correlação.

## Decomposição observável nos traces de ee54fe9

Usei os anchors de [Rua](../../fase3-20261212/evidence/s3-rua-linked.json) e [Diagnóstico](../../fase3-20261212/evidence/s3-diag-linked.json) para alinhar os intervalos brutos aos clocks da respectiva sessão. Estas são réplicas históricas do padrão. Não há sonda detalhada no W. Eventos com o mesmo nome em camadas diferentes têm significados distintos.

| Sessão e episódio | Intervalo ms | União thin | Dentro de thin_pending | União de thin_wait estreito | União de close host |
|---|---:|---:|---:|---:|---:|
| Rua, entrada | 1.880,832 | 1.479,553 | 1.479,428 | 1.167,970 | 0,764 |
| Diagnóstico, entrada | 1.921,486 | 1.418,896 | 1.418,775 | 1.368,386 | 0,859 |
| Rua, segunda pausa | 388,346 | 354,496 | 354,388 | 19,191 | 0,374 |
| Diagnóstico, segunda pausa | 372,351 | 343,471 | 343,364 | 36,316 | 0,468 |

Resultados em ms de parede, sobrepostos. close mede prepare_close do host em todas as threads. A preparação da frente do título não é medida individualmente. O trecho antes de thin_pending limita o custo do fechamento efetuado dentro da chamada, mas não inclui um Close do jogo anterior. O evento de timeline thin_wait mede a tentativa de aguardar uma gravação já em curso, diferente do agregado thin_wait_ms.

- [Rua](../01-cpu/temp/s3-rua/timeline.tsv), entrada, frame 3215, call 16092, linha 401803. Nos 1.149,969 ms de thin, 5 µs até entrar na junção, 1.134,442 ms em espera estreita e 10,231 ms em tradução na própria thread. Workers do lote ocupam 1.149,644 ms sobrepostos. Há também 287,211 ms de tradução local em 16098, quase toda em um trecho de três operações. Em [Diagnóstico](../01-cpu/temp/s3-diag/timeline.tsv), 8872, linha 224936, a espera estreita foi de 1.083,084 ms.
- Rua, segunda pausa, frame 3473, call 19726, linha 834969. Em 334,982 ms, apenas 9 µs antes da junção. Os 33 históricos têm encerramento identificado. A própria thread ficou 334,913 ms dentro de translate, com zero no evento de espera estreita dessa chamada. Outros workers abrangem 325,405 ms simultâneos. Diagnóstico, 12546, linha 655652, reproduz o padrão com 306,860 ms de tradução local e zero de espera estreita.
- Atribuição por thin_back, geração delimitada pelo último thin_chunk fechado, ID de thread e interseção temporal com thin. O tempo em translate inclui tudo que os comandos invocam, inclusive desescalonamento. A simultaneidade de vários lotes longos é compatível com um bloqueio compartilhado, execução concorrente ou trabalho do driver. Faltam intervalos de CPU efetivamente executada, pilhas e marca de operação interna. O alvo é identificar o trabalho caro dentro dos lotes e o que libera sua conclusão, antes de mexer na política da junção.

## Primeira visita

As seis passagens usaram uma imagem já aquecida. Não extrapolar o resultado 2/23 para uma área inédita. Para a validação em rota separada, registrar a chave exata, base ou quad, primeiro uso, começo e fim da criação, prontidão do objeto, descarte e consumo. Exigir objeto vivo antes da demanda. Comparar, com cópias privadas idênticas, tempo de abertura, acesso ao mundo, travessia e total até o último marco. Uma redução durante a rota que reapareça em carregamento ou exceda o orçamento não atende ao objetivo. Não apagar caches nem produzir uma imagem artificialmente fria.
