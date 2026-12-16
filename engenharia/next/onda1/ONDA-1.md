# Sant-VI Next · Onda 1 e decisão da Onda 2

**Controle** `bff2f56059ff8acf1b2131ad4d9c686aecc11186`. **Candidata** `a0708eb9bfcf5a94a4da9c4281ebc73a75348f2b` em `sant/next-wave1`. Alvo de 8 GB, Ryzen 5 8400F e RTX 5060 Ti. A instalação atende ao Vereda e ao pacote Next independente. O jogo usa apenas C:. O código, o backup e a auditoria ficam em S:.

## Escopo e qualidade da evidência

- [Vodka](https://github.com/skuza-oss/vodka/compare/v0.6.1...v0.7.3). Git local confirmou v0.6.1 `a3afc7a9`, 0.6.2 `bc10254c`, 0.6.3 `b4193766`, 0.7.0 `ad61e457`, 0.7.1 `0585b408`, 0.7.2 `eeb86aee` (integra `60e4ffd2`) e 0.7.3 `8ae22b02`. A diferença tem 101 commits desde 0.6.1 e 86 desde 0.6.2. Foram 282 arquivos diferentes em crates e shaders. A seleção foi por mecanismo e dependência, com leitura direta das implementações prioritárias. A revisão não cobriu linha por linha os 98 mil acréscimos.
- [Clancy](https://github.com/ka1qux/clancy-larp/compare/v1.8.6...12728795). A tag 1.8.6 aponta a `694b91f3`. Os nove commits até `12728795` não alteram crates ou shaders. Foram revistos também os consertos de 1.8.3 e anteriores, a ordem de filas, as medições e os requisitos de OMM.
- [SHADDER](https://github.com/shadder6/SHADDER/commit/e138276c). Motor de `02ce6d8e`, sem diferença em crates e shaders até `e138276c`. Parte das mudanças anunciadas em commits históricos não permanece na v10 ou já existe na Next. O relato de 29,4 FPS e pico de 44 ms em 40 minutos carece de intervalos brutos, rota, cobertura de PSO, base versus FG e critérios de exclusão. Um pico declarado de 7,2 GB não demonstra residência integral em 6 GB. Nenhum binário desses forks foi executado.
- As notas independentes [Vodka](VODKA.md), [Clancy](CLANCY.md), [SHADDER](SHADDER.md) e [impacto](IMPACTO.md) são insumos anteriores à integração. A tabela abaixo prevalece sobre as propostas desses pareceres.

**CPU preparing.** Os dois runtimes somam tempos de preparação de submissões por quadro, com desconto de esperas já contabilizadas. Não medem todo o trabalho das threads nem traduzem diretamente tempo recuperável. A Next inclui o dreno antecipado de cópias nessa janela. Na execução das 14h28 com a versão anterior, os blocos com 2–6 mil desenhos/quadro tiveram mediana de 6,2 ms e os de 6–10 mil, 11,1 ms. A diferença alegada entre forks não está isolada. A Next tem suporte a fila compute, mas o estado efetivo depende de opções e título. O tipo DIRECT no Clancy não demonstra execução assíncrona nem sua ausência.

**VRAM.** Três sessões da base `bff2f560` em Series S, às 13h16, 14h28 e 17h34, registraram 400, 96 e 109 amostras de orçamento com contagem de compactação, respectivamente. Nenhuma dessas leituras superou o orçamento. Folgas mínimas de 450, 389 e 469 MB. As amostras incluem cenas, menus e jogo. O ganho causal da base e o ganho incremental da Onda 1 continuam sem A/B. A compilação em prioridade ociosa coincidiu com parte da última sessão, portanto ela não vale como controle de FPS.

## Decisões da Onda 1

| Origem | Integração | Benefício visado e limite |
|---|---|---|
| Vodka 0.7.2/3 | `host.rs` aloca constantes Bind em 256 KiB ou 1 MiB, devolve depois do fim de uso em clear ou drop, limita ociosos a 32 MiB. Scratch de upload limitado a 64 MiB. | Menos retenção por lista. As reservas ativas ficam fora do teto. Os 600 MiB citados em outra configuração não são estimativa local. |
| Vodka 0.7.3 | `list/thin.rs` tira criação e busca da lista interna da trava do produtor. Guarda até 48 listas por tipo. | Reduz bloqueio e memória retida. Medir criação extra em picos. Preserva a publicação de conclusão da Next. |
| Vodka / Whiskey | `barriers.rs` une apenas retângulos adjacentes de transições finais equivalentes. `host.rs` emite transição e UAV na mesma chamada de cópia. | Preserva contagem por subrecurso, não atravessa descartes, split, índices planos ou lacunas. A ordenação UAV da Next continua global. |
| Clancy 0149d095, df5c08d2, f903b8d7 | Espera de cópias antes de alterar mappings de geometria e sinal após desmapear blocos ociosos. Mantém recursos e twins de barreiras vivos. Faixas de mips, fatias e planos verificadas. | Correção de corrida e de vida útil. Pode acrescentar espera legítima de fila. |
| Clancy 4434c3fc, da609f05, 8ae3a244 | Solta descritores da geração encerrada fora da trava da tabela, reembolsa uploads cancelados e pula classes de alocação pequenas demais. | Menos retenção e varreduras. Mantém referências em voo e a política de blocos da base. |
| Clancy 04766f2a, cfb21b3f, 50eb1f7a, parte de 05231d08 e Vodka #2282 | Publicação da cópia após registro, proteção de interseções da arena, identidade da peça durante leitura, retry de buffer nulo e varredura dos índices RT além de 4096 registros. | Evita leitura obsoleta e cópia subdimensionada. Pior caso de aproximadamente 2 MiB de registros. Sem cortar geometria ou draws. |
| Clancy e implementação local | `shadow.rs` usa máscara de transições por vetor AVX2 com cauda escalar. `host.rs` contabiliza o tempo de um lote paralelo uma vez e remove a subtração concorrente dos tempos. | Menos leituras repetidas. Mudanças no subcontador de cópia podem refletir correção de medição. |
| Vodka 0.6.2–0.7.3 e implementação local | Leituras de mips com trava compartilhada e contador de telemetria atômico. Reutilização em RAM de zlib recorrente, conferindo bytes comprimidos e capacidade. | Até 128 MiB de conteúdo retido mais metadados e referências em voo. Admissão na segunda ocorrência. Evita hash quando a compressão é baixa. Não mexe no BCPack persistente. |
| Vodka 0.7.0+ | Reset de guias, câmera e G-buffer em RR, preservando entradas do quadro atual. | Evita dados de uma cena anterior. Não altera preset ou política de qualidade. |
| Next | `manifest.rs` reconhece o hash exato do executável anterior sob o contrato validado. | Identidade de escrita nova, com validação existente do driver, blobs, samplers e tradutor. |

Commits locais `d0a384aa`, `c6bea34d`, `98cd53e9` e `a0708eb9`. O último corrige um resultado negativo da bancada zlib. Sem publicação remota.

## O que não entrou

- Qualidade e mundo. Excluídos mip-limit adaptativo, redução de detalhes e distância, Reduced RT, cortes de tráfego e pedestres, PSO com espera que omite draws, filtros de crominância e sharpening forçado. Mantidos cache S3, espera síncrona de variantes, RT_INDEXED e perfis de imagem. Nenhum parâmetro de qualidade foi reduzido para medir.
- Duplicatas. FastMap, reciclagem limitada de Built, cache de 32 cópias, RwLock em RT, BCPack AVX2, agrupamento de barreiras da Next, antecipação de uploads e manutenção de heaps já têm equivalentes. O limite de 85% e BindFast históricos não foram transplantados com base no nome.
- Candidatos de runtime que ainda exigem prova independente. Escritas diretas em GPU_UPLOAD, prioridade de gravação/XMA, pacing por demanda, empréstimo de streaming, compactação em worker, alias placed versus tiled, mudança de recuperação de FG e redução adicional do escopo de barreiras dependem da vida útil e de medições de fila. Escrita direta já existe desligada. Não ligar sem verificação específica de sobreposição, RAM, áudio e cauda. Preservados Latewarp, XeFG e o protocolo próprio de recuperação. As mudanças amplas de preenchimento de root views ausentes, indiretos e inicialização placed não foram aplicadas em bloco.

## Testes e limites

- Suítes padrão completas das duas bibliotecas alteradas. GPU 536 aprovados e 36 ignorados. HLE 112 aprovados e 2 ignorados. Nenhuma falha. Executei separadamente o teste privado do manifesto, os leitores de RT indexado, o replay de retenção de uploads e quatro combinações de especialização mesh. Casos que requerem dispositivo, controle, sessão ou fixture especial não equivalem a validação de gameplay.
- WARP por software com o novo D3D12MA. 120 etapas de alocação a 32 MiB reproduziram o log da base, com 1920 MiB de pico e zero bytes vivos ao fim. Isso testa a equivalência de alocação, sem medir VRAM física na RTX.
- Comparação de bytes na CPU. A primeira portagem AVX2 perdeu para a escalar em padrões alternados. A revisão por máscara venceu nas dez combinações da execução registrada em [bench2.log](bench2.log). Testes de cauda, alinhamento, padrões e fuzz contra a escalar. Os tempos absolutos sob carga são ruidosos.
- [Zlib](zlib2.log), destino de 256 KiB e acerto quente. Blocos repetidos de 16,75 para 5,76 µs, mistos de 274,94 para 26,76 µs. Quase incompressíveis ficaram em 6,98 e 6,97 µs após contornar o cache. A taxa de repetição em jogo é desconhecida. Os testes comparam bytes e cauda, incluindo erro truncado e colisão simulada.
- Sem nova partida, sem alteração de perfil NVIDIA, sem crédito de FPS, p99 ou MB ganhos em cidade. Validar com rota urbana comparável, mesmos ajustes, cache inicial equivalente, FG fora do FPS base e ordem alternada. Comparar p95/p99, intervalos acima de 33,3/50/100/500 ms, draws omitidos, erros de dispositivo e orçamento antes de promover uma conclusão de desempenho.

## Onda 2 · decisão recomendada

**Preservar o cache pessoal e experimentar em cópia isolada.** Os dados não permitem prometer redução em ms, FPS ou VRAM para cada candidato. A 25 FPS, economizar 1 ms realmente crítico renderia cerca de 0,64 FPS e 3 ms renderiam 2,03 FPS. São cenários de sensibilidade, sem somar trabalho simultâneo.

| Mudança | Custo e prioridade |
|---|---|
| Promoted bindings 60e4ffd2 + correções 8ae22b02 e eeb86aee | Maior interesse para o custo recorrente de descritores. Requer contrato conjunto de tradutor, sidecars, root signatures, bindings, preenchimento de cauda, tiles e PSOs. Medir economia líquida contra custo adicional de cópias e Bind. |
| Sombras 191ecaed66eea3b1 | O HLSL passa de 6548 a 1648 linhas com grupo de 256. A própria fonte admite diferenças de arredondamento no filtro. Validar por imagem, inclusive bordas e movimento, antes de aceitar. Contagem de linhas não mede tempo de GPU. |
| Wave32 de partículas e barreiras divergentes | Onda de correção e regularidade. A especialização mesh_wave32 de 799fc73a, os passes de bits e o recuo para água de bafb5076 têm outro escopo. Manter oráculos e testar partículas, transparência e água em movimento. |
| OMM | Clancy altera flags e chave de PSO, depende de suporte real do dispositivo e Agility e pode exigir DXIL novo. Excluir aproximação de dois estados. Exigir paridade de opacidade e memória de construção antes de ativar, especialmente em 8 GB. |

É possível agrupar as mudanças aprovadas em uma única geração final de cache depois de congelar o contrato. Experimentar combinações exige índices separados e pode demandar compilações intermediárias. Não há garantia de que todas as entradas antigas precisariam recompilar ou de que uma só passada cobriria rotas inéditas. OMM deve ficar isolado até demonstrar benefício. Nenhuma mudança da Onda 2 foi ativada.
