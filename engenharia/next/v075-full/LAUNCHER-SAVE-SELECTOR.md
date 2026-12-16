# Sant Launcher • seletor de save da Sant-VI Next

Instalado em 15/12/2026 às 23h04, horário de São Paulo. O launcher estava aberto no início e fechado na publicação. Nenhum processo foi encerrado. O GTA VI e o runtime não foram iniciados.

## Uso

- Cada abertura começa em **Meu save**. Em Início / Jogar, clique na opção ou use Q/E no teclado, L1/R1 no DualShock 4 e LB/RB no Xbox. A escolha vale para a Next durante esta sessão do launcher.
- O perfil recebe destaque no seletor, na confirmação de partida e na tela de execução. A tela de execução guarda a escolha enviada ao script.
- Com **Save 70% · isolado** selecionado, use **Restaurar save 70% limpo**, R ou quadrado, e confirme a restauração. A árvore de teste anterior fica arquivada como `anterior-70pct-<GUID>` ao lado da pasta ativa. Esses arquivos ficam disponíveis para recuperação e não entram na rotação de backups.
- Os comandos de abrir saves e fazer backup respeitam a escolha. As cinco cópias manuais mais recentes de teste ficam em `backups-70pct`, separadas das pessoais.

## Dados e segurança

A base da Next é `C:\Users\joaop\Projetos\Sant-VI\forks\sant-vi-next`. O catálogo continua apontando para `data`. A junção pessoal em `data\7952987A\saves` permanece intacta. O perfil de teste altera somente o diretório de dados do ambiente após conferir o catálogo e usa `data-save-70pct\7952987A`. A preparação inicial foi realizada com o modo dedicado `preparar-70pct`.

O script `jogar-sant-vi-next.ps1` aceita `-PerfilSave meu` por padrão e `-PerfilSave 70pct`. O despachante `executar-procedimento.ps1` encaminha a opção. Uma condição em `procedimento.ps1` exclui a sessão de teste da sincronização de galeria nas duas pontas da partida. O backup de teste recebe a raiz isolada e destino próprio. Outros perfis preservam o fluxo anterior.

O auxiliar `save-next.ps1` usa o modelo de `laboratorio\Larp-agua\data-modelo-70pct\7952987A` e recorre a `saves\7952987A - 70 percent.zip` se necessário. A seleção inicial e a restauração validam o inventário SHA-256 de 16 arquivos de saves e storage, incluindo Player e SARC0000. A cópia usa uma pasta temporária própria. Junções, links simbólicos e hard links no destino são recusados. Com saves existentes, a preparação preserva o progresso e repõe a galeria se ausente. O INI é copiado integralmente em um único sentido e validado a cada lançamento. Mudanças feitas dentro da sessão de teste no INI isolado são substituídas na próxima sincronização.

O modo seco não grava os dados nem inicia o jogo. Ambos os planos mantêm `LARP_CACHE_DIR=C:\Sant-VI-dev\Sant-VI-Next\partida\cache` e `LARP_NEXT_INI=1`. O manifesto anterior e a pasta de shaders estavam presentes. O marcador de preparação da época atual estava ausente nos dois planos, portanto `cacheShadersPreparado=false`. O cache foi preservado. Reutilização efetiva e eventual atualização do manifesto dependem de uma sessão real.

## Validação

- `cargo +1.98.1 test --offline --release --locked -j 7` passou com 57 testes, zero falhas e zero ignorados. A interface foi exercitada em egui sem janela, inclusive em 920 × 580. A navegação foi simulada. Não houve teste físico com o DualShock 4.
- `tests\video-next.tests.ps1` e `tests\save-next.tests.ps1` passaram. Foram testados o padrão sem parâmetro, `-Seco`, `-Modo teste-seco` nos dois perfis, os argumentos e as configurações. Uma instância descartável cobriu preparação, sincronização do INI, progresso, recuperação de storage, reset, rejeição de links, modelo alterado e ZIP.
- A instalação real do perfil de teste tem 17 arquivos, incluindo o INI idêntico ao de origem. A conferência dos 37 arquivos da árvore pessoal antes e após a preparação não encontrou diferenças de caminho, tamanho, data de modificação ou SHA-256. O índice da galeria e o INI pessoal também permaneceram inalterados.
- `cargo +1.98.1 build --offline --release --locked -j 7` concluiu com dois avisos de código sem uso preexistentes. O build e os testes usaram `S:\Sant-VI-dev\engenharia\next\temp\target-launcher-saves`, removido após validar a publicação.
- A publicação substituiu atomicamente `C:\Users\joaop\Projetos\Lancador\Sant Launcher.exe`. Nome, sete imagens do ICO e PNG incorporado conferidos. O fonte da tela Configurações é idêntico ao backup. Nenhuma edição em `app\build.rs` ou `app\assets`.

## Evidências nesta pasta

- Originais e hashes em [backup-sant-launcher-pre-saves](backup-sant-launcher-pre-saves/sha256.json), incluindo cópia dos fontes e hashes adicionais em `sha256-extras.json`.
- SHA-256 anterior do executável `FE618C7BA94485F863BED826EFFAC6D3DE7C37A967F0C6FF0345B4D5EE0D5225`.
- SHA-256 instalado `84BBF34F01DCA338A5FA5B0401B6497D904A62487C746C6C804080C78095A958`.
- [Instalação](launcher-save-install.json), [hashes finais](launcher-save-sha256.json), [preparação](launcher-saves-preparo.json), [testes Rust](launcher-tests.log), [build](launcher-build-release.log) e [testes PowerShell](launcher-saves-powershell.log).
- Planos de execução para [Meu save](launcher-save-dry-meu.json) e [Save 70%](launcher-save-dry-70pct.json).
