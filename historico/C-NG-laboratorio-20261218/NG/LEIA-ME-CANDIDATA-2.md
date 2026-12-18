# Sant-VI NG — Candidata 2 preliminar

## Antes da primeira partida

Com o jogo fechado e a fila liberada, abra **7-testar-coletor-sant-vi-ng-c2.cmd**. Confirme o UAC do PowerShell dedicado ao PresentMon e deixe a janela pequena da sonda visível até ela fechar. O teste passou quando a janela do launcher informar código **0**. O T0 com UAC ainda precisa ser feito nesta candidata.

Conecte o fone e confirme que o Windows está usando essa saída. Feche o navegador antes do trecho medido. Abra **5-jogar-sant-vi-ng-c2.cmd**. Ele pausa a fila e espera o trabalho atual terminar. Confirme o UAC do coletor quando aparecer e mantenha o jogo no contexto normal. Quando terminar de jogar, abra **4-liberar-fila.cmd** para retomar os testes.

O perfil principal pede Series S, DLSS Quality com preset M (720p → 1080p), DXR por hardware, FG e Reflex desligados, limite de 60 e cache DirectStorage de 4 GiB. O launcher principal usa o braço controle e começa com cache C2 próprio vazio. Cada partida recebe uma cópia independente do save-base de teste.

## Marcar o trecho

- **Ctrl+Shift+F7** no início do trecho dirigido.
- **Ctrl+Shift+F8** no fim. O som e o indicador no jogo confirmam cada marca.
- Feche o jogo pela janela e espere o launcher concluir a coleta. Os resultados ficam em **NG\dados\c2-b68233be6\medicoes**, com uma pasta por partida. Abra **config.json** para conferir o braço e a identidade do executável.

## Diagnóstico, comparação e retorno

Use **opcional-jogar-sant-vi-ng-c2-diagnostico.cmd** para a coleta detalhada. Para um A/B, com a fila já pausada, use o comparador **6-comparar-sant-vi-ng-c2.cmd** com **-Braco controle**, **-Braco c2-submit** ou **-Braco c2-swap** conforme o ensaio. **Controle** executa o pacote integrado com as políticas da C1, incluindo PSO **original**. Para voltar ao binário da C1, use o launcher indicado abaixo.

- **-Braco c2-pso** liga o manifesto de PSOs com journal v2, single-flight, namespace host e workers adaptativos.
- **-Braco c2-tudo** combina o manifesto com submit otimizado e swapchain ajustada à saída. O modo anunciado por DXGI permanece no padrão.
- **c2-pso** e **c2-tudo** usam caches próprios por braço e perfil. No primeiro boot, leem o histórico v1, as receitas e o DXIL da C1 como semente. Os blobs do driver, DirectStorage e imagens começam frios. O cache da C1 é somente leitura. Repita o mesmo braço para medir uma abertura morna. Confira o cache, as chaves enviadas e o binário no **config.json** de cada partida.

O manifesto ainda precisa de validação em jogo. Para comparar o efeito de uma mudança, use primeiro os braços individuais na mesma rota e registre o estado de cada cache.

Para voltar à Candidata 1, feche a C2 e abra **2-jogar-sant-vi-ng-c1.cmd**. Os resultados da C2 ficam no namespace próprio.

