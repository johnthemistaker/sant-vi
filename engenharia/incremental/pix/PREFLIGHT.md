# Pré-verificação offline · B com a sonda 03A e PIX Timing

13/12/2026 · [decisão](../DECISAO.md) · [roteiro do especialista](../HANDOFF.md) · [procedimento 03A](../../03a-submissao/COLETA.md)

**Escopo.** Nenhum lançamento, captura, sessão de jogo ou alteração de heapfeed nesta etapa. A liberação do PC e o fim da conferência dos discos continuam necessários. O único ensaio previsto é diagnóstico, fora do placar. Nenhum segundo lançamento automático.

## 1. Fontes, executável e símbolos

Usei a revisão exata do B medido, `08e3148151a0b54ea722f895f6e3635b3089c984`, em checkout separado e limpo. O executável de produção do Fluxo não traz os eventos 03A. Na pasta antiga da 03A havia um registro de verificação com a feature, mas a release disponível também era de produção.

O build offline passou pela fila compartilhada em baixa prioridade, com `cargo build --release -j2 --offline --locked -p larp --bin vodka --features s03a`. O [manifesto do aplicativo](src/apps/larp/Cargo.toml) encaminha s03a para larp-gpu. Não ativei a feature geral diagnostics.

[Compilação](logs/pix-03a-offline-20261213-163136.log) concluída em 7 min 15 s, código 0. Quatro avisos de código não utilizado e uma mensagem do linker. O checkout permaneceu limpo. [Verificação estática](logs/artefatos.json) das features de larp e larp-gpu e de 15 marcadores no executável, incluindo s_session, s_front, s_ready, s_exec, s_native, s_clock, s_landed e s_end. O registro CodeView do executável e o PDB têm o mesmo GUID 00fa1d61-58a8-4560-b9c8-b8768647eb40 e idade 1.

| Artefato privado de diagnóstico | Bytes | SHA-256 |
|---|---:|---|
| [vodka.exe](target/release/vodka.exe) | 28.125.696 | `06f1198ab687ac43dbf4506a85b8c8a0793e325296252bf978b19326fb57fa86` |
| [vodka.pdb](target/release/vodka.pdb) | 53.071.872 | `b4ac5f58453b3e6be52fb6a4359a9f9ad199e5d9115702bd2cd4d5d858c9b26b` |

O SHA-256 da imagem local do título coincide com o da [verificação dos seis pontos de observação da 03A](../../03a-submissao/evidence/sites.json). O identificador BLAKE3 dessa verificação coincide com o banner das duas passagens B e com o filtro de [submission::install](src/apps/larp/src/submission.rs:96). Só o processo real pode confirmar a instalação dos observadores. Exigir exatamente um s_session com esquema 1 e 96 posições, fila íntegra, zero s_invalid e zero dropped, s_end e um único testemunho de flush com lost=0 e flushed=true.

## 2. Paridade de B e isolamento

- Verifiquei todos os 611 hashes do inventário da bancada anterior, incluindo a seed, o plano resident.s3, o perfil, DLLs, shaders, scripts e configuração. Comparei as 53 opções fixas geradas por flags('B') com os registros de [B ida](../../fluxo/resultados/20261213-144733-001854-B/config.json) e [B volta](../../fluxo/resultados/20261213-152314-373271-B/config.json). As nove variáveis restantes são caminhos de recursos, dados privados, cache e temporários.
- Series X, 1920×1080, DLSS Quality K em escala 2/3, RT indexado, texturas Full, iluminação alta, reflexos médios, motion blur desligado, Reflex Boost, FG e RR desligados. Pedido de 40 FPS, 25 ms nas chamadas registradas de B. Orçamento de streaming 2800. Seis tradutores, Fluxo, submit ahead e a sonda de fases de W desligados. A variável de ambiente que desativa FG prevalece sobre o valor 2× do INI. Nas duas execuções anteriores o runtime registrou DLSS K de 1280×720 para 1920×1080.
- O [perfil verificado](logs/B-preflight.json) registra as opções de B e as únicas duas adições de telemetria, `LARP_TIMELINE_V2=1` e `LARP_TIMELINE_PATH` para um arquivo privado ainda inexistente em S. Manter `LARP_CARD_TIMES=1`. O validador de produção limpa variáveis LARP herdadas e fixa o hash de B. Para a execução futura, usar uma bancada privada com a identidade própria da sonda e aplicar as duas adições **após** limpar o ambiente. Não substituir o executável nem o inventário da bancada original.
- O executável instrumentado tem identidade própria para o [manifesto de aquecimento](src/crates/larp-gpu/src/pipeline/manifest.rs:475). Usar cópia privada da mesma seed e não promover o cache gerado. A equivalência das opções não comprova a residência dos mesmos mips ou a ativação dos hooks. Conferir a criação efetiva do DLSS, níveis residentes e visíveis, rota, foco e qualidade na sessão autorizada.

O [verificador offline da bancada de referência](logs/verificacao-b.txt) passou sem criar uma sessão. Foram reconhecidas caixa elétrica, palmeiras e NW3 nas imagens arquivadas, referências 50, 59 e 69. A quantidade de sessões foi 11 antes e depois. Essa simulação não executou o binário da sonda.

## 3. Como alinhar os relógios

**O QPC do Windows será o relógio comum.** A frequência medida offline nesta máquina foi 10.000.000 Hz. Ler novamente a frequência registrada na sessão. O [runtime](src/crates/larp-gpu/src/host.rs:9618) chama GetClockCalibration e GetTimestampFrequency. A [sonda](src/crates/larp-gpu/src/probe.rs:75) acrescenta uma leitura QPC entre os dois extremos do relógio monotônico em microssegundos. Para cada evento s_clock, os campos a–f são fila, tick GPU calibrado, QPC dessa calibração, Hz da fila, QPC local e Hz do QPC.

1. Definir `m = (start_us + end_us) / 2`. Rejeitar âncora mais larga que 10 µs, frequência inválida, troca de frequência e mistura de processos ou sessões. Em [scheduler.py](../../03a-submissao/scheduler.py:6), exigir ao menos duas âncoras. O deslocamento é a mediana de `m − e × 10⁶ / f`. Rejeitar desvio máximo maior que 25 µs. Não extrapolar estados de threads fora da cobertura.
2. Para um evento do PIX com timestamp QPC absoluto verificado, usar `host_us = qpc × 10⁶ / f + deslocamento`. Se o PIX fornecer tempo relativo, primeiro identificar sua unidade e a origem QPC documentada na captura. Não presumir que o zero do PIX coincide com o início da sonda, do jogo ou do primeiro Present.
3. Sem origem explícita, só aceitar correspondência inequívoca de eventos nativos **de CPU** contidos nos intervalos [s_native](src/crates/larp-gpu/src/residency.rs:151). Exigir o mesmo processo, vida da thread, fila, sequência de grupos e quantidades de listas. Para timestamps PIX relativos em µs, cada par restringe o deslocamento a `[início_native − tPIX, fim_native − tPIX]`. Cruzar pares no início e no fim e reservar uma sequência intermediária independente para validação. Como critério conservador deste pré-teste, exigir interseção não vazia de largura ≤20 µs e validação do ponto médio no grupo reservado. Não usar timestamp de conclusão na GPU como se fosse a entrada na API. Sem pares confiáveis, deixar a correlação desconhecida.
4. Para tick GPU `g`, usar a âncora mais próxima da **mesma fila**, a até um segundo. [analyze.py](../../03a-submissao/analyze.py:96) calcula `m + (c − e) × 10⁶ / f + (g − b) × 10⁶ / d`. O horário da linha gpu_list é o de publicação tardia. Não usar esse horário como início na placa. Não transferir calibração de GRAPHICS para COPY. Para COPY exigir o evento correspondente no PIX ou registrar a conclusão como desconhecida.
5. Confirmar a qualidade do arquivo PIX, perdas e cobertura de CPU, GPU, trocas de contexto e ReadyThread. Ligar estados por PID, TID e vida da thread. Passar ao scheduler os limites em QPC absoluto e os estados running, ready, blocked ou unknown, sem sobreposição. Informar a incerteza da calibração e do alinhamento. Eventos dentro dessa margem não estabelecem ordem.

[Validação sintética](logs/clock-tests.txt). Os 11 testes do analisador passaram. Em um ensaio adicional com QPC a 10 MHz, GPU a 1 GHz e origens distintas, foram recuperadas janelas pré-Execute de 0, 50 e 50 µs. Fila incorreta e âncora a mais de 1 s produziram unknown. Frequência inconsistente, deriva excessiva, âncoras largas e quantidade insuficiente foram rejeitadas. A simulação relativa validou o intervalo com um terceiro par independente e rejeitou três cenários incompatíveis. Os erros de uma captura real ainda não foram medidos.

## 4. Limites da sessão futura

Uma única abertura automatizada, após autorização e dentro dos 20 minutos. Uma captura PIX Timing ao vivo por 10–12 s entre os marcos urbanos conhecidos. Sem replay para inferir simultaneidade. Buscar um par com e sem atraso no mesmo segmento e tipo de fila, agrupamento, forma das listas, carga e estado comparáveis. Correlacionar produção, fechamento, tradução, postagem, retirada, preparo, chamada nativa, dependências, primeiro consumidor GPU e Present. Comprovar o último pré-requisito de cada envio ou nomear o evento ausente. Se não houver contraste suficiente, encerrar e reportar a limitação. Não repetir sem consulta.
