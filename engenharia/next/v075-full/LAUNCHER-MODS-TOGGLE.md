# Sant Launcher • Mods / Trainer na Sant-VI Next

Instalado em 15/12/2026 às 23h23 (São Paulo). O launcher estava fechado. A publicação foi feita com substituição atômica no mesmo diretório, sem encerrar processos. O GTA VI e o SantVi.exe não foram iniciados.

## Como usar

Em **Início / Jogar**, o seletor **Mods / Trainer** fica logo abaixo do save. O launcher abre com **Meu save** e **Desativado**. A escolha vale enquanto o launcher permanecer aberto e não é gravada em perfil ou INI.

- Clique em **Desativado** ou **Ativado (Kerosene)**. Use Page Up para desativar e Page Down para ativar. No DualShock 4, use L2 e R2, respectivamente. No Xbox, use LT e RT.
- Q/E e L1/R1 continuam selecionando **Meu save** e **Save 70% · isolado**. O atalho de restauração do save de teste foi mantido.
- As quatro combinações são permitidas. O modal exibe um aviso apenas ao combinar o trainer ativo com o save pessoal. **Confirmar e jogar** permanece disponível.
- A confirmação e a tela de execução mostram o estado, a pasta e a indicação de F8. A execução guarda a escolha despachada. O INI do Kerosene instalado indica `menu_key=F8`.
- Em **Saves e Cache → Cache e Manifesto**, use **Abrir pasta de Mods / Trainer**.

## Integração

O launcher envia `-ModoMods` em partida e simulação. O despachante `executar-procedimento.ps1` encaminha esse parâmetro para `jogar-sant-vi-next.ps1`. O novo auxiliar `mods-next.ps1` aplica a escolha após a validação do catálogo e antes da montagem dos planos de vídeo. Ações de backup e restauração continuam independentes da presença do trainer.

- Sem argumento ou com `-ModoMods desativado`, o plano define `LARP_NO_MODS=1` e omite `LARP_MODS_DIR`.
- Com `-ModoMods ativado`, o plano omite `LARP_NO_MODS` e define `LARP_MODS_DIR=C:\Sant-VI-dev\Sant-VI-Next\mods-trainer`. Pasta ausente ou sem arquivos .dll ou .asi no nível superior gera erro antes do lançamento.
- A rotina existente `Executar-Passagem` limpa as variáveis LARP_* herdadas e sobrepõe as variáveis do plano ao montar o ambiente filho. Não houve alteração no carregador nativo ou em `procedimento.ps1`.
- O fluxo preexistente de preparação do save de teste segue copiando o INI pessoal para a instância isolada nas partidas reais. O seletor de mods não escreve no INI.

## Validação

- [Testes Rust](launcher-mods-tests.log) com `cargo +1.98.1 test --offline --release --locked -j 7` passaram com 62 sucessos, zero falhas e zero ignorados. Foram exercitados cliques e Page Up/Page Down em egui a 920 × 580, relatórios sintéticos de controle, argumentos de partida e simulação, aviso, confirmação até a etapa prévia ao despacho e estado exibido na execução.
- [Testes PowerShell](launcher-mods-powershell.log) de mods, saves e vídeo aprovados. Casos temporários cobriram pasta ausente, vazia, extensões inválidas, diretório com nome de DLL e arquivos .DLL ou .asi. Os seis planos abaixo usaram a instalação real, com Kerosene.asi e ViceHook.dll presentes e variáveis conflitantes herdadas.
- Meu save passou em [padrão](launcher-mods-meu-padrao.json), [desativado](launcher-mods-meu-desativado.json) e [ativado](launcher-mods-meu-ativado.json).
- Save 70% passou em [padrão](launcher-mods-70pct-padrao.json), [desativado](launcher-mods-70pct-desativado.json) e [ativado](launcher-mods-70pct-ativado.json).
- Dois processos PowerShell inofensivos receberam os planos com a mesma lógica de limpeza de ambiente. As sondas [desativado](launcher-mods-probe-desativado.json) e [ativado](launcher-mods-probe-ativado.json) confirmaram a ausência da variável oposta.
- Os inventários [antes](launcher-mods-antes.json) e [depois](launcher-mods-depois.json) coincidem em 245 arquivos, incluindo bin, saves pessoais, INIs dos dois perfis, Configurações, build.rs e ícones. A junção pessoal conservou tipo, destino e data de modificação. SHA-256 dos inventários `3828CE90D514BDAFC632B272877CF18C430561308A86FFA6DAE386913ED2A04A`.
- A validação foi offline. O controle físico, a abertura do menu F8 e o carregamento ou a ausência efetiva de módulos dentro do jogo não foram testados.

## Publicação

- [Build release](launcher-mods-release.log) com `cargo +1.98.1 build --offline --release --locked -j 7`. Dois avisos preexistentes de código sem uso. A pasta `S:\Sant-VI-dev\engenharia\next\temp\target-launcher-mods` foi removida após verificar a instalação.
- [Backup prévio dos originais](backup-sant-launcher-pre-mods/sha256.json) com SHA-256 do executável `84BBF34F01DCA338A5FA5B0401B6497D904A62487C746C6C804080C78095A958`.
- [Instalação verificada](launcher-mods-install.json) em `C:\Users\joaop\Projetos\Lancador\Sant Launcher.exe`. SHA-256 do build e do instalado `0AFB70FAAF8B739ED0600ACEBC881981E33F51774823EDC1D3D9D5E5D5A37C92`.
- Nome Sant Launcher, sete imagens do ICO e PNG incorporado conferidos com o [verificador de recursos](launcher-mods-verificar-icone.py). [Hashes finais](launcher-mods-sha256.json).

