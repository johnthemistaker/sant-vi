# Sant-VI 3.2 • protocolo privado

A revisão de uso permanece em [manual-97d2813](C:/Sant-VI-dev/manual-97d2813). A nova [bancada](Validar) está isolada em S:. O executável em B é de engenharia e não é um atalho para o progresso pessoal. O kit usa uma cópia do save da travessia de referência. Nada é sincronizado de volta. Não foram feitos boot, preload, instalação, captura ou reprodução em jogo nesta etapa.

## O que foi verificado sem jogar

- [Build](build32.ps1) compila e testa com um job, prioridade ociosa e afinidade limitada. O modo check usa o runner do commit atual. Os testes selecionados não criam dispositivo gráfico.
- [Prévias](menu-v3/gerar-previas.py) compila o renderizador Rust com serviços simulados. Use Python 3.12 com Pillow e o rustc da versão 1.98.1 do projeto. O programa apenas converte os pixels PPM para PNG, sem reescalar ou acrescentar fundo.
- [Projeção](project32.py) lê os arquivos de seleção e os intervalos de B1, B2 e CPU. Executar na pasta deste documento após o teste do catálogo. O script mantém os dados originais separados dos resultados.
- [GPU](gpu32.ps1) compila apenas o runner do tradutor experimental, chama o validador DXIL em CPU e guarda resultados separados por variante. O ramo experimental não fornece o executável da candidata.
- [Auditoria](seal32.py) verifica arquivos e hashes e reconstitui as árvores Git em índice privado. O [verificador](Validar/Validar.ps1) sem argumentos confere a integridade e reproduz apenas o reconhecimento sobre capturas antigas. Não envia comandos nem inicia um título no modo Offline.

## Configurações congeladas

| Braço | Executável | Preparação S32 | Referências COM | Política de blocos | Uso |
|---|---|---:|---|---|---|
| A | 97d2813 | Sem | Original | Original | Controle de uso |
| B0 | 5c6e86d | Sem | Original | Original | Isolar a troca de build e de interface |
| PSO | 5c6e86d | Até 640 | Original | Original | Medir seleção e tempo de abertura |
| CPU | 5c6e86d | Sem | Cache de oito entradas | Original | Medir a tradução das listas |
| B | 5c6e86d | Até 640 | Cache de oito entradas | Original | Candidata combinada |
| Mem | 5c6e86d | Sem | Original | Preferência por bloco frio | Somente pesquisa |
| Trace | 5c6e86d | Até 640 | Cache de oito entradas | Original | B com primeiro uso, passes, limiar de 2 ms e Timeline V2 |

Todos usam Series X, 40 FPS configurados, 1080p, DLSS Quality K, Full, luz alta, reflexos médios e RT. FG e RR desligados. Os controles de qualidade, waits de draw e dispatch, variantes quad, tabela staged, alias tiled e blocos de 64 MiB permanecem iguais. O perfil-base é o 01 da 3.1, com REFILL, COPY_ORDER e WATCH_SWEEP. WATCH_BATCH, FIT, COPY_ISLANDS e o seletor antigo de famílias permanecem desligados. O mesmo arquivo resident.s3 com 3.926 pares é usado em A e B.

## Validação futura em janela autorizada

O kit foi projetado para ser copiado por inteiro para um diretório novo em C, incluindo a semente e o suporte. O caminho de execução previsto é C:\Sant-VI-dev\Validar-5c6e86d. O modo de jogo recusa execução a partir de S:. Não substituir o pacote manual existente. Os modos Manual e Replay exigem seleção explícita. Replay conduz o percurso por entradas e marcos locais, somente em janela de uso exclusivo autorizada. Não deixar tarefas na fila após a janela. Foco perdido, cenário errado ou obstáculo invalidam a comparação. Usar supervisão e o teste de espaço incorporados. O processo precisa abrir com conta Windows normal e o driver de referência deve ser conferido antes de comparar. Não alterar os perfis do driver.

1. Conferir os hashes e a saída da verificação Offline. Usar uma extração nova por processo. A semente é a da bancada anterior com o mesmo estado inicial entre os braços, incluindo o diário congelado. O catálogo de pesquisa de 88.579 linhas provém do recorte pessoal posterior e não foi enxertado no cache da bancada. Não juntar os dois conjuntos nem usar o save pessoal nos contrastes.
2. Começar por A e B no mesmo percurso. Se ambos forem válidos, repetir em ordem BA e medir A/A para separar dispersão. Uma segunda passagem no mesmo cache de processo criaria aquecimento assimétrico. Os caches globais do driver devem permanecer intactos. Registrar a ordem, o tempo até liberação do menu e o tempo até o 3D.
3. Manter os painéis fechados durante a cronometragem. Usar separadamente F9 duas vezes para conferir barra e painel, e F10 para imagem, edição, bloqueio, vínculos e retorno. Verificar legibilidade, input, captura de teclas, dispositivos, HDR quando aplicável e a atualização de telemetria. Confirmar em log resolução real, DLSS K, FG/RR e perfil.
4. Separar menu, deque, aproximação da oficina, caixa elétrica, palmeiras, NW 3rd Ave, pilares e curva de saída do viaduto. Conferir mudanças de cenário, streaming e sequência de marcos. Manter congelamentos nos intervalos medidos. Analisar perda de foco também no recorte bruto. Não atribuir à opção testada as diferenças entre deslocamento e uma cena parada.
5. Comparar quadros por tempo total, p50/p95/p99 e máximos, pausas acima de 100, 500 e 1.000 ms com e sem espera sobreposta, criação com ou sem blob, início efetivo de trabalho, prontidão no primeiro uso, CPU, tempo de fila gráfica e lacunas de envio. O resumo automático do kit usa registros de stall. Para pausas curtas, cruzar a união dos S3 wait, com limiar de registro de 2 ms, sem somar threads.
6. Comparar DXGI do processo e orçamento simultâneo, amostras acima do alvo de 1/16, memória compartilhada e VRAM global por NVML. Observar os sensores a 250 ms. Para atribuição, separar PSO e CPU de B0. Trace é diagnóstico, sem misturar com a média do perfil normal. Não lançar o braço de memória como padrão.
7. Validar também uma rua inédita, um percurso longo e a equivalência de reflexos, sombras, texturas, geometria e RT nos marcos. Sem promoção se houver regressão visual, perda de trabalho, bloqueio, aumento não justificado de abertura ou de pressão de memória. A volta ao controle é pelo atalho anterior da 97d2813. A bancada não sobrescreve o progresso anterior.
