# Sant-VI Next · HUD e F10

Instalado em 14/12/2026, revisão local e85be237c220e82423ff42d78a34ac4f590401d2, branch sant/hud-f10. [Backup verificado da ea02f1b6](backup-ea02f1b6/index.json) e [inventário adicional](backup-ea02f1b6/extra.json).

**Ação antes da primeira partida** — executar uma vez como administrador o arquivo Configurar Shader Heap NVIDIA (Admin).cmd na pasta da Next. O teste SantVi.exe nvprofile retornou 2 porque a sessão é comum e o driver não encontrou perfil para o novo nome. DRS idêntico antes e depois. Abrir o Sant Launcher normalmente depois de confirmar o código 0 do configurador. A rotina de abertura do jogo continua com a escrita de perfil desativada.

## Entrega

- Binário SantVi.exe instalado no lugar de vodka.exe. Atalho do pacote, inicializador, catálogo, capacidades, despachante e guardas de processo atualizados. O assistente de vídeo e a validação do PID aceitam os dois nomes para a Next. Preservados o nome Sant Launcher.exe e o recurso sant-launcher.ico.
- F9 alterna desligado, compacto e detalhado. O painel usa o compositor existente com alpha pré-multiplicado. Fundo cinza-carvão de alpha 170/255, nome e selo FG neutros. O contador base mede o jogo. FG indica o total apresentado informado pela rota de apresentação, incluindo a interpolação. Sensores consultados a 1 Hz no worker e painel renovado até 4 vezes por segundo. A leitura NVML usa a primeira GPU NVIDIA desta máquina.
- F10 e Sant Launcher usam o mesmo settings.ini da instância sant-vi-next. A configuração pessoal foi preservada byte a byte. A partir do launcher, as opções de vídeo vêm do INI. A resolução e a inicialização do gerador, upscaler, RR e Warp pedem reinício. O menu indica os ajustes ao vivo ou com reinicialização do renderizador. O launcher relê o INI ao voltar da partida ou ao recarregar. Conflitos com rascunhos na mesma chave favorecem a edição do jogo. O atalho standalone continua usando perfil e dados próprios.

## Verificações

- [Suíte final](logs/suite.log) com 793 aprovações. [Teste de ida e volta do INI](logs/ini.log), [comparação com o leitor do launcher](logs/verify-ini.log), [sensores físicos](logs/sensors.log), [alpha e rasterização](logs/hud.log) e seis verificações adicionais de RT, variantes de mesh e retenção de referências. A limpeza da pasta temporária de um teste de escrita falhou intermitentemente com erro 145 do Windows. O teste isolado e a execução final da suíte passaram.
- [Sant Launcher](logs/launcher-tests.log) compilado e instalado com 37 testes aprovados e o [teste isolado](logs/launcher-isolated.log) aprovado à parte. As duas rotas do launcher e o atalho standalone passaram em modo seco.
- [Conferência final](logs/verified.json) de 105.875 arquivos com SHA-256 idênticos antes e depois. Índice com 94.511 vínculos, todos com arquivo de destino. Ambos os testes do leitor reconheceram a identidade anterior e rejeitaram adulteração. Tradutor do título, shaders de substituição, assinaturas de raiz e chaves dos blobs preservados.
- O teste de desenho em CPU usou dados sintéticos. A validação foi offline. O custo de GPU e a eventual compilação de pipelines inéditos ou internos do driver na primeira partida dependem de medição em jogo.
