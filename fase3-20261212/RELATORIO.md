# Sant-VI 3 • validação urbana e engenharia P0

**12 de dezembro de 2026 • RTX 5060 Ti 8 GB • Ryzen 5 8400F**

A referência de uso é [Jogar](C:/Sant-VI-dev/fase3-20261212/Jogar), executável `ee54fe9`, plano de 3.925 pares, semente `s3-rua2`. Duas travessias automatizadas independentes fizeram **22,29 FPS base em conjunto**. Nenhuma das 4.503 apresentações completas entre os cinco marcos passou de 100 ms. Antes do primeiro marco, a primeira execução teve uma pausa de **4,725 s**. O objetivo de 30 FPS sustentados e a estabilidade em rotas inéditas permanecem em aberto.

A linha [P0](p0) em `eab701c` foi desenvolvida depois dessas partidas. Tem o próprio executável em S:, sem integração com o launcher. As medições dessa linha são de CPU e metadados. As passagens de rua **não** medem o novo código.

## 1. Onde jogar e o que foi preservado

1. [30 FPS](C:/Sant-VI-dev/fase3-20261212/Jogar/01%20-%20Fase%203%20-%2030%20FPS%20-%20DLSS%20Quality%20K%20-%20FG%20off.cmd) é a configuração validada nas passagens 07 e 08.
2. [40 FPS](C:/Sant-VI-dev/fase3-20261212/Jogar/02%20-%20Fase%203%20-%2040%20FPS%20-%20DLSS%20Quality%20K%20-%20FG%20off.cmd) serve ao contraste de cadência. A passagem de 40 anterior teve outro plano e só parte do percurso ficou válida.
3. [Diagnóstico](C:/Sant-VI-dev/fase3-20261212/Jogar/03%20-%20Fase%203%20-%20Diagnostico%20-%20Timeline%20V2.cmd) grava a Timeline V2 a 30 FPS. A gravação consome espaço e interfere nas medições.

A versão de uso permanece em Series X, saída 1920 × 1080 e DLSS Quality K em 1280 × 720. Texturas Full, iluminação alta, reflexos médios, RT ativo, RR e FG desligados. Mantive alias por tiles, bloco de textura de 64 MiB, posição FP32 indexada e publicação de tabelas em etapas. Escrita direta do heap alimentado, detiling BC por GPU, compactação de texturas, envio antecipado e combinação experimental de barreiras continuam desligados. Sem cortes de LOD, mips ou orçamento. A margem interna continua em 1/16.

O atalho usa a partida privada persistente em C:. As versões de teste não foram instaladas sobre ela. O [manifesto](C:/Sant-VI-dev/fase3-20261212/Jogar/manifesto.json), a [auditoria da entrega](evidence/final-audit.json) e a [reconferência P0](evidence/preservado-p0.json) registram 201 arquivos da entrega, incluindo o manifesto, e a imagem inicial de 30.883 arquivos, com 30.864 de cache e 19 de dados. A reconferência comparou os hashes dos arquivos de Jogar e os inventários iniciais das duas sessões. O perfil persistente pode evoluir com o uso e não foi sobrescrito.

SHA-256 do executável jogável `9577830a5ac017ab9a662acf9e0877a8141b9cdf1ef4bcb04411eda02480a6dd`. O [plano](evidence/plan-route.json) tem SHA-256 `4137d817149d7e68dced1d85c537b1b08cf0ef2d292d1659ea42d6064f634aae`.

## 2. Como a rua foi medida

O minuto no cais e no estacionamento incluiu períodos longos diante da água. Serve somente como triagem leve. O [reprodutor local](percurso.py) e a [validação por imagens](replay_local.py) usam eventos efetivos, controles destinados ao jogo, marcos e deslocamento. A fita permite correções locais limitadas e invalida obstáculos. Não se usa a confirmação de envio de uma tecla como evidência de deslocamento. As passagens de referência tiveram a mesma fita, visão, controlador, executável, plano e inventário inicial. Foram processos separados, sem acumular o cache privado da primeira na segunda. O estado interno do driver e as variações da cena não são controlados integralmente.

O corte começa na caixa elétrica junto ao prédio residencial. Passa pelas palmeiras, NW 3rd Ave, pilares e curva de saída do viaduto. Entram todos os intervalos brutos de Present inteiramente contidos entre as capturas dos extremos, incluindo congelamentos. A média divide a contagem pela soma das durações. São intervalos do título. Não há interpolação nem uma medição independente de varredura do monitor.

| Medida | [07](evidence/s3-replay07-route.json) | [08](evidence/s3-replay08-route.json) |
|---|---:|---:|
| Capturas de início e fim | 72–171 | 67–172 |
| Verificações visuais aceitas | 113 | 115 |
| Intervalos / duração | 2.236 / 100,617 s | 2.267 / 101,401 s |
| FPS base | 22,223 | 22,357 |
| Mediana / p95 / p99 (ms) | 44,400 / 56,805 / 65,735 | 44,423 / 54,847 / 61,067 |
| Pior quadro (ms) | 90,543 | 78,089 |
| Acima de 100 / 500 / 1.000 ms | 0 / 0 / 0 | 0 / 0 / 0 |
| Mediana / pico local (MiB) | 6.960 / 6.975 | 6.893 / 6.910 |
| Menor margem DXGI (MiB) | 101 | 148 |
| Acima do orçamento / acima do alvo | 0 de 9 / 9 de 9 | 0 de 10 / 10 de 10 |
| Mediana de GPU / notSent (ms) | 31,40 / 12,089 | 30,26 / 12,227 |
| Liberação do menu (s) | 19,32 | 17,10 |

A diferença de 0,134 FPS entre as repetições indica a escala da variação observada em duas passagens. É **A/A**, sem estimativa estatística de ganho frente à Fase 2.5. O controle automático 09 falhou na saída do deque e o 10 no estacionamento. A tentativa 11 foi cancelada antes do boot. As saídas 07 e 08 registraram código 1 após fechamento solicitado pelo supervisor, com fim de amostra, percurso completo e DRS idênticos. Esse código foi admitido somente pelo protocolo de encerramento controlado. O [registro de automação](evidence/automacao.json) guarda os motivos de exclusão.

A [aproximação](evidence/p0-aproximacao.json), desde sample_start até a caixa elétrica, registrou 89,487 s na 07 e 80,003 s na 08. O pior quadro da 07 durou 4.724,713 ms. A união das esperas da chave gráfica `b281512e131e4f4fba657bf70ab0bc49` ocupou 4.700,948 ms desse quadro. A criação a frio levou 4.638,730 ms dentro do driver. Havia mais de uma thread à espera do mesmo recurso. Na 08 o máximo da aproximação foi 83,710 ms. A ausência da pausa nessa repetição não prova que a chave tenha sido antecipada, pois o plano de 3.925 não a inclui.

O perfil de 40 FPS interrompido ficou sem sample_end. O [recorte parcial](evidence/confirm40-partial.json) de 90,10 s fez 21,79 FPS e pior quadro de 77,01 ms. As oito chaves acompanhadas estavam prontas no menu e não houve espera registrada de pelo menos 2 ms para elas. A base e o quad do congelamento anterior de 8,05 s foram criados em paralelo com blobs, em 1,728 e 1,772 s. A liberação de entrada demorou 76,70 s. A cauda bloqueada e o cache da passagem incompleta foram excluídos. A passagem 04 também ficou parcial por falta de cobertura no fim. A pausa de 4,737 s nela motivou adicionar `10199eec` e sua irmã à seleção da 07.

## 3. O que mudou na base e onde a Fase 2.5 falhou

A [autópsia das quatro sessões](AUTOPSIA.md) contém o diagnóstico original e a decomposição dos novos arquivos. Na 02, 143 das 144 pausas acima de 100 ms coincidiram com esperas de PSO. O pior quadro chegou a 19,313 s. Na 04, houve sobreposição em 47 de 54, o máximo foi 9,912 s e as 21 publicações de pelo menos 100 ms estavam fora da seleção. Nove usaram blob. As 14 recriações após descarte atingiram no máximo 98,264 ms. Nos sete casos restantes apareceram uploads, envio, slots e tradução. No perfil de 40 houve cinco aplicações de 25.000 µs, mas 87,54% dos intervalos ultrapassaram 25 ms.

O controle gerou 49 blobs e oito traduções. Nos três testes seguintes os pares foram 81/18, 90/28 e 93/22. Houve 36 criações frias recorrentes do seletor, com baixo uso observado. A estratégia da Fase 3 passou a materializar gráficos conhecidos, variantes quad e compute antes de liberar o menu. O custo mudou de lugar. O primeiro preparo completo de uma revisão inicial chegou a 1.137,39 s. A seleção e a retenção em RAM permanecem separadas da mera presença de um blob. Falhas especulativas admitem nova tentativa na demanda. O limite de memória física e de commit continua ativo.

A base é Vodka v0.6.1, `a3afc7a`. O [diff da tag](evidence/v061.diff) entre 0.6.0 e 0.6.1 registra 21 arquivos, com mudanças no compartilhamento de arenas, crescimento por tipo de heap, residência assíncrona, armazenamento e correção de iluminação. Foram mantidas as proteções de RT e alias e as correções de janelas. A adaptação de detalhe por pressão, o pager elástico e a margem reduzida foram excluídos. Os [nove patches da candidata](patches) incluem as correções de sincronização. A [análise de engenharia](engenharia.md) detalha a comparação com os forks, os 25.753 shaders preparados de 25.985 e a cobertura parcial da segregação de tiles do #5692. A realocação de geometria viva ficou de fora pelo custo anterior de repovoamento e pela ausência de vantagem comprovada na cidade.

Nos dois testes leves de 32 MiB, o pool de alias caiu de 1.217 para 388 MiB. A mediana local do processo caiu de 7.404 para 6.627 MiB, diferença de **777 MiB**. A taxa observada também caiu de 27,65 para 23,50 FPS e houve uma pausa acima de 500 ms na passagem com tiles. Em 64 e 128 MiB com tiles houve 28,98 e 28,65 FPS, p99 de 43,11 e 46,41 ms e pico de 6.636 e 6.721 MiB. São cargas leves com variação de trajetória. O ganho líquido de 1–1,5 GiB em cidade não foi demonstrado. A escrita direta alcançou 67,98% das faixas em um bloco, sem vantagem isolada convincente. Detiling e compactação coincidiram com 5,51 e 4,43 s de esperas de pipeline. A [matriz de triagem](evidence/matrix.json) preserva os ensaios.

## 4. O teto de FPS e o desenvolvimento posterior

A rua exigiu em média 44,863 ms por quadro. Faltam 11,530 ms para 30 FPS base. Os blocos de GPU da versão jogável já ocupam aproximadamente 30–31 ms. A zona de espera sem envio ficou em torno de 12 ms e se sobrepõe a outras fases. Somar GPU, preparação, tradução e notSent produziria uma conta incorreta.

O cruzamento de 72.854.789 eventos em três timelines encontrou 5,57–6,23 ms de tradução de quaisquer listas durante parte das lacunas, no alinhamento conservador. A ligação com as listas da mesma chamada restringiu a coincidência a 2,80–2,87 ms. Descontando o que já está dentro de execute, ficaram 2,02–2,13 ms. A validação real ainda precisa separar espera legítima, execução do título e trabalho que pode ser adiantado. Nem mesmo toda a parcela ligada às listas explicaria sozinha o déficit até 30.

O [relatório de P0](RESULTADOS-P0.md) traz critérios, custos, hipóteses rejeitadas e ensaios. Foram cinco commits isolados sobre a release de uso. O [plano de aproximação](evidence/plan-approach.json) foi resolvido sobre o catálogo de 83.560 descrições em cópia independente, com a chave da pausa incluída. A aprendizagem nova confirma o uso efetivo antes de promover custo, dá tratamento distinto às variantes quad e reavalia prioridades de longo prazo. A expansão de famílias é opcional e não recebe a classe de retenção dos usos confirmados.

O código foi submetido a duas revisões independentes pelo Astra 6.3. A primeira encontrou risco de bloqueio do checkpoint por temporário abandonado, prioridade indevida para familiares e alteração de referências COM mesmo com flags desligadas. A segunda confirmou a equivalência do algoritmo de páginas e apontou a precedência da variante quad e a classificação especial de bake/cull. Corrigi esses casos e acrescentei a falha de rename com recuperação do estado sujo ao teste privado. A revisão é estática e não certifica renderização.

A bateria offline final passou em 63 testes selecionados de CPU com flags desligadas e nos mesmos 63 com elas ligadas. Os [37 cenários medidos](evidence/checks-eab701c-metrics.json) somaram 398 pares. O caminho de cópias disjuntas em 16 destinos reduziu o tempo mediano por lote em 16,9%. O índice de conflitos teve ganhos com sobreposição transitiva e regressões com concentração de endereços. O agrupamento de bindings foi mais lento em todos os tamanhos. A varredura de intervalos preservou a ordem e o resultado das consultas em 4.096 sequências geradas. Os efeitos combinados no tempo de quadro só podem ser medidos em jogo. Não recomendo habilitar essas flags indiscriminadamente.

## 5. Integridade, riscos e continuidade

A suíte anterior da Fase 3 registrou 380 testes ativos da biblioteca GPU e 146 do tradutor, além dos ensaios isolados. A [auditoria do binário de referência](evidence/audit.json) inclui os seis leitores RT e dados de equivalência. A revisão P0 não alterou o tradutor, shaders, código RT, perfis visuais ou FrameGen. Não rodei a suíte D3D12, um novo preload nem o jogo nesta retomada. O novo binário não foi testado em rota. Não há prova de equivalência visual pixel a pixel, ausência de hangs em sessões longas ou desempenho em outro save.

**Registro do driver.** Na fase anterior de preparação, às 08h51, o hash de nvdrsdb0 mudou durante s3-cold32. A [verificação](evidence/transition.json) encontrou permutação e os mesmos 13.124 registros nos grupos verificados. Não houve aplicação de ajuste de perfil pelo projeto. A exceção ficou restrita àquela semente. As duas travessias válidas e os testes P0 preservaram os dois hashes de controle posteriores. Não se deve declarar igualdade binária desde o começo da Fase 3.

O [protocolo](PROTOCOLO.md) mantém o recorte de aproximação, os cinco marcos e o trecho inédito separados. As prioridades de validação são medir primeiro o plano ampliado com as otimizações desligadas, repetir A/A e AB/BA com imagens privadas equivalentes, conferir erros e paridade visual, acompanhar a cauda e medir uma sessão prolongada. A meta de 30 FPS base e uma reserva segura para XeFG continuam pendentes. Não há abertura ou reprodução agendada.

## 6. Pacote de engenharia e verificação final

O [executável P0](experimento/eab701c/bin/vodka.exe) foi compilado em release com um job, em diretório separado. SHA-256 **08e9c577b8d7e81d6f7060c75a0631083f5e5904b04c45c33b5722863f75dda1**. A [auditoria](evidence/audit-eab701c.json) registrou [194 hashes](evidence/offline-eab701c.sha256), o [manifesto offline](experimento/eab701c/manifesto-offline.json), seis leitores e o hash da bateria de CPU. Os 177 arquivos de substituição de shaders coincidiram byte a byte com os de Jogar. Os marcadores do código de teste foram encontrados no executável de teste e ficaram ausentes da release. A verificação de dependências excluiu a bancada de RT do executável final. O módulo nvprofile.rs é o mesmo do commit 0e09a82, que excluiu o caminho de escrita. A variável de ambiente de compatibilidade sozinha não prova essa proteção.

O [log de build](logs/release-eab701c.log) registrou dois símbolos de adaptação de detalhe sem uso, BAND_CALLS e adaptive_drop, e uma mensagem informativa do linker sobre criação de biblioteca e objeto de exportação. A compilação terminou com sucesso. O binário experimental não foi aberto e não recebeu atalho. A entrega de uso e os caches aquecidos não foram substituídos. A [reprodução de CPU](Reproduzir-P0.ps1) e a [auditoria local](auditar_p0.py) ficam no diretório de engenharia.
