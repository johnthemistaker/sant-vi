# Tradutor experimental da V126

O ramo `local/runtime-v126-tr` repõe #484 e #3059, revertidos na linhagem da v1.2.6-rc.1, e porta o experimento P5 `703a343`. O ramo `local/runtime-v126` conserva o tradutor da RC. As opções abaixo começam desligadas.

## Ativação

| Variável | Valores e efeito |
| --- | --- |
| `LARP_HOST_FLOAT` | Ausente, `0`, `off` ou inválido deixa o modo desligado. `1` e `on` ativam os três bits (`7`). Outros inteiros decimais usam os três bits baixos. Use `2` para apenas `legacy_mul`, `4` para apenas `med3`, `3` para FMax/FMin com `legacy_mul`, `5` para FMax/FMin com `med3` e `6` para `legacy_mul` com `med3`. O parser aceita `01` como máscara decimal 1, que isola FMax/FMin. Espaços externos são ignorados e as palavras são insensíveis a maiúsculas. |
| `LARP_HOST_NVIDIA` | `1`, `on` ou `true` identifica o alvo como NVIDIA no comando offline `larp translate`, com espaços externos e caixa ignorados. No runtime, a identificação vem do adaptador DXGI do dispositivo D3D12, cujo `VendorId` precisa ser `0x10de`. Wave32 é um ajuste independente. |
| `LARP_VEC_SMEM` | `1`, `true`, `yes` ou `on` ativa o agrupamento, em runtime ou no tradutor offline, em qualquer fornecedor. O parser ignora caixa e espaços externos. Qualquer outro valor, inclusive ausência, deixa o caminho escalar. |

## DXIL e paridade esperada

| Modo | Mudança | Casos de borda |
| --- | --- | --- |
| HOST_FLOAT, bit 0 | Emite FMax/FMin nativos de DXIL e dispensa a seleção explícita do sinal quando ambos os operandos são zero. | O caminho base ordena −0 abaixo de +0. O resultado nativo precisa ser verificado no driver NVIDIA alvo com ambas as ordens dos zeros e com subnormais, NaNs e infinitos. O teste herdado admite ambas as representações de zero em WARP e compara NaNs por classe. |
| HOST_FLOAT, bit 1 | Com ao menos um operando constante normal e diferente de zero, conserva `FMul` e compara com zero somente o outro operando. | Se o operando restante compara igual a zero, inclusive ±0 ou um denormal que o host trate como zero, a seleção produz +0. Para dois operandos dinâmicos, ou quando nenhum deles é uma constante normal elegível, conserva as duas comparações. Isso inclui constantes zero, subnormais, infinitas e NaN. Multiplicação de uma fonte por si mesma conserva o atalho já existente. |
| HOST_FLOAT, bit 2 | Troca a mediana genérica por `FMin(FMax(x, lo), hi)` com exatamente um operando dinâmico e dois limites constantes não-NaN, ordenados por `total_cmp`. | NaN no operando dinâmico deve produzir `lo` nessas formas. Um limite NaN mantém o lowering genérico. Limites de zero com sinais opostos, subnormais, infinitos e NaNs de sinalização merecem conferência no driver. Igualdade por classe NaN deixa a igualdade de payload em aberto. |
| VEC_SMEM | Em cada grupo contíguo, emite um `dx.op.rawBufferLoad.f32` com 4 bytes de alinhamento e máscara de componentes `0x3`, `0x7` ou `0xF`, conforme a largura. Extrai os componentes na ordem dos SGPRs. São 1, 1, 2 e 4 chamadas para x2, x4, x8 e x16, respectivamente. | Aplica às SRVs raw, incluindo o ramo de SRV da seleção dinâmica SRV/CBV. CBV e tabelas lidas no código conservam sua emissão. As cargas continuam usando os bits dos dwords. Validar bytes não alinhados a 16, view com deslocamento, último dword válido e grupo parcialmente fora da view. O caminho escalar recalcula o endereço e a proteção contra overflow em cada dword. O vetorial faz isso no início de cada grupo, de modo que a passagem do endereço por 2³² e o overflow ao aplicar `view_shift` requerem um teste próprio antes de promover o modo. |

A inspeção demonstra a seleção dos caminhos e a preservação do lowering escalar com as chaves desligadas. A paridade em GPU, o comportamento de denormais sob o driver alvo e o efeito no tempo de GPU seguem sem medição. Os testes de float herdados incluem casos de NaN, infinito, zeros com sinal e subnormais. Os testes de VEC_SMEM cobrem a configuração e a formação dos grupos, com comparação de cargas na GPU ainda pendente.

## Identidade de cache

- `shader_cache::build` inclui o `host_float_bits()` efetivo, calculado depois da detecção do dispositivo, e a entrada `LARP_VEC_SMEM` da lista `larp_shader::SWITCHES`. Com o mesmo binário, mudar float efetivo ou ligar a vetorização produz outra chave. A vetorização é registrada pelo valor bruto da variável, por isso dois sinônimos podem produzir chaves distintas.
- `pipeline::manifest::translation_settings` inclui os mesmos bits efetivos de float via #3059 e registra presença e valor de `LARP_VEC_SMEM` via `SWITCHES`. `Parts::identity` inclui esse hash e o hash do EXE. O manifesto terá identidade diferente ao trocar de executável. A coleta geral de ambiente do manifesto também pode distinguir grafias diferentes dos valores.
- O cache de tradução inclui código-fonte do tradutor e de `shader_cache.rs`. A troca do binário base para o experimental muda a chave de tradução mesmo com os modos desligados. A verificação foi feita no código, sem aquecer ou alterar caches e sem carregar o jogo.

## Validação sugerida

1. Na fila, rodar os testes existentes `host_float_tests`, `vec_smem_tests`, `smem_vec_tests` e `a_host_float_mode_changes_the_translation_identity`. Confirmar que os testes de execução de shader registraram a NVIDIA alvo, além de WARP.
2. Em ambiente de medição isolado, comparar DXIL e saída de cada modo contra o mesmo binário com ambos desligados. Em SMEM, comparar os dwords brutos com SRV estática e dinâmica, view deslocada e casos de fronteira listados acima. Em HOST_FLOAT, comparar sinal de zero e, quando semanticamente relevante, payloads de NaN.
3. Somente após a paridade, medir um modo por vez e depois a combinação. Usar as mesmas cenas e distinguir a primeira tradução das execuções com cache aquecido.

## Commits do ramo experimental

| Original | Local | Conflito Git |
| --- | --- | --- |
| `6dfc156` (#3354, reaplicação de #484 + #3059) | `738131c` | Não |
| `703a343` (P5) | `c443f96` | Não |

O HEAD `c443f96` usa a reaplicação conjunta de #3354. Na fase 1 os dois patches entraram como `85e9ee3` e `44bff89`, com VEC_SMEM em `4ea367f`. A árvore Git inteira é igual nos dois HEADs (`c1876f1335086eb70de855ee43dbf1703afe5f1c`). O resultado da comparação de fontes confirma o mesmo DXIL esperado, as mesmas entradas dos hashes de tradução e a diferença de autoria e histórico. O manifesto quente também inclui o hash do EXE empacotado.

## Build da fase 1

`4ea367f31128e3ab0b71ac14d6361d1e9ad412c2` compilou em release, sem features adicionais, em 68 s após adquirir a trava. O log preserva o SHA-256 da fase 1. O rótulo `v126tr` é reutilizado no rebuild. [Log da fase 1](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126tr-20261208-025919.log)

## Build da fase 2

`c443f9654cb294c43002df4c22f4023aa38e49fd` compilou em release em 109 s após adquirir a trava. A primeira tentativa falhou porque a biblioteca `larp-shader` reutilizada no target compartilhado vinha de outro worktree. O rebuild usou metadados Rust exclusivos para este candidato com o mesmo script e recompilou `larp-shader` e `larp-gpu` a partir de `wt-tr`.

SHA-256 do EXE `060FB4A2C0ECC8785EB487AF86BBEC0BCD2A4E854B7D28C9B7BCBB5A602C7FEA`. [Log](/C:/Users/joaop/Projetos/CNF-v1.2.3-agua/build/build-v126tr-20261208-032616.log) · [EXE](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126tr/larp.exe) · [PDB](/C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/bin-v126tr/larp.pdb)
