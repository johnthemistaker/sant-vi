# Parecer offline — LMB v0.5.0 / Next 04982b54

## Procedência e limites

Asset oficial `larp-more-better-v0.5.0-source-cbcdac2.zip`, engine `cbcdac24f1c7b9cc13223bf8b60bb12b2386053a`; SHA-256 `94ff13d9d7ea9cb737ebf043173ee4cafd1e4bc1188c0dcc95a807750ee46731`, conferido contra [release](https://github.com/larp-more-better/larp-more-better/releases/tag/v0.5.0). Fonte extraída em `lmb/source/larp-more-better-v0.5.0-source-cbcdac2/`, denominada **L** abaixo. A comparação usa exportação imutável de `04982b546388b15bc5ca16c11e41bfb490541210` em `lmb/next-04982b54/`, denominada **N**; HEAD atual da árvore de trabalho era `951a9e37`, portanto não se usou HEAD como substituto. Não foi executado código do projeto, compilado, iniciado jogo, nem alterado runtime, cache ou perfil. Análise estática; não demonstra desempenho ou correção em jogo.

## Parecer e prioridades

1. **Onda 1C, sem DXIL/PSO:** priorizar diagnóstico de memória e auditoria do descarte RR por listas/fences, além de verificar equivalência de áudio/EcoQoS. O código já contém as principais ideias; não recomendo importação de bloco ou mudança de defaults com base apenas na release.
2. **Onda 2:** investigar sanitização completa das guias RR no shader de conversão e diferenças de Wave 4/5 no tradutor, em candidatos isolados. Alteram shader/PSO e exigem testes visuais, cache segregado e validação posterior autorizada. RR acima de Balanced não está demonstrado neste Next.
3. **8 GB:** manter perfil existente e qualidade/resolução; não aplicar High End PC do LMB, projetado no próprio arquivo para GPUs de 16–32 GB. Medir pressão e composição antes de propor cortes. Nada aqui comprova ganho de FPS.

## Waves 1–5

O ZIP não fornece histórico git nem uma lista confiável que mapeie integralmente cada mudança às Waves 1, 2 e 3 desta release; não inventar esse mapeamento. O arquivo `docs/rea-cpu-handoff.md` fala de outro baseline (`super4-gpu-only`, por exemplo linha 4) e seus dados não são evidência de LMB v0.5.0. A release atribui conjuntamente à Wave 5 e PGO 51,42→53,35 FPS em 4K nativo limitado pela GPU, sem isolar o efeito e sem qualquer extrapolação ao nosso PC.

- **Wave 4 runtime:** L `crates/larp-gpu/src/w4.rs:25` e `:45` identificam memo de tabela, elisão de estágio, cache de SRV e leitura rápida; exigem `=1`, desligados por padrão. A ausência dos mesmos nomes em N não prova ausência de implementações equivalentes. Caches e invalidação precisam de auditoria antes de possível Onda 1C; risco de dados/descritores obsoletos.
- **Wave 4 shaders:** L `crates/larp-shader/src/emit/mod.rs:2332` limita as chaves NVIDIA wave32; `:1685` e `:1710` descrevem outras opções opt-in. A análise/porte de emissão pertence à Onda 2, pois muda DXIL.
- **Wave 5:** L `crates/larp-gpu/src/shadow.rs:3975` usa chave de lock shard; `allocators.rs:159` e `:173` mostram trim e limites 512/96 otimizados contra 64/24 antigos, com trade-off entre reciclagem e retenção de memória. `crates/larp-shader/src/emit/mod.rs:1729` e `:1748` descrevem otimizações de shader opt-in. Não presumir que cada mecanismo seja responsável pelo resultado anunciado; nomes homônimos de outras linhagens não comprovam autoria. Para W1–3 fica pendente histórico detalhado, não entregue por este asset.

## RAM 19–22 GB: hipótese, não diagnóstico

L `crates/larp-hle/src/modules/xmem.rs:797`–`:840` documenta seções pagefile-backed: por padrão `SEC_COMMIT` pode cobrar de uma vez seções requisitadas de 6,1 GiB; pool alias usa `SEC_RESERVE`, e existe fallback sob falha para reserva e commit progressivo. N `crates/larp-hle/src/modules/xmem.rs:731`–`:755` tem a mesma estratégia essencial. Commit é compromisso de backing, não necessariamente RAM física residente; uma reserva virtual tampouco implica commit. O limiar ou orçamento anunciado ao jogo não é uma alocação automática.

L `xmem.rs:1534`–`:1563` preenche `title_limit` a partir dos limites da consola e `title_used` com `PagefileUsage` do processo inteiro; comentário registra 27 GB em um caso frente a limite 13,5 GB. N `xmem.rs:1476`–`:1494` usa o mesmo critério. Isso pode confundir decisões de streaming do título, mas não prova causa dos 19–22 GB relatados, nem que tal número seja working set, commit privado ou uso total do sistema. L `crates/larp-gpu/src/hostmem.rs:57`–`:116` enumera pools de texturas, cópias, RT, FG, upload etc.; contagem por recursos/heap não equivale à residência WDDM.

Para atribuir origem, obter em uma futura sessão autorizada séries sincronizadas: working set e private commit do processo, commit total/limite do sistema e pagefile, orçamento/uso WDDM dedicado e compartilhado, pools de host e logs XMem, durante carregamento e mesma rota. Não somar cegamente contagens que podem incluir backing compartilhado/aliases. Comparar mesmo perfil e cenas, verificar evolução e recuperação; não reduzir o limite reportado ao título nem trocar `SEC_COMMIT` sem provar invariantes de mapeamento, pressão e correção.

## Preset, qualidade e 8 GB

L `packaging/frontier-launcher/bin/presets/launcher/High End PC.ini:1` identifica 16–32 GB; linhas 4–26 selecionam 4K, DLSS RR Balanced, FG 2x, `vram_limit = off`; linhas 45–70 e 104–120 incluem texturas e outros custos altos, VRS off e sombra direcional medium. Não é preset seguro presumido para 8 GB e não preserva automaticamente nossas escolhas. O comentário no próprio preset alerta artefatos pretos acima de Balanced, embora a release relate verificações ao vivo posteriores em Quality, Ultra Quality e DLAA: tratar comentário como possivelmente desatualizado e a afirmação da release como específica do LMB, não validação do Next.

Desligar VRS pode corrigir quadrados e aumentar custo; reduzir sombras solares para medium pode melhorar defeitos de sombra, mas reduz qualidade potencial frente a high/ultra. Mudar Balanced/Quality altera resolução interna; SR em fallback muda reconstrução visual. Nenhuma dessas alterações deve ser introduzida silenciosamente. Se faltar memória, medir primeiro; mudanças de qualidade somente como escolha explícita após comparar imagens e tempos.

## RR, guias e descarte

- **Já temos:** N `crates/larp-gpu/src/dlss.rs:1192`–`:1204` mapeia Ultra Quality 0,77 para MaxQuality 2, como L `dlss.rs:1684`–`:1694`; N explica que modo 4 foi recusado pelo NGX. N `rr.rs:117` e `:680` indicam padrão RR F, enquanto L `dlss.rs:1184`–`:1189` usa default NGX 0. Isso é diferença visual potencial, não correção a copiar sem comparação; preset SR e RR são coisas distintas.
- **Lifetime:** L `dlss.rs:1530`–`:1533` retira feature via `host::retire`, e `:1563`–`:1569` usa isso ao destruir contexto. N `dlss.rs:1351`–`:1388` substitui/retira `Arc`, enquanto `:1740` e `:1801` mantêm referência na lista; isso oferece proteção enquanto a lista vive, mas equivalência na troca/destruição exige percorrer submissão, fence de cada fila, listas ainda gravando e liberação das guias. N `rr.rs:427`–`:433` e `dlss.rs:1777`–`:1778` são pontos de revisão. Não declarar crash provado nem presumir que `Arc` sozinho seja fence. Priorizar teste de ownership sintético, sem GPU, e revisão do caminho de descarte; só introduzir espera/fence se demonstrada lacuna, para evitar bloqueio desnecessário.
- **Guias:** L `dlss.rs:2078`–`:2104` confere tamanho e cai para SR quando guia falta; release afirma sanitização. N `rr/convert.rs:87`–`:163` tem saturação e teste de finitude no sinal reativo, mas normal, roughness e albedos merecem revisão por componente, incluindo NaN/Inf e normal degenerada. A conversão é shader embutido: uma correção altera shader/PSO, portanto Onda 2. Validar guias, imagens, troca de modos e cenas, sem presumir equivalência das duas arquiteturas.
- **8 GB:** N `dlss.rs:1391`–`:1405` mantém SR junto a RR por padrão para evitar travas de recriação, mas prewarm preventivo requer orçamento >=10 GiB e folga >=2 GiB; teste `:1901` cobre orçamento de 8 GiB. Isso não significa que SR nunca coexista com RR em 8 GB. Avaliar a opção de retenção apenas com medições de VRAM e hitches, pois remover SR aumenta risco de recriação e fallback.

## Áudio, EcoQoS e PGO

L `crates/larp-hle/src/runtime.rs:194`–`:221` desabilita throttling de execução por padrão, com `LARP_DISABLE_ECOQOS=0` como opt-out; N `runtime.rs:195`–`:214` já define política de execução/timer. L `modules/audio.rs:1378`–`:1505` usa MMCSS Pro Audio e até dois workers XMA; N `modules/audio.rs:400`–`:423` já implementa prioridade e Pro Audio, e N `modules/placement.rs:698` trata prioridade do mixer. Comparar semântica, distribuição, fallback e limites de pools Opus/DSP antes de propor mudanças; não alegar equivalência completa ou correção de crackle sem teste sob carga.

L `README.md:18`–`:25` declara que executáveis publicados usam PGO e fat LTO, mas receita mostrada é sem perfil; L `Cargo.toml:70`–`:98` distingue release thin LTO de dist/znver5 fat LTO. Isto não fornece corpus `.profdata` nem valida PGO para outro hardware/carga. Candidato de build separado em Onda 1C somente com perfil representativo, compilador correspondente e comparação independente; geração de dados por gameplay depende de autorização específica. Não reutilizar dados alheios presumindo ganho ou modificar runtime/perfil ativo.

## Próximos passos concretos

1. Revisar estática e testar sinteticamente ownership RR de contexto, guias, listas em gravação e fences por fila; registrar se existe lacuna real antes de alterar código.
2. Instrumentar em candidato separado a contabilidade de commit, working set, pools e orçamentos, evitando somas duplicadas; comparar sem alterar qualidade e sem tocar cache.
3. Auditar diferenças dos pools de áudio e das chaves de Wave 4 runtime individualmente, com testes de correção e invalidação; não habilitar em lote.
4. Reservar Wave 4/5 de shaders e sanitização de guias para Onda 2. Planejar A/B de cenas fixas com p50/p95/p99, VRAM dedicada/compartilhada, RAM, e imagens; nenhuma captura ou jogo foi realizado nesta auditoria.
