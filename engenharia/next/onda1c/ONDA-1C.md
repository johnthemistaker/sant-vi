# Sant-VI Next · Onda 1C

14/12/2026 · Base anterior `04982b546388b15bc5ca16c11e41bfb490541210` · Código da 1C `ea02f1b65628728b73da058d0586321804bf81a0` · Ramo local `sant/next-wave1c`, sobre a main `7ae7e6c9`.

**Decisão técnica.** Adotar as mudanças limitadas de alocação e manutenção abaixo. Preservar o perfil e as entradas de tradução de shaders. Deixar a Onda 2 desligada. O resultado mensurável desta rodada é o custo de alocação no ensaio isolado. Não há medição da 1C em jogo, dos 1% lows, da estabilidade em missão ou da paridade visual em movimento.

## Estado da entrega

**Instalada e verificada em 14/12/2026 após o fechamento normal do jogo e do Sant Launcher.** O [executável de distribuição](release.log) passou na [pré-verificação](prepared.json). SHA-256 `5c8b0973f3c324e55ea83081198f562cda05e9b65e0b98949a8acb38445edf01`. Avisos de código não usado e do linker, sem erro. [Registro da instalação](install.log) · [comprovante dos arquivos](installed.json).

A troca afetou o executável da Next, os créditos, o manifesto do pacote e os dois catálogos do Sant Launcher. Os 200 arquivos do pacote passaram na verificação antes e depois. O executável do launcher, perfil, configurações pessoais, plano S3 e destinos de dados e saves foram preservados. A matriz de capacidades mantém campos, backends e limites. Somente a assinatura de dlssfg.rs mudou entre as fontes rastreadas. Os planos de partida do launcher e do atalho direto foram conferidos em modo seco e coincidem com o anterior, exceto pelo novo commit. O perfil observado no fechamento usa Series S, 1080p, streaming 2800 MiB, escala 0,77, DLSS K, XeFG 2×, RR e Frame Warp ligados, pedido de 60 FPS.

**Cache preservado.** O inventário anterior à partida tinha 94.505 vínculos de PSO. Durante o uso da 1B entraram seis vínculos e cinco arquivos novos, e foram modificados cinco arquivos de índice/histórico. Nenhum dos 94.505 vínculos anteriores mudou. O leitor da candidata reconheceu os 94.511 registros antes e depois da instalação. A mudança de identidade durante a partida confirmou a necessidade de validar as duas revisões anteriores.

| Medida | Imediatamente antes | Depois |
|---|---:|---:|
| Registros no manifesto | 94.511 | 94.511 |
| Arquivos de pipelines e shaders com SHA-256 | 105.875 | 105.875 |
| Arquivos alterados durante a instalação | — | 0 |

- SHA-256 do manifesto no fechamento e após a troca `416d9f77f916f2dd3c0c15736736c8a32aeac64e8e9065c13c49ed159432b4d6`.
- SHA-256 da lista ordenada de caminhos e hashes nas duas leituras `45f202e0f9e7c2434edc4d56e3ab0228c72af0e6398e8845ffdbdd8cc8950639`.
- [Backup de fechamento](backup-04982b54/fechamento-192817-684943), com os arquivos da versão anterior e cópia do manifesto já atualizado. [Leitura inicial](backup-04982b54/fechamento-192817-684943/proof-before.log) e [leitura final](backup-04982b54/fechamento-192817-684943/proof-after.log). Em eventual reversão, conferir o cache mais recente e preservar novos dados antes de restaurar qualquer índice. Não foi feita cópia integral dos blobs, que permaneceram no lugar.
- Sant Launcher com [35 testes padrão](launcher-tests.log) e [um teste de gravação e restauração em cópia isolada](launcher-isolated.log). A primeira chamada ao binário de testes retornou antes de produzir o log. A execução com espera explícita confirmou o resultado. Total de 752 testes principais aprovados, além das verificações específicas abaixo.

Não iniciei o jogo. A sessão observada antes da instalação usava a 1B e seus números não validam a 1C. Não houve publicação no GitHub ou substituição da release pública nesta etapa.

## O que entrou

| Origem e implementação na Next | Comportamento e limite |
|---|---|
| Mandy · [heaps](../src/crates/larp-gpu/src/heaps.rs) e [shadow](../src/crates/larp-gpu/src/shadow.rs) | Um bloco de 16 MiB em memória do PC, sob demanda, para espelhos mapeados de até 1 MiB, alinhados a 64 KiB. A faixa inteira é zerada. O intervalo só volta ao alocador depois da última referência COM e do trabalho submetido pendente. Exige margem de 2 GiB tanto em RAM física quanto em commit para crescer. Se não couber, retorna ao caminho individual. Não reutiliza áreas de propriedade exclusiva da GPU. |
| Mandy · seleção de heap | Descarta da busca mapas sem bytes livres suficientes ou que não conseguem vencer o melhor candidato. Preserva o desempate e a escolha do intervalo. A varredura de descritores e a escolha de heap são operações diferentes. |
| Whiskey 0.1.1 via PIVO · [limpeza de descritores](../src/crates/larp-gpu/src/descriptor/stage.rs) | Divide a visita a páginas e grupos entre quadros. Recupera saltos de frame, evita duas reservas do mesmo ciclo e revalida uso e chave sob o lock antes de liberar. Não altera o número de slots ou o layout do shader. |
| PIVO · [antecipação de texturas](../src/crates/larp-gpu/src/mips.rs) | Para orçamento DXGI positivo abaixo de 10 GiB, passa de 512 criações especulativas não drenadas para 192 perto do alvo e 32 ao alcançá-lo. O pedido efetivo continua pelo caminho normal. Não reduz o mip pedido, a resolução ou o orçamento configurado. Verificar em jogo se a menor antecipação aumenta o atraso até a nitidez final. |
| Whiskey 0.5.0 · [devolução de memória](../src/crates/larp-gpu/src/heaps.rs) | Generaliza o descarte fora da trava para heaps vazios de upload, leitura de volta e memória compartilhada. Uma thread abaixo da prioridade normal recebe um heap somente quando está livre, sem fila de lotes. Sob pressão, falha ou ocupação, a devolução é síncrona. Contabilidade após o descarte real. Não delega heaps DEFAULT, tiles ou espelhos. |
| Whiskey · [pares ociosos do DLSS-G](../src/crates/larp-gpu/src/dlssfg.rs) | Reduz gradualmente a retenção sob pressão local em orçamento apertado. Só retira um par sem referência externa por chamada, preservando quatro pares se já alocados. Não troca multiplicador nem substitui XeFG. O perfil pessoal usa XeFG, portanto não atribuir benefício direto de DLSS-G a essa configuração. |
| LMB · [manutenção do cache do driver](../src/crates/larp-gpu/src/drivercache.rs) | O worker de manutenção cede enquanto há compilação ativa. Processa trechos de 8 MiB e revalida o mapeamento após esperar. Sem limpar o cache do driver ou alterar o limite de memória do Windows. |
| Mandy · [esperas de PSO](../src/crates/larp-gpu/src/pipeline/make.rs) | Em espera realmente bloqueante durante jogo, permite prioridade normal temporária ao compilador responsável dentro dos dois primeiros workers estáveis, limitado pela configuração. Respeita o ajuste explícito. Não libera o desenho sem pipeline, não cria variantes especulativas nem altera a qualidade. |
| Next · [contrato do índice](../src/crates/larp-gpu/src/pipeline/manifest.rs) | O leitor local valida as identidades BLAKE3 de bff2f560 e 04982b54, porque a 1B pode deixar o índice anterior intacto ou regravá-lo no encerramento. O identificador de escrita é da nova build. A compatibilidade permanece condicionada ao perfil validado, módulos, tradutor, shaders substitutos e samplers. A verificação individual dos blobs continua independente. |

## Evidência e limites

- [Suíte final](suite-contract.log) com 716 testes aprovados, zero falhas e 42 ignorados na execução padrão. Aplicação 15, formatos 41, GPU 547 e HLE 113. A retomada preservou o log interrompido e executou a suíte com a verificação das duas identidades. [Contrato do manifesto](proof-initial.log) reconheceu as 94.505 entradas. No teste em memória, aceitou os dois cabeçalhos conhecidos e rejeitou a mutação, a mudança de tradução e a de shaders substitutos.
- [RT indexado, replay de referências e mesh](mesh-0.log) mais [01](mesh-1.log), [10](mesh-2.log) e [11](mesh-3.log) completaram seis execuções adicionais. As combinações de mesh foram exercitadas só nos testes. Não alteram o perfil de jogo.
- [RTX 5060 Ti](rtx.log) e [WARP](warp.log) verificaram 2.048 reutilizações em um bloco, impedimento de reuso com referência ativa e zeragem das faixas. Para 512 alocações alternadas, mediana de cinco séries em hardware de **180,119 ms no caminho individual e 4,795 ms no agrupado**. Esse ensaio é de criação, mapeamento e descarte de recursos, sem custo de uma cena ou submissões de jogo concorrentes. Não converter a razão em FPS. O pool pode reter até 16 MiB de memória de host e só é útil quando há reutilização suficiente.
- [Backup inicial](backup-04982b54/index.json) verificado por SHA-256, com executável anterior, NOTICE, build, perfil, catálogo, capacidades e Sant Launcher. O manifesto anterior tem cópia separada. [Inventário inicial](inventory-before.json) e [metadados](cache-before.json) registram 79.763 blobs e 26.100 shaders. A lista de SHA-256 cobre 105.870 arquivos, incluindo os demais índices. Os arquivos privados não foram adicionados ao commit.
- O teste de gameplay deve comparar a mesma rota, cena, câmera e cache, com sessões de missão e primeira visita separadas. Medir FPS base e gerado, 1% lows, p95/p99, travadas, orçamento DXGI local/compartilhado, RAM residente, commit, alocações de fallback e tempo de chegada dos mips. A estabilidade de RT, transparências, cabelo e sombras requer comparação visual.

## Auditorias e exclusões

### LMB

[Análise completa](LMB.md) da fonte v0.5.0 `cbcdac24`. O benchmark informado era da 0.4.1. O pacote de fontes não estabelece uma correspondência completa entre cada alteração e as Waves 1–3. Algumas opções de tabela e leitura rápida da Wave 4 estão desligadas por padrão. O preset High End PC da versão auditada usa 4K, RR Balanced, geração 2×, sombra solar média e limite de VRAM desligado. Não foi usado como configuração da Next e não há evidência de que o benchmark tenha empregado esse preset.

**Os 19–22 GB de RAM não têm causa única demonstrada.** As seções de XMem podem comprometer cerca de 6,1 GiB em uma solicitação, mecanismo também existente na Next. A contabilidade do processo inclui outras alocações. Pools maiores, páginas fixadas, caches e retenção de recursos podem somar pressão. Commit, working set, memória compartilhada da GPU e RAM total da máquina não são intercambiáveis. Seria preciso observar essas séries sincronizadas na mesma rota da versão medida. Não importamos os limites maiores, a reserva de páginas grandes ou qualquer alteração de orçamento que dependa dessa hipótese.

EcoQoS, prioridade de áudio e Pro Audio já têm equivalentes. Não aplicar outra política de afinidade, prioridade global ou novos pools Opus/DSP sem demonstrar lacuna. A Next já preserva referências de RR em listas e trata o preset 0,77. A equivalência da liberação da feature com trabalho em voo permanece pendente. A sanitização das guias exige teste separado. Nenhuma correção de RR acima de Balanced é reivindicada aqui.

### Whiskey e PIVO

[Análise das duas linhagens](WHISKEY.md). PIVO v0.1.7 `23240f26` e LNX-xsp permitem estudar a descendência da Whiskey 0.1.1. O espelho original localizado só contém documentação e licença. A Whiskey v0.5.0 de thelucyyferr, `cded6ecd`, tem implementação própria. A antecipação já existia na Next. Não há base para atribuir 42–52 FPS no trânsito a um mecanismo isolado. Separar preset, FG, RT, cache, trajeto e hardware. Não copiar reduções de sombra ou alcance do mundo de perfis derivados.

- [Teste diferencial BCPack](fast-bcpack/result3.log) e [tempos](fast-bcpack/result2.log). O decoder externo foi 1,66–2,40× mais rápido no ensaio sintético. Nos 545 casos aceitos por ambos não houve diferença de bytes, mas a Next recusou 127 entradas do corpus externo e o externo recusou 672 do corpus da Next. Manter o decoder AVX2 atual e o contrato de DirectStorage. O ganho não justifica forçar uma identidade de cache incompatível.
- Não ativar dois workers extras de DirectStorage, retenção ampla de PSO, novas variantes quad, limpeza de render targets sem reprodução do defeito, troca integral da fila de FG ou redução do pager para evitar spill. Não há demonstração de paridade e benefício nas condições da máquina.

### Mandy

[Análise da v2.0.4](MANDY.md), `109ab026`. Das sete medidas da 2.0.3, a Next já tem alternativas para pesquisa de intervalos, cache de metadados, residência assíncrona, histórico de descritores, sincronização dos leitores e alias em tiles. O novo pool pequeno se restringe a espelhos de CPU, com limite mais estreito. Os tempos de 570 para 15 ms e 39 para 11 ms relatados em outra implementação não foram reproduzidos como métricas da Next. Não ativar o ajuste automático que pode encolher a qualidade do streaming nem permitir omissão de draw quando o PSO ainda não está pronto.

## Onda 2 · somente avaliação

| Prioridade | Candidato | Condição para prosseguir |
|---|---|---|
| Alta | Promoted Bindings da Vodka 0.7.2/0.7.3, tabela de tuning e alterações de emissão DXIL da LMB | Validar ABI host–shader, assinaturas raiz e equidade de recursos por variante. Cache isolado. |
| Alta | Guias de RR da LMB, vida útil em resize e troca de modo | Separar conversão de guias e retenção até a última fence. Avaliar modos acima de Balanced sem trocar a resolução interna silenciosamente. |
| Alta | Sombras Blackwell, sun-tile NVIDIA do PIVO, classificação Clancy e fog_tile_bounds | Comparar fontes já especializadas na Next, leitura de buffers, geometria e imagem. Não forçar sombra média. |
| Média | Wave32 de partículas, Opacity Micromaps e alterações de shaders/CBV da Mandy | Validar transparências, custo de build, ocupação, VRAM, fallback e correspondência visual. |
| Média | Alteração de slots/ABI, quad prewarm, retenção de PSOs e mudanças de Streamline | Medir falta de slots, primeiro uso, referências em voo e orçamento. Nem toda alteração exige nova tradução. Separar as que mudam a identidade de PSO. |
| Separada | PGO e especializações do host | Exigir perfil representativo, medir em binário isolado e verificar compatibilidade do índice. PGO por si só muda o executável e não implica necessariamente nova emissão DXIL. |

Nenhuma mudança da Onda 2 foi habilitada. Consolidar somente alterações aprovadas numa futura geração de cache, após decisão explícita. [Auditoria cruzada de risco](IMPACTO.md) e [referência da Onda 1B](../onda1b/ONDA-1B.md). Os pareceres descrevem o momento da inspeção e suas hipóteses. O escopo efetivamente incorporado está na tabela inicial.
