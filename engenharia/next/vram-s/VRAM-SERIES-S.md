# Sant-VI Next · memória no perfil Series S

Revisão local `bff2f56059ff8acf1b2131ad4d9c686aecc11186` em `sant/next-vram-s`, sobre `47863b3350f286f562f26d5939e26cf5e8749d3d`. O pacote Next compartilha o runtime entre perfis. As opções de imagem e o perfil escolhido pelo jogador foram mantidos.

## Partidas anteriores à mudança

O relógio local identifica as seis passagens do Vereda como madrugada de 14/12, depois da noite de 13/12. A seleção confere a linha console do título. As quatro sessões standalone de 13/12 identificam Series X. As seis do Series S terminaram com código 0. Todas as leituras de memória entram, incluindo carga e menus. A frequência é aproximadamente uma por 10 segundos e pode variar. As porcentagens contam amostras, não quadros nem duração exata do estouro. Valores em MB conforme o log. O orçamento DXGI é variável e pode ficar abaixo dos 8 GB nominais.

| Início | Render → saída | Geração | Acima do orçamento | Uso / orçamento no pior saldo | Excesso ou folga |
|---|---|---|---:|---:|---:|
| 00h46 | 1280×720 → 1080p | DLSS-G | 0/29 | 6538 / 6997 | 459 livres |
| 01h01 | 1280×720 → 1080p | XeFG | 0/52 | 6637 / 7038 | 401 livres |
| 01h12 | 2224×1248 → 2160p | XeFG | 7/14 | 8347 / 7041 | 1306 acima |
| 01h15 | 1488×832 → 1440p | XeFG | 0/38 | 6964 / 6973 | 9 livres |
| 01h25 | 1280×720 → 1080p | XeFG | 189/420 | 7923 / 7030 | 893 acima |
| 02h36 | 1472×832 → 1080p | XeFG | 161/438 | 7635 / 7021 | 614 acima |

Nas duas partidas longas, entre as amostras acima do orçamento, as medianas de excesso foram 264 e 127 MB. Espaço livre dentro dos heaps foi 715 e 694 MB, incluindo 474 e 487 MB dentro dos pools de texturas. A mediana da cache de mips inativos foi zero nas duas. Limpar mais itens inativos teria retorno limitado. Nenhuma movimentação de compactação foi registrada. Os componentes externos aos pools somaram medianas de 1736 e 1867 MB, incluindo driver, pipelines, upscaler e apresentação. Não é possível classificar esse total como desperdício.

No pior saldo de 01h25, 1573 MB de texturas de streaming, 984 de geometria, 887 de objetos de textura, 768 de cópias, 323 de RT e 815 livres em heaps, dos quais 410 em texturas. Às 02h36, o pior saldo incluiu 1469 de streaming, 1044 de geometria, 959 de objetos, 767 de cópias, 289 de RT e 469 livres em heaps, dos quais 338 em texturas. Em 20 amostras das duas sessões longas, até o total livre teórico era inferior ao excesso. O espaço livre inclui lacunas que podem permanecer presas por recursos em uso. A redução de 893 MB de pico não é garantida.

## Implementação

- `heaps.rs` e `pieces.rs` isolam o mapeamento físico da geometria em heaps de 8 MiB com unidades de 1 MiB, antes 4 MiB em heaps de uso misto. O padrão novo vale para adaptadores com memória dedicada conhecida abaixo de 10 GiB. Os endereços reservados, o conteúdo dos buffers, o tempo de proteção dos blocos e as dependências de fila foram mantidos. Heaps ociosos podem voltar ao SO sob pressão depois de cinco segundos, um por varredura. O custo a observar é o aumento de mapeamentos e de esperas da fila de cópia.
- O teto de bloco configurado para o alocador de texturas passou de 64 para 32 MiB. `mips.rs` recebeu o modo `pressure` para a compactação que estava desligada. Só opera acima do alvo de memória e com folga fragmentada suficiente. Tenta um heap com no máximo 50% de ocupação a cada oito quadros, sob tentativa de trava sem espera. Limita a cópia a 8 MiB e 24 vínculos. A limpeza de entradas inativas do heap escolhido precede essa etapa. Exige que os recursos elegíveis cubram a ocupação e que todos os destinos caibam em heaps existentes antes de publicar as trocas. Aposentadoria, cópias e visibilidade seguem as regras do runtime. O driver pode conservar um heap vazio ou voltar a ocupá-lo.
- `pipeline/manifest.rs` reconhece o índice do executável predecessor verificado. Preserva validação dos campos de tradução, shaders, samplers e DLLs e grava com a identidade nova. DXIL, chaves dos blobs, root signatures, shaders, streaming do título, LOD, mips exibidos, RR, FG e resolução ficaram fora do diff. A troca do perfil de memória não exige apagar cache.

## Validação e limites

- 240 testes passaram, 9 ignorados na seleção ampliada. O teste privado do índice rodou separadamente e reconheceu as 94.473 entradas. Inventário anterior de 79.733 arquivos de blobs e 26.084 arquivos de shaders. Entradas e arquivos têm contagens diferentes pois chaves podem compartilhar o mesmo blob.
- Bancada D3D12 WARP, por software, usando o shim D3D12MA local. Cinco pares, 120 etapas por execução, 320 inserções por etapa com expiração variável. Os bytes vivos coincidiram em cada par e voltaram a zero. Na mediana das diferenças pareadas, a política reduziu em 15,33 MiB a média reservada, em 37,53 MiB o p95 de folga interna e em 16 MiB o pico reservado. O pico ficou igual em dois pares. A primeira medição avulsa de 75 MiB de redução da folga p95 variou ao repetir. Usar a série de cinco pares.
- A bancada reproduz a política de reserva com recursos sintéticos sem dados de imagem. Não executa o caminho de leitura dos handles do título, filas de cópia reais ou renderização na RTX. A geometria passou por testes de cobertura de intervalos, mas o custo de mapeamento e a economia física dependem da distribuição em jogo. A confirmação final exige medições após a instalação. Nenhum ganho de FPS ou eliminação de estouros é atribuído a essa bancada.
- Na próxima partida, verificar bytes livres e vivos por pool, movimentações e recusas de compactação, uso versus orçamento, cópias e travadas, isolando carga, resolução e tempo em cidade. Reavaliar se houver cintilação, textura ausente, mapeamento recusado, falha de dispositivo ou piora da cauda. Para isolar, `LARP_GEOMETRY_CHUNK_MB=4` restaura a granularidade e a alocação anteriores, `LARP_COMPACT_TEXTURES=0` desliga a compactação. O backup contém o pacote anterior e os dois catálogos com hashes. Não sobrescrever mudanças posteriores de catálogo ao reverter.

Arquivos locais de evidência na mesma pasta incluem `sessions.json`, `dxgi.csv`, `regression.log`, `proof.log`, `bench.json`, `multi.rs`, `multi.ps1`, `results.py`, `publish.py` e `backup-47863b33/index.json`.
## Instalação

O binário de distribuição instalado em C: tem SHA-256 01e6999ea5f01ee771702f86d3c23c3bbc6f8ff3b0e85ab6ebc83b86be83a90d. O despacho geral e o da Next em modo seco reproduziram integralmente o plano anterior, com diferença apenas no commit, no bloco de texturas e no modo de compactação. O inventário do cache permaneceu idêntico. O jogo não foi aberto.
