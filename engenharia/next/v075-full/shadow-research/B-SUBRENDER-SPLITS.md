# Sant-VI Next · Lighting e Phase 11 em paralelo

**15/12/2026 · GO para integrar e testar #3051 + #3186 mantendo os seis workers. NO-GO para promover como correção comprovada no 8400F ou prometer custo zero de cache.**

Os dois patches tratam falhas diferentes. O #3051 isola matrizes e ordena acessos da iluminação na CPU. Também conclui a limpeza do contexto de P11-A. O #3186 declara o primeiro uso de uma textura na lista de P11-B antes do céu. A combinação conserva as quatro tarefas de Lighting e as duas de P11. Um bloqueio de B até o fim de A seria desnecessário para esses dois reparos e retiraria paralelismo.

O caso mais forte para #3186 é o quadrado preto ou meio tile **no céu**. Para blocos e faixas sobre superfícies iluminadas, o caso mais forte é #3051. Tremulação de sombras, folhagem e geometria ainda exige reprodução independente. Há uma janela de corrida adicional na cópia das views de sombras e uma lacuna de ordenação no LPT em modo Full, detalhadas abaixo.

## Base e grau de evidência

- [subrender.rs](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/subrender.rs) da branch `sant/v075-full`, HEAD `130a87718083f1a615871d0cd813f4a846a5d854`. Blob Git calculado no arquivo e no HEAD igual a `c235c329fd623a172343a6e3d9c6feb11127b821`. Os PRs principais têm base upstream `926b76cb0a931daeb6f8bf04cd99907f4ff2f1cf` e o mesmo blob inicial. As linhas abaixo são da base local, salvo indicação explícita.
- [Log de execução](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-204334-376-40560/play.log.err) L1, 15–20 e 35 e [configuração da sessão](C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next/20261215-204334-376-40560/play.log) L1–16 confirmam a build, perfil Series S, 1080p DLSS Quality, RR ligado, FG 2× configurado, RTX 5060 Ti, 6 workers, índice extra 21, LPT Dynamic com pop dinâmico, Lighting 3/4-way com `sync=None` e P11 instalado. Estatísticas de ondas confirmam `p11_split=true` em amostras. Instalação não garante injeção em toda onda. O log informa 12 processadores lógicos. A identificação do 8400F vem da solicitação.
- Analisei estaticamente o [PE retail indicado pela instalação](C:/Users/joaop/Projetos/Sant-VI/gta-6/GTA6.Xbox.v1.0.2.1/game_scarlett_master.exe) com pefile e Capstone, sem executá-lo. SHA-256 local `e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993`. O BLAKE3 da sessão coincide com a constante de L1291 e o gate exige RVA `0x43c38a0`. Não recalculei BLAKE3. Os endereços neste relatório são RVAs. Bytes em disco precedem relocação de TLS e detours.
- Usei `gh pr view`, `gh pr diff`, consultas GraphQL paginadas de arquivos e REST para PRs com mais de 100 arquivos. Na consulta de contagem havia 1.180 PRs em Vodka. Encontrei 11 que alteram o caminho. Obtive ainda o arquivo completo de cada head via API e comparei com a base. Para #2117, tanto diff quanto patch global deram HTTP 406 pelo limite de 300 arquivos, então usei o patch específico de `pulls/2117/files` e o arquivo inteiro do head. [larpcity/larp](https://github.com/larpcity/larp) retornou HTTP 404 e GraphQL NOT_FOUND, inclusive ao consultar PRs. O remoto histórico `gamingwithhomie69/larpcity` também não resolveu. Não há cobertura verificável desses dois remotos.
- Toda a reconstrução foi em memória. Nenhuma aplicação de patch, compilação, execução do jogo, teste Rust, alteração de perfil ou operação sobre caches. Resultados de hardware de terceiros estão identificados como tal.

## Inventário verificado e escolha dos patches

| PR e head | Estado consultado | Efeito em subrender e decisão |
|---|---|---|
| [#3051](https://github.com/skuza-oss/vodka/pull/3051) `4328c11d` | Aberto, draft | GO para candidato. Contém o conserto mais amplo. Usar como base. |
| [#3186](https://github.com/skuza-oss/vodka/pull/3186) `23841c8c` | Aberto | GO sobre #3051, com união dos checks e tratamento da variável de cache. |
| [#2784](https://github.com/skuza-oss/vodka/pull/2784) `05de61de` | Aberto | NO-GO para empilhar. Precursor de Past46, DIL, flag e LPT. Falta o viewport privado, a verificação do AND e a chamada de limpeza. Ordena principalmente A2 no 4-way, sem a via rápida nova. |
| [#2751](https://github.com/skuza-oss/vodka/pull/2751) `1444ef7a` | Aberto | O head atual desliga apenas Lighting por padrão. Controle de diagnóstico. |
| [#2902](https://github.com/skuza-oss/vodka/pull/2902) `64bd67be` | Aberto | Ambos opt-in, com mudanças em outras áreas. Não misturar na comparação. |
| [#3040](https://github.com/skuza-oss/vodka/pull/3040) `76fd2f03` | Aberto | O código usa `split_default(..., host_nvidia())` para ambos, desligados por padrão em NVIDIA. Há também mudanças de orçamento. NO-GO como solução principal nesta GPU. |
| [#2665](https://github.com/skuza-oss/vodka/pull/2665) `2f94ed97` | Aberto | Passaria de seis a oito workers em 12T. Medir depois e isoladamente. |
| [#514](https://github.com/skuza-oss/vodka/pull/514) `b2c3219e` | Aberto | Antecedente 3-way, LPT, prioridade e adiamento do heap. Sem o conjunto atual de proteções de P11/4-way. Não transplantar. |
| [#1416](https://github.com/skuza-oss/vodka/pull/1416) `d145fce7` | Aberto | Distingue async do título e fila do host em logs. Sem reparo de split. |
| [#2117](https://github.com/skuza-oss/vodka/pull/2117) `8639ef93` | Fechado | Política antiga de workers versus async do título. Sem reparo de split. |
| [#140](https://github.com/skuza-oss/vodka/pull/140) `2e89cd1b` | Fechado | Limites de workers e parser. Sem reparo de split. |

## Integração reproduzível

Verifiquei o contexto e cada linha removida dos 35 hunks de #3051, dos dois de #3186 e dos 25 de #2784 contra o arquivo local. Os três diffs isolados encaixam na base. O resultado de #3051 tem 5.121 linhas e blob `fbc9301a3d47cfedbfd659536a48f6a39ab0b80d`. O de #3186 tem 4.603 linhas e blob `8a4b95d9b90aebc84e6cc31a829b4b86f25fa578`. O de #2784 tem 4.752 linhas e blob `ce6c6fb52d8eb17beabb1a9a7d071e6c7b70d5dd`.

1. Partir de #3051 inteiro, incluindo os testes, inicialização do alvo e instalação de VP **por call**. Os hunks da base em L479/972 cobrem testes, L1418/1427/1562 as assinaturas, L1686–2475 o agendamento e modo, L2572–2842 o armazenamento e esperas, L3169–3552 os helpers e stubs, L3776–4013 a EMA e instalação.
2. **Conflito de conteúdo** em L1568. O hunk `-1562,13` de #3051 e `-1565,7` de #3186 mudam o mesmo tamanho de array, de 3 para 4 e de 3 para 6. Manter `GCTX_RT_ACTIVE_OFFSET` e os checks 4-way de #3051. Definir `const P11_TARGET_CHECKS: [ByteCheck; 7]`. Prepor os três novos checks de #3186 aos quatro de #3051, na ordem da tabela. Remover a entrada isolada de epílogo em `0x1259375`, já coberta pela sequência iniciada cinco bytes antes. Os dois sites de marker ficam fora do array.
3. **Sobreposição de contexto** em L3281–3286. Os hunks `-3277,10` de #3186 e `-3281,13` de #3051 usam o fim de `on_p11_at_58` e o comentário antigo de `on_p11_at_6d`. Manter, nesta ordem, `on_p11_at_58`, `p11_scene_uav_enabled` e `p11_track_scene_uav` de #3186. Logo depois entram `clear_p11_rt_active_flag` e `on_p11_at_6d` de #3051. Preservar o comentário atualizado do cleanup. Um aplicador textual pode rejeitar este segundo hunk mesmo sem duas edições da mesma instrução.
4. Resultado de referência em memória, UTF-8 LF e newline final, sem refinamentos locais, **5.193 linhas, 217.627 bytes, blob Git `10865759f20dfbfa457e7a0f2021b75a604833a5`**. Array em L1835, handler 58 em L3791, chamada UAV em L3823, helpers em L3831/3854/3889 e handler 6d em L3905. É uma referência de montagem textual, sem garantia de compilação. A eventual classificação da variável ocorre em outro arquivo.

| Check combinado | RVA | Bytes conferidos | O que cobre |
|---|---|---:|---|
| getter | `0x5425710` | 8 | Load RIP-relative e retorno |
| tracker | `0x4dbce00` | 12 | Prólogo, sem validar corpo inteiro |
| request original | `0x1259248` | 77 | Getter, id, limite, faixa, dirty, código e call |
| corpo | `0x1258ae0` | 8 | Entrada de P11 |
| destino 6d | `0x12590b2` | 8 | Carrega RCX de R15 e EDX com 0x6d |
| cleanup e epílogo | `0x1259370` | 13 | Call real a `0x200f610` e início do epílogo |
| EndRenderTargets | `0x4addf0` | 17 | Testa 1, zera condicionalmente, retorna |

Os 29 padrões literais de sites/checks extraídos da união conferiram no PE, 301 bytes. Conferi à parte os 7 bytes de entrada de free_phase e os 15 bytes originais de Lighting 49, incluindo o load GS. No código carregado L1500–1560 também aceita o thunk TLS reconhecido. Isso não testa a instalação real. O fluxo L3946–4050 exige execução interceptada, TLS conhecido, run_phases e free_phase. L4114–4135 verifica sites antes de instalar e tenta desfazer em ordem inversa. Se desfazer falhar, pode restar hook pass-through. Falha de VP impede Lighting, falha de 4-way mantém tier anterior, falha em qualquer um dos sete checks impede P11 inclusive com a opção UAV em 0.

## As cinco correções de #3051

### 1. Viewport privado de Lighting · GO condicionado à propriedade da origem

O prólogo em `0x15b4b2b` calcula `this+0x780`, salva o ponteiro em `[rsp+0x98]` e chama `0x5003ee0` em `0x15b4b3a`. A função escreve em TLS+0x12b8 via `0x5003f30`. TLS privado com o mesmo ponteiro ainda deixa matrizes, jitter, projeção e planos de corte compartilhados. Confirmei leituras independentes do slot da pilha em `0x15b54ce` e `0x15b61fa`. Trocar só o TLS deixaria uma via de acesso à origem.

O patch copia 0x730 bytes para cada `StaticViewport` com alinhamento 64, stride 0x740. Papéis TLS 1/2/3/4 mapeiam para A ou A1, B, C, A2. O classificador usa **kind 5** para A2 e **kind 4** para Lighting sem split (L3669–3707, 3748–3758). Cada execução de quatro partes copia 7.360 bytes de conteúdo. A origem nula ou papel fora de 1–4 preserva a chamada original. O epílogo `0x15b6d84` chama `0x202d380`, que chega a `0x5003f30`, depois `0x5004160`.

O `unsafe impl Sync` só é justificável com um executor por papel e nenhum usuário residual. A reserva por CAS AcqRel de máscara zerada, liberação por fetch_and Release e consumo único da fonte por CAS (L2602–2622) protegem a reutilização entre conjuntos. Não protegem um escritor externo, segunda instância sem split com o mesmo this, recursão no mesmo worker, ponteiro escapando para execução posterior ou campos internos apontando para memória mutável. As quatro cópias ocorrem em instantes distintos. Validar origem estável e ausência de alias no frame. Em caso de nova injeção antes da drenagem, o código opta por execução sem split. Isso protege os slots privados, sem provar que o objeto nativo está livre.

### 2. Past46 em lugar do default None · GO

A fila de fases recebe A1, A2, B, C nessa ordem em L2937–3032. A1 sai em `0x15b5120` após a cópia de profundidade e unlock. A2 retoma nesse ponto. Em 3-way A faz os dois trechos. B retoma em `0x15b5c3c` e C em `0x15b63ab`. A ordem de retirada da fila de workers pode diferir da ordem de inserção.

Verifiquei os seguintes acessos RIP-relative no PE. As chamadas de A2 em `0x15b57e3` e `0x15b57f2` atingem respectivamente o thunk `0x16c8250 → 0x16c8260` e `0x35d89f0`. C chama `0x14280c0` em `0x15b64ff`.

| Global | Antes de 47 em A/A2 | C depois da espera |
|---|---|---|
| `0x8769dc4` | Escreve em `0x16c8d4c` ou zera em `0x16c8ddc` | Testa zero em `0x14280c5`, podendo pular trabalho |
| `0x8769d2c` | Escreve em `0x16c950c` | Lê em `0x3564be2`, via `0x1428510 → 0x3564a30` |
| `0x8d422a0` | Lê em `0x35d8d6e` | Escreve em `0x142a4db` e `0x142a7de` |
| `0x8d422b0` | Lê em `0x35d909f` | Escreve em `0x142a3ed` |

#2784 cita também `0x8769dc0`. Confirmei escritas em A2, sem estabelecer leitor direto em C para esse índice. O par de `0x8769d2c` de #3051 tem evidência direta.

- `light_at_47` publica PAST_46 ao **entrar** no hook em `0x15b58ae`, antes de chamar o marker original. B já aguardava esse evento em 49b (`0x15b6207`) antes de acessar o histórico. `None` libera C sem essa espera. Em `Past46`, C aguarda em `0x15b63b4`, antes de LockRT, e pode sobrepor a cauda 47–48 de A2 e B. Seu prólogo e replay ainda rodam antes da espera.
- `Past47` usa o hook 48 em `0x15b5c14`. `Full` espera A/A2 em 49 e B em 63b4. Em 4-way isso não é um join com A1, nem aguarda todos os epílogos. Em 2-way B espera A também em 4e. O código mantém liberação de contingência na saída de exec (L3797–3803). Uma saída antecipada permite progresso, sem garantir que um recurso foi produzido.
- Os sinais usam swap AcqRel ou store Release, leituras Acquire, mutex, condição em laço por época e notify_all (L2728–2856). O mutex não fica preso durante a espera na condvar. O reset ocorre antes de despachar o conjunto. A mudança de época não resgata um produtor que nunca conseguiu worker, pois o próximo claim exige drenagem. Valor ausente ou inválido vira Past46, mas `none/0/off` explícito continua valendo. Confirmar no log.

### 3. DIL de A2 · GO

A base fazia `mov rdi,rbx` em todo redirecionamento. Em A2 isso transformava o byte baixo de this em booleano. No PE, `0x15b4dd8` carrega `p = [base+0x8fdc570]`, testa qword em p+0x248 e dword em p+8, usa SETNE em DIL e SIL e `and dil,sil` em `0x15b4e09`. Confirmei os três testes de DIL em `0x15b57e8/5875/59ea` e `mov rdi,rbx` em `0x15b59ed`. Na faixa linear desde 5120 até essa redefinição não encontrei consumo de SIL nem dos bits altos de RDI.

#3051 verifica 27+3 bytes, trata p nulo como falso e grava 0/1 em RDI apenas para papel 4. B/C recebem this. A/A1 e passagem normal preservam RDI. O predicado é relido no worker de A2. Provar estabilidade e lifetime de p durante o frame continua necessário. As leituras alinhadas Rust não sincronizam alterações do objeto.

### 4. P11-A conclui RT e limpeza · GO

P11-A executa 58–6c. No site `0x12590ba` de 6d, somente papel 1 obtém o próprio gctx de TLS+0x12a8 e zera o byte em +0x1237c se igual a 1. Isso reproduz exatamente `0x4addf0`. Em seguida salta para **a instrução call em 0x1259370**. Saltar diretamente ao callee `0x200f610` perderia o endereço de retorno correto. Saltar a `0x1259375`, como na base e em #2784, perde a limpeza.

Confirmei `0x200f610 → 0x5003ee0(NULL) → 0x5003f30`, limpando TLS+0x12b8, e tail-jump para `0x5004160`, que chama `0x1405f0`, zera TLS+0x972 e passa **0xffffffff** a `0x50041b0` para o slot por worker da tabela originalmente em `0x9c3b750`. A entrada é marcada inválida, não zerada. O epílogo em 9375 restaura o frame e faz tail-jump a `0x249d1a0`. A não executa `0x35984b0` em 936b, que pertence à cauda de B. O novo check garante o call e início do epílogo, sem cobrir todo o corpo dos callees.

### 5. LPT e espera acumulada · GO para Past46, ressalva em Full

No início de exec zera-se o contador TLS do consumidor. O tempo bloqueado em B (49b e, em 2-way, 4e) e C (63b4) sai da EMA por subtração saturada, mesmo com o profiler desligado. Evita que a espera aumente o peso que volta a antecipar o consumidor. Não reduz por si só a duração real de uma dependência.

O wake prioriza A2 em 4-way ou a fonte A em 3-way antes do primeiro consumidor aplicável. Com Full também ordena B antes de C. O caminho sem crédito de hoist opera sob queue_mutex, respeita prefixo reservado, wrap e sentinela, e só troca posições quando necessário. Ainda pode varrer o anel. O pop dinâmico dá preferência ao produtor disponível e evita retirar consumidor à frente dele quando a cabeça já é o produtor. Prioridade não equivale a uma dependência formal. Com seis workers o teto normal é quatro créditos simultâneos, preservando dois FIFO, sujeito ao tamanho da onda.

**Dois casos de teste concretos** no resultado combinado L2798–2811 (base L2369–2385).

1. Em Full, se A2 já saiu, B está na cabeça, C tem o maior peso acima de 3.000 µs e há crédito dinâmico, `prod_pick=None` e B não é o produtor A2. O pop pode promover C sobre B, apesar da ordenação feita no wake. C ainda aguarda B. É risco de espera e ocupação de worker, sem prova de corrupção ou deadlock. Incluir B como predecessor de C também no pop de Full.
2. Se a cabeça pronta é outra tarefa de 4.000 µs, C pesa 7.000 e A2 pesa 2.000, o código pode trocar `best_j` para A2 mantendo `best_w` de C. Isso empresta a prioridade do consumidor ao produtor. Documentar como herança intencional ou atualizar ambos se a regra desejada é comparar custo próprio. Não mudar a heurística sem medir. Esses números são exemplos lógicos.

## #3186 e a interação com P11-A · GO com ajuste de manifesto

**Na CPU não existe uma aresta “cleanup de A → request de B”.** L3120–3142 deixa o dep_sem original com A e insere B logo após A. Se não há semáforo ou sua leitura Acquire é negativa, B já pode começar, até antes de A. Caso contrário, B aguarda P11_READY. O worker retira a tarefa, solta o mutex em `0x43c42dc`, faz `lock inc` em `0x43c42f1` e trata a espera antes de chamar exec em `0x43c430f`. L3760–3767 sinaliza ao entrar em exec de A, antes de executar seu corpo. O sinal final é redundante. O relógio do perfil de B começa depois dessa espera.

**Na gravação de B**, papel 2 entra no corpo `0x1258ae0`. O stub em `0x1258b62` chama o handler 58 com this em RDI. O replay L3249–3282 faz G-buffers e dois CBVs estáticos com gctx válido, viewport em `this+0x7c0+worker_idx*0x730`, global 0, depth SRV, CBV1, CBV2 e GI. Logo após `bind_gi_cbv()`, ainda dentro de unsafe, executar apenas em B conforme o trecho abaixo.

```rust
if gctx != 0 && p11_scene_uav_enabled() {
    p11_track_scene_uav(base, gctx);
}
```

Retomar `0x12590b2`. B passa por 6d normalmente, executa o EndRenderTargets nativo em 90f7, o caminho do céu em 912d e a cauda original, inclusive o request tardio de 9290 e o cleanup de 9370. Sem split ambos os handlers passam direto. Cada lista tem seu próprio contexto. A limpeza de A não deve tocar o gctx de B, e o pedido novo não deve ser colocado em A, no hook de 6d, depois do céu ou numa lista global.

**Na GPU**, o problema identificado pelo [#3186](https://github.com/skuza-oss/vodka/pull/3186) é a primeira utilização rastreada por lista. No PE, `0x125908c → 0x3276190 → 0x327699e → 0x93d730` chega a `0x93d998`, que obtém a view e despacha virtualmente por +0x2c8. A resolução desse método como request final de A vem do PR. Em B confirmei `0x125912d → 0x3278690 → 0x3278aba → 0x11849f0 → 0x1184dd0`. O getter de `0x1185f13` alimenta `[rsi+rdx*8+0x39c0]` em 5f33. Não há call direto ao tracker nesse corpo do céu. O autor identifica o shader como `CS_SkyMain` / `348e1e8c414c7eca`.

Com a separação, o ajuste entre listas pode antecipar UAV → RT para antes do dispatch. O pedido adicional declara UAV primeiro em B, permitindo a transição para RT dentro de B depois do céu. Ampliar SyncAfter mantendo layout incorreto não resolve esse caso. Esse é um pedido ao tracker do título, não uma chamada direta a ResourceBarrier. O motivo e a captura de tiles zerados vêm do PR. Não inspecionei uma captura GPU desta sessão.

### Contrato do tracker e segurança dos stubs

- Getter `0x5425710`, view+8 aponta para tex. O helper ignora view ou tex nulos e exige `id.wrapping_sub(1) < limit` em u16, com id em tex+0x12 e limite em `0xa943ab8`. Copia os seis bytes da faixa da **view**, quatro em +0x12 e dois em +0x16, para um temporário de oito bytes com cauda zero. Escreve 1 em gctx+0x121a4. Conferi o padrão de 77 bytes e a resolução de ambos os calls em 924b e 9290.
- `extern "system"` entrega RCX=gctx, DL=1, R8=tex, R9=ponteiro à faixa e quinto argumento u16 0x105 em [RSP+0x20] antes do call. O tracker lê [RSP+0x170] depois de oito pushes e sub 0x108, coerente com +0x28 à entrada. A faixa de Rust tem alinhamento formal 1. Preferir temporário alinhado a 8 para reproduzir o original e testar consumo síncrono, sem retenção do ponteiro. A faixa deve ficar estável durante a cópia. Nulos e ID fora do limite pulam o reparo. O log Once prova ao menos uma chamada, sem garantir cobertura de todos os frames. A variável reconhece `0/false/off/no` minúsculos após trim e fica em OnceLock.
- VP entra por CALL, RSP ≡ 8 mod 16. Push RCX e sub 0x20 deixam RSP alinhado com shadow space para o helper. Após restauração, +0xa0 corresponde ao +0x98 do chamador. O setter de um argumento define DL ele mesmo. O JMP indireto final consome o retorno original via RET do setter. O registro RAX devolvido pelo setter permanece disponível.
- 3f e os sites 5120/49/63b4/58/6d entram por JMP sobre uma instrução CALL inteira. O prólogo de Lighting usa oito pushes e 0xa8 bytes, P11 sete e 0x60. Ambos chegam ao site com RSP ≡ 0. Quatro pushes de RCX/RDX/R8/R9 e sub 0x60 ou 0x70 mantêm alinhamento e reservam 32 bytes de home space, mais XMM0–3. Em 3f, [RSP+0x60] é inicializado com RDI e repassado em RDX, this vem de RBX. R10 carrega o valor após o helper, sem call intermediário no redirecionamento. Os demais não voláteis seguem a ABI. O prólogo nativo de P11 confirma R15=&gctx e RSI=gctx. Os stubs não prometem preservar flags, R10/R11, XMM4/5 ou a parte alta de YMM em limites de chamada.
- Passagem normal faz CALL original e JMP para site+5. Redirecionamento restaura RSP e faz JMP sem fabricar retorno. O [relay do loader](S:/Sant-VI-dev/engenharia/next/src/crates/larp-loader/src/detour.rs:35) usa JMP indireto. O balanço de shadow stack CET é coerente nos caminhos normais. Isto não certifica IBT/CFG, unwind de exceção nem CET ativo. Não há anotações SEH nos stubs globais avaliados. Evitar unwind ou panic atravessando os hooks e validar stack walk em build final. Referências da Microsoft sobre [ABI Win64](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170), [proteção da pilha](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_user_shadow_stack_policy) e [barreiras D3D12](https://learn.microsoft.com/en-us/windows/win32/direct3d12/using-resource-barriers-to-synchronize-resource-states-in-direct3d-12).

## Corridas e transições que continuam em aberto

**Achado prioritário em shadow_view (L209–245, 1076–1110).** O mapa separa o destino por row, worker e target. O worker adicional copia 32 bytes da primeira view nativa em todo uso. O lock do mapa não sincroniza leitura da origem com o worker 0. Nos dois [sites de shadow_views](S:/Sant-VI-dev/engenharia/next/src/crates/larp-game/src/subrender.rs:256), o PE escreve exatamente os seis bytes mutáveis após a seleção, em `0x1064b4d/4b56` e `0x106535c/5363/5368`. Se 0 e 21 alcançarem a mesma row/index simultaneamente, a cópia Rust lê esses bytes enquanto o nativo os grava. Há uma janela real no código, sem prova de simultaneidade no jogo. Como o destino sobrescreve a faixa antes de usar, também falta demonstrar efeito visual. Instrumentar par row/index e intervalos de uso e verificar lifetime do descritor. Se confirmado, testar snapshot imutável na criação ou cópia apenas de campos estáveis com inicialização local da faixa, auditando acessos gerados e ambas as rotas. Não inserir lock só no leitor.

**Outros riscos delimitados.** Uma busca por acessos RIP-relative com escrita nos corpos e até dois níveis de chamadas diretas, complementada por inspeção dirigida, encontrou também inicialização tardia do u16 `0x8fdc578` em `0x4e31771/3181f` quando zero, via `0x4d5880 → 0x4e31500`. Verificar se já está inicializado antes das ondas ou se o mesmo ID é publicado concorrentemente. Os ORs globais de slot_dirty em `0x8fcf8c0/c1` ficam em caminhos condicionais de TLS+0x1110 diferente de 1. Workers são marcados com 1 em `0x43c41db` e a [tabela é relocada](S:/Sant-VI-dev/engenharia/next/src/crates/larp-game/src/subrender_table.rs:44). Descarto esses ORs como prova de corrida no caminho normal. A busca não abrange toda chamada indireta, alias de heap ou shader.

| Fronteira | Garantia conhecida | Verificação pendente |
|---|---|---|
| A1 → A2/B/C | A1 chama cópia de depth em `0x15b4f9b`. O replay restaura bindings e há requests 0x103 em A2. | Sem join CPU de A1. Confirmar último estado escrito, primeiro uso de cada mip/slice e ordem real das listas na submissão. |
| A2 → B/C | Past46 cobre os quatro pares acima. B só espera em 49b. | Verificar acessos de B antes de 49b e replays anteriores ao wait de C. Comparar histogramas de tiles e contadores de dispatch indireto com 3-way e Full. |
| B → C | Past46 permite concorrência. Full espera o sinal de B em 63b4. | Inspecionar shadow atlas, listas de tiles e buffers de argumentos, transições de escrita UAV para SRV/indirect e dependências UAV→UAV. Se houver alias de heap ou filas diferentes, conferir barreira de alias e sinal/espera de fence pertinentes. |
| P11-A → B | Inserção adjacente e primeiro uso explícito da cor em B. | Conferir mesma textura e faixa efetiva, sequência UAV → céu → RT, ausência de fixup antecipado e separação de gctx. Confirmar também a validade do viewport do worker extra. |

As células auxiliares de tracking L176–207 são por registro, slot 5–7 e tipo, distintas do índice TLS 21. A limpeza Relaxed presume reciclagem após término de usuários. Confirmar que não se reutiliza o endereço enquanto uma lista ainda referencia o registro. Para o viewport P11, o índice 21 é intencional. A [expansão de objetos](S:/Sant-VI-dev/engenharia/next/src/crates/larp-game/src/subrender.rs:302) prevê até 25. O fim exclusivo de `0x7c0 + 26*0x730` é `0xc2a0`. Conferir o objeto e a cópia correspondentes em cada build. Nenhum desses checks de CPU substitui rastreamento por recurso na GPU.

## CPU, FPS e evidência visual

| Evidência | Resultado | Limite da inferência |
|---|---|---|
| Sant-VI atual, None, ambos ligados | Em 63 linhas de resumo do host com pelo menos 1.000 draws/frame (L797–1204), mediana de 35,3 FPS, 28,3 ms/frame e 8,3 ms preparando. Intervalo de 17,7 a 41,8 FPS. Zero drops de pipeline e indiretos nesses resumos. | Filtro exploratório para reduzir menus. As medianas são de resumos, sem ponderação, sem rota identificada, sem p99 por frame e sem decomposição de split. Não representam FPS de saída do FG. |
| [#2784, relato com 8400F](https://github.com/skuza-oss/vodka/pull/2784#issuecomment-7740050964) | 10–12 FPS contra baseline informado de 8–11. Cerca de dois minutos sem hang. | RTX 5060, 4K, DLSS Quality, RT off, Series S. Baseline sem isolamento de modo, faixas sobrepostas, sem inspeção visual. |
| [#2784, ABBA do autor](https://github.com/skuza-oss/vodka/pull/2784) | Desligados A1/A2 com 41,3 e 48,1 FPS. Past46 corrigido B1/B2 com 47,3 e 43,6. Média das medianas 44,70 → 45,45 FPS (+0,75 ou +1,68%). Médias dos p50 de Present 22,875 → 21,225 ms e dos p99 42,95 → 37,125 ms. | Ryzen 9 5950X, RTX 5070, 1080p, RR off, warm, abertura roteirizada. A variação entre as duas pernas A excede a diferença média. Não é teste do par final ou comparação controlada com None. |
| Mesmo autor, custo das partes | Maior parte de Lighting ~6,0 → ~3,3 ms e P11 ~4,6 → ~1,5 ms. Past46 sem ajuste de convoy teve C 9,56 ms, 8,00 esperando. Com ajuste, espera de 0–0,82 ms. | Redução de pelo menos 7,18 ms de espera relatada nesse cenário. Tempo bloqueado não é tempo de CPU ativo nem ganho equivalente no frame. |
| [#3041, confirmação parcial](https://github.com/skuza-oss/vodka/issues/3041#issuecomment-7753795639) | Ambos desligados eliminaram flicker localizado, 17–18 FPS antes e depois. | Outra máquina, sem separar os switches. |

Em termos de caminho crítico, mantendo horários hipotéticos fixos, a espera adicional direta de C é `max(0, t47 − tC_em_63b4)`. O efeito no frame depende da folga de C, da disputa de workers, do restante de A2/B e do gargalo GPU. Os pesos iniciais locais de A1/A2/B/C são 5.000/6.000/7.500/5.500 µs e os de P11-A/B são 4.800/5.200 (L1977–1984). São sementes de agendamento. B já nasce mais pesado que A2 e P11-B pode ser escolhido antes de A se pronto. Desligar os splits reduz seis tarefas a duas nessas fases e conserva paralelismo entre fases. Past46 conserva as seis. Não há dados para calcular um delta confiável contra None no 8400F.

O perfil nativo L3812–3853 só acumula Lighting acima ou igual a 1 ms e P11 a 0,5 ms. A janela avança pela parte A, os outros acumuladores são independentes e a espera inicial de P11-B fica fora do cronômetro. O rótulo wait4e de C em 3/4-way mede a espera em 63b4. Não somar médias dessas partes nem convertê-las diretamente em FPS.

A [confirmação de #3051 em RX 9070 XT](https://github.com/skuza-oss/vodka/pull/3051#issuecomment-7750577417) informa cena limpa com Past46 e ambos os splits em Proton. O [controle por split](https://github.com/skuza-oss/vodka/pull/2751#issuecomment-7750576713) isolou Lighting nessa cena. [#2676](https://github.com/skuza-oss/vodka/issues/2676) e [#2704](https://github.com/skuza-oss/vodka/issues/2704#issuecomment-7731811809) apoiam a relação com splits, com [retificação do diagnóstico sobre RR](https://github.com/skuza-oss/vodka/issues/2704#issuecomment-7729668387). [#2747](https://github.com/skuza-oss/vodka/issues/2747) e [#2961](https://github.com/skuza-oss/vodka/issues/2961) não isolam a causa. [#2985](https://github.com/skuza-oss/vodka/issues/2985) descreve o céu em movimento. O autor de #3186 reproduziu em RTX 5080, Windows 11, driver 621.47, 1440p DLSS Quality, Series X, com céu limpo ao desligar P11 ou aplicar o pedido. Não repetiu o controle com a nova variável em 0. Não há ensaio pareado de #3051 + #3186 nessa máquina local.

## Cache · GO para compatibilidade de formatos, NO-GO para “zero impacto” absoluto

1. Os dois diffs só alteram o subrender. Preservam [VSH5 e chave v2](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/shader_cache.rs:605), tradutor, patches de shader, root signatures e [nome do blob de PSO](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/blobs.rs:313), calculado com tipo, root, código e estado. Sem invalidação estrutural identificada. Requests de textura e agendamento não entram nessa chave. Corrigir uma ramificação DIL pode levar a uma permutação antes não visitada. Compatibilidade não garante hit universal.
2. O [manifesto warm](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/manifest.rs:685) incorpora o hash do executável corrente (L713–738, 777–781). Um SantVi.exe diferente gera outra identidade com manifesto ligado. L476–478 documenta reconstrução possível a partir dos blobs existentes. Isso não obriga recompilar todo DXIL nem todos os PSOs. O próprio [teste de compatibilidade](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/tests/v072_cache_compat.rs:4) explicita o limite.
3. [RUNTIME_ONLY](S:/Sant-VI-dev/engenharia/next/src/crates/larp-gpu/src/pipeline/manifest.rs:210) já cobre os switches antigos de Lighting, sincronização, LPT e P11. **Falta `LARP_P11_SCENE_UAV`**. Pelo filtro L831–848, ausente, 0 e 1 podem gerar três identidades no mesmo exe, embora ausente e 1 ativem o mesmo código. Recomendo incluí-la na lista e no teste de exclusão próximo de L988, ou omitir a variável em produção e manter o pedido incondicional quando válido. Essa recomendação é adicional aos PRs. Nenhuma mudança foi feita.
4. O log local L261 e L748 informa `skipped_with_blob=0` e `manifest_skipped=0` nessas etapas. Não demonstra reaproveitamento de uma build futura. Não limpar, copiar nem forçar identidade do manifesto antigo. Registrar por execução identidade, hits/misses de shader, blobs aceitos, PSOs criados e tempo de warmup inicial e repetido.

## Plano de aceitação e veredito

**Testes offline recomendados, ainda não executados nesta auditoria**

- Rodar os testes de subrender e de compatibilidade já existentes. #3051 relata 111 aprovados e um ignorado no binário e quatro de compatibilidade com `shipped_replacements` filtrado. #3186 relata testes de subrender aprovados e duas falhas também presentes no main em outras suítes. Revalidar na união.
- Mutar um byte por vez dos sete checks P11, dos dois markers e de cada tier Lighting. Simular falha parcial de instalação e recuperação. Exercitar a variante TLS relocada, roles 0–4, RSP, stack canaries, registradores não voláteis, XMM6–15 e stubs 58/6d com destinos falsos. O teste 3f de #3051 usa caminho cfg(test) específico, então verificar também o caminho real de seleção.
- Tracker fake deve capturar os cinco argumentos, dirty antes da chamada e a faixa exata. Cobrir view/tex/gctx zero, id 0, 1, limite e limite+1, limite zero, faixa parcial, toggle em processo novo e caso válido. Garantir uma chamada **extra** só em B e cleanup uma vez por contexto. Testar A primeiro, B primeiro e dependência inicialmente bloqueada. Verificar sentinelas do contexto vizinho.
- Exercitar 2/3/4-way, anel com wrap, prefixo carregado, sentinela, sem créditos, produtor já retirado, saídas antecipadas, reuso e disputa de épocas. Enumerar permutações A2/B/C e verificar o contraexemplo Full. Injetar esperas artificiais e confirmar EMA líquida. Testar as views com worker 0 e 21 usando a mesma chave de origem e observar apenas com instrumentação que evite introduzir uma corrida no próprio teste.
- Para o manifesto, comparar os vetores de ambiente com variável ausente, 0 e 1 após classificá-la. Confirmar a mesma identidade no mesmo executável, mudança com executável diferente e mesmos nomes para descrições de PSO idênticas.

**Validação futura no 8400F.** Fixar seis workers, LPT Dynamic, mesmo save, câmera, rota urbana, hora, RR, resolução e driver. Usar FG desligado na medição de base e repetir visualmente com FG 2×. Aquecer cada identidade antes de cronometrar. Alternar em ABBA a base None e a candidata, depois candidata versus ambos desligados. Na mesma candidata isolar None/Past46/Full e o toggle UAV, sem misturar a troca do executável com a do sync. Para separar o ganho do LPT, comparar Past46 com e sem a mudança de prioridade/EMA mantendo o restante. Se persistir flicker, desligar uma fase por vez e repetir em 3-way. Usar céu em rotação, interior ensolarado e sombras de árvore na cidade. Capturar frames base, tempos por frame e por tarefa, esperas, ocupação, p50/p95/p99, falhas DRED e barreiras por recurso. Comparar a repetibilidade das pernas antes de atribuir ganho.

**Decisão final.** GO para candidato com os cinco itens de #3051 e o replay de #3186, default Past46 e P11 ligado. GO para classificar a nova variável como runtime-only. NO-GO para empilhar #2784, mudar para oito workers na mesma comparação, desligar os splits por padrão, afirmar que toda sombra foi corrigida ou prometer FPS e warmup invariáveis. Promover somente após reproduzir e eliminar cada sintoma na rota local, conferir o estado efetivo das listas e demonstrar que o tempo de CPU não regrediu além da variação entre repetições.
