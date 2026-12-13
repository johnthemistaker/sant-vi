# Vodka 0.4.15 · restauração do Vereda e residência de PSO

## Vereda

A falha foi introduzida ao arquivar os forks sem retirar o cadastro ativo. Retirei do catálogo `fork-clancy-v1-6-2` e `larpcity-v1-3-0`. A Vodka 0.4.8 já estava fora do catálogo e do índice vivo. Referências de ancestralidade e scripts opcionais antigos continuam como tais. A galeria usa o catálogo atual para definir participantes, atualiza o rol do índice, distingue retirada de exclusão numa galeria presente e preserva erro explícito para pasta ativa previamente indexada que desapareceu. Nenhum diretório fantasma é criado.

Backups e SHA-256 antes/depois estão nesta pasta. Executei a sincronização real de produção sob a trava, além do modo seco da rota normal. O snapshot antes/depois bate byte a byte. Inclui o SHA-256 das 48 cópias ativas de fotos e de saves, configurações e executável de uso, junto do inventário de caminhos, tamanhos e datas do cache de uso. Nenhum jogo iniciado. O teste isolado reproduziu retirada de fork, exclusão física numa galeria ativa, novo caminho ausente e desaparecimento de pasta ativa.

- Snapshot e hashes: [antes](./estado-antes.json), [depois](./estado-depois.json), [backup](./backups-sha256.csv).
- [Rota seca](./rota-seca.log), [teste da galeria](./teste-galeria.log).

## Patch proposto

Commit `91214d01e44c28785c1552b8acb1eef614b5b4c6`, sobre `d1f6f97`. A flag `LARP_PSO_RETAIN_SLOW=1` registra por chave as esperas de pelo menos 150 ms que terminaram com um PSO gráfico de base utilizável. A lista é gravada pelo writer já existente. No boot seguinte, conserva os PSOs selecionados que a fila normal já conhece, limitado a 32 chaves no histórico e a 4.000 ms somados das esperas históricas como proxy de seleção. O proxy não é um teto de tempo do driver. O patch não acrescenta uma rodada de preload nem dispara uma fila separada. A primeira sessão sem histórico aprende as chaves.

A criação, a verificação do blob e a chave do PSO continuam iguais, assim como a política de espera, emissão e ordenação de comandos. O PSO pré-criado permanece invisível a consultas que precedem a primeira solicitação real, inclusive as usadas para rejeitar draws com máscara vazia. Se uma criação especulativa falhar, a solicitação real mantém sua tentativa. Se já há um draw aguardando, o mesmo worker refaz a tentativa antes de publicação e notificação. A primeira revisão independente motivou ambos os ajustes. A configuração de cache experimental usa um escritor por vez sob a trava.

A métrica principal é a união temporal de esperas de PSO após liberar input, com p99 e picos de frametime. Controles: tempo até liberar input, volume de residência local/não local, draws e dispatches, sombras e casters, geometria, mips, iluminação e reflexos. Uma redução de espera em jogo só conta quando não se desloca para um boot desproporcional. Paridade de imagem e ganho em jogo seguem pendentes.

## Captura que sustenta o patch

[SSD-JANELAS.md](./SSD-JANELAS.md) tem o ranking completo, os denominadores e a comparação separada com a rodada abortada no HDD e o longrun Vereda. O SSD rodou por 384,8 s (primeira à última linha de stderr), liberou input em 58,62 s e atingiu gameplay denso. Em 18 janelas com pelo menos 6.000 draws/frame e 1.354 Presents, mediana de 16,1 FPS do título, média ponderada de 9.085 draws/frame, CPU prep de 16,09 ms/frame, execução gráfica de 31,13 ms/frame, lacunas de 44,23 ms/frame, sendo 41,79 ms/frame antes de enviar. Das 592 esperas no SSD, a maior durou 2.243 ms. A união reconstruída cobre 57,35 s da sessão, e 39,27 s dos 103,39 s densos. O maior hitch denso foi de 9.946,2 ms. Tempos de CPU, PSO e GPU têm sobreposição e não se somam.

A primeira fase numérica da captura registra FG off/ preset M. A variável antiga `LARP_UPSCALER_SCALE=quality` foi rejeitada porque a versão lê um número. O INI já continha Quality e a criação efetiva do DLSS gravou 1280×720 para 1920×1080. O perfil privado da candidata usa o valor numérico 2/3. O Vereda de uso manteve seu perfil. O longrun confirmou inicialmente FG 2× e K, sem série de contagem de frames físicos para comparar com FPS do título.

A captura não expõe taxa de hits ou número de novas criações únicas por chave. O contador `made` no gate de input cifra trabalho da fila, incluindo operações atendidas pelo caminho do cache. Não há prova de invalidação de DXCache por nome/hash do EXE. A memória não local mede o grupo de memória do processo informado ao DXGI e não atribui donos ou tráfego.

## Entrega offline e cache privado

- Build release revisada e dois testes focados passaram, incluindo caso de criação especulativa bem-sucedida, adiamento sem draw, nova tentativa quando há demanda e falha sob demanda. [Build e testes](./pso-revisto-20261210-152013.log)
- [Candidata no SSD](C:/Sant-VI-dev/vodka-20261210/instancias/C-pso/bin/vodka.exe), SHA-256 `31EA0FB930138A9E6C56A5DE02C2C5FF7555FB7EBDCED126A94222EB8FB395B3`. [Diff](./0001-Optionally-retain-previously-slow-graphics-PSOs.patch). O modo seco confirma o mesmo EXE e cache com a flag ligada e desligada, no perfil de uso K/FG 2×. O executável de uso do Vereda continua com seu SHA anterior. Nenhum boot da candidata. [Ligado](./plano-c-pso.json) · [Desligado](./plano-c-pso-off.json)
- O cache experimental agora tem um único diretório físico no SSD, protegido pela trava do executor. Entre 117.136 arquivos no A e 117.141 no B, 4.804.455.707 bytes bateram por SHA-256. A cópia mais recente B preserva os cinco arquivos exclusivos (122.310.640 bytes). O backup A retém 2.923.698.735 bytes de arquivos exclusivos, divergentes ou mutáveis, verificados por SHA-256 e preservados em ZIP em S:. Foram removidos 7.478.932.118 bytes lógicos de C:. Na passagem de consolidação, C: mediu 37.387.075.584 → 45.536.038.912 bytes livres (variação observada de 8.148.963.328 bytes). Após encaixotar a candidata, C: mediu 45.039.861.760 bytes livres. [Comparação](./cache-comparacao.json) · [Liberação](./cache-liberacao.json)
- Na instância privada, `-Braco C-pso -Perfil uso` define a flag. `-SemRetencao` usa o mesmo perfil, executável e cache com a flag desligada. O script tem modo seco por padrão. A ordem de decisão e promoção cabe ao coordenador. Reflex 2 foi cancelado a pedido do João.

