# Suíte privada 03A

Diretório S:/Sant-VI-dev/engenharia/03a-submissao. PowerShell 7, Rust 1.98.1 MSVC, Python 3.12.10. Não executar o jogo. Os comandos de teste rodam executáveis de testes da biblioteca ou programas CPU descartáveis. O arquivo vodka.exe é somente compilado, lido e verificado. A janela de bancada da 02 expirou e não faz parte desta suíte.

## Conferência sem reconstruir

```powershell
Set-Location S:/Sant-VI-dev/engenharia/03a-submissao
(Get-Process -Id $PID).PriorityClass='Idle'
$env:TMP=$env:TEMP=(Resolve-Path temp).Path
python -B manifest.py --check
python -B verify.py --quick
python -B verify.py
```

A primeira operação confere o pacote entregue. verify.py reconstitui patches, árvores e relatórios no diretório desta frente. O índice privado fica em temp e não faz checkout. A opção --quick limita a execução à cadeia e rollback. A opção --controls acrescenta controles, seleção, dados e provas funcionais. O modo completo verifica também as builds, os testes de diagnóstico e a cópia de saída. O manifesto original é prova da entrega e uma reexecução de medições pode produzir tempos e hashes novos. Preservar a entrega e usar outra pasta privada para uma auditoria que gere novas saídas.

## Reprodução por etapa

```powershell
Set-Location S:/Sant-VI-dev/engenharia/03a-submissao
$root=(Get-Location).Path
. ./env.ps1
Set-Location $root
./snapshot.ps1
python -B history.py
python -B waves.py
python -B strata.py
python -B dense.py
& "$root/progress.ps1" -Before
& "$root/validate.ps1" all
& "$root/extras.ps1"
Set-Location $root
python -B verify.py
```

env.ps1 confere a pausa, trava, pedidos da fila ng-c1 e processos ativos, usa baixa prioridade, temporários e destino no S, Cargo offline com um job e DRS somente leitura. Não fixa afinidade. As builds de validate.ps1 registram o commit de partida, rejeitam mudança de árvore e separam os runners de testes de produção e de sonda. As etapas plain, release e probe podem ser selecionadas isoladamente. O arquivo de preflight se refere à primeira versão da sonda. A compilação intermediária de testes em 5086eb3 foi descartada pela guarda de mudança de revisão após a revisão de código. Só vale a rodada em f8ebe4b.

* history.py usa intervalos e arquivos anteriores em modo leitura. waves.py faz uma segunda leitura sequencial em lotes com pausas, um arquivo por vez. Compara integralmente as somas dos comandos e os intervalos de tempo. strata.py publica os IDs pareados e desvios. dense.py usa os blocos e intervalos brutos de auditoria-32-20261212.
* progress.ps1 -Before usa a cópia imutável target/red-tests.exe do commit 8037484, anterior à correção. Cada processo deve falhar com retorno 101 e a assinatura exata do erro. Para regenerar esse runner só em reconstituição separada da revisão 8037484, aplicar env.ps1, executar build.ps1 test e guardar o executável larp_gpu indicado pelo Cargo como target/red-tests.exe antes da compilação corrente. O comando build original foi cargo test --release -j1 --offline --locked -p larp-gpu --lib --no-run. O executável em deps tem o mesmo nome entre revisões e nunca serve como prova vermelha depois da reconstrução.
* A reprodução positiva executa a mesma função isolada no runner atual. LARP_SUBMIT_AHEAD e LARP_OPT_RELEASE_HELD variam em 0/1. São globais por processo. Exercita a fila real, FenceRef, Wait, sinal externo, dois auxiliares simultâneos, FIFO do worker antecipado e lotes sem listas nativas. A rota normal entra no mesmo hold_parts de submit_cut depois da separação. A rota antecipada usa Ahead e o worker real com um cabeçalho sintético. Asserções cobrem a ordem de retirada, valor insuficiente, referências e destruição de fila retida. A ordem observada em CPU não prova execução de listas na placa.
* host::s03a_late_owner roda sozinho. Usa a linha real em estado settling, solta a última referência do chamador, observa a referência da linha, publica pelo caminho de produção e verifica o descarte. Nenhuma conclusão GPU é inventada.
* checks.ps1 deriva da suíte anterior com runner, fixtures e saídas independentes. O seed é copiado de 02-pso-r2/temp/seed32-catalog. Nenhuma leitura do cache vivo da instalação. Verifica 30 processos por nome e contagem, mais um processo de sincronização. O replay.py usa as entradas históricas da 02 R2 e as duas exportações frescas da 03A. Não executar o script original da 02, que escreve na pasta anterior.
* extras.ps1 compila ring_test.rs usando o próprio observador de produção diagnóstica e loader simulado. Os 288 itens cruzam três voltas de 96 posições. Confere posição, reuso, sequência, campos, hash errado e cursor inválido. O programa de identidade apenas calcula BLAKE3 de uma entrada local. sites.py valida a imagem, seis destinos e duas escritas de controle, sem gravar conteúdo do título. Essa prova não executa o loader nem os ganchos em jogo.
* test_analyze.py usa dados sintéticos. Testa apresentação atrasada das amostras GPU, ocorrência reutilizada com geração nova, três rotas de sinal, volta de valor, diferenças de posição e conteúdo, ausência de membro e de âncora, perdas e truncamento, escopos aninhados e postagem posterior ao enqueue, confirmação de flush e intervalos de escalonamento. Um erro anterior na saída por exceção deixava o iterador aberto no Windows. O fechamento explícito agora é exercitado no teste de item inconsistente.
* aa.py usa um processo novo por observação, arquivo exclusivo e saída com SHA-256, quantidade de linhas e perdas. Dez pares após um par de aquecimento, AB/BA alternados. Há A/A com writer inativo na build diagnóstica, desligado/ligado nessa mesma build e pressão concorrente da timeline comum em ambos os runners, além de dois ensaios de aninhamento. As 240 ondas sequenciais em cada execução de writer modelam oito lotes de 32, com três marcas por lista, um escopo por lote e um de fase. São 777 linhas por onda e fechamento. O tempo do emissor exclui a pausa a cada oito ondas, o flush, o descarte do escopo externo e a gravação final pelo thread de saída. O wall_us inclui pausa e flush. A rajada herdada usa 24 lotes de 11.949 linhas e seis threads. Conta perdas separadamente. São ensaios de infraestrutura e não equivalentes a lógica, driver ou partida.
* pressure.py repete a rajada após a ocorrência de perdas. Usa cópia independente do runner da entrada verificada por hash e os dois runners da candidata. Um aquecimento por braço, depois as seis permutações em ordem direta e inversa. Os totais gravados mais descartados têm de ser exatamente 286.776 por execução. O verificador lista as execuções a rejeitar. A contabilidade consistente não valida um rastro com perdas.
* verify.py compara com 56af841 e 0175fa2, confirma o escopo de arquivos, os controles anteriores por manifesto, identidade da build, ausência dos marcadores diagnósticos no binário comum, duas gerações independentes de 21 seleções, dois TSVs, replay, 177 substituições de shader e plano original, sem usar o plano de 34. O teste de limpeza de blobs não tem repetição silenciosa. Na falha capturar listagem dos remanescentes, distinguir as asserções de dados e o código de remoção do diretório. Só repetir remoção de diretório comprovadamente vazio.
* probe-build.ps1 é instrução para eventual artefato de diagnóstico da campanha futura. O destino diagnostic-target não substitui a candidata de produção. Ver COLETA.md.

Para selar uma nova reprodução própria depois de conferir todos os resultados, usar python -B manifest.py e depois python -B manifest.py --check. Não regerar o manifesto da entrega anterior. O conjunto contém material de diagnóstico privado e deve permanecer local.
