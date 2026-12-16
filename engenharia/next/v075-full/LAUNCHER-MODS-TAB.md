# Sant Launcher · Mods da Sant-VI Next

Instalado em 15/12/2026 às 23h42 (São Paulo). O [executável](C:/Users/joaop/Projetos/Lancador/Sant%20Launcher.exe) estava fechado. A troca foi atômica no diretório do launcher. Nenhum processo foi encerrado. O GTA VI e o SantVi.exe permaneceram fechados. As capturas usam somente o launcher.

## Uso

- [Início / Jogar](mods-tab/telas/00-inicio.png) tem a sétima opção Mods apenas na Sant-VI Next. O mestre sempre inicia desligado. Page Up ou L2 desliga e Page Down ou R2 liga o perfil preferido. Q/E ou L1/R1 continuam escolhendo Meu save ou Save 70%. Os dois saves admitem os quatro estados. O modal e o progresso mostram o perfil, o atalho e os avisos de save pessoal e de conflito quando aplicáveis. O progresso usa a seleção despachada.
- [Resumo](mods-tab/telas/01-resumo.png) oferece mestre, perfil preferido, inventário e backup. O perfil é salvo em `perfil-mods.txt` na pasta do launcher. Escolher um perfil com o mestre desligado mantém a partida limpa. Troque de aba com Q/E, L1/R1, setas laterais ou mouse. Navegue com cima e baixo e confirme com Enter ou X. Esc ou círculo retorna à linha Mods.
- [Módulos](mods-tab/telas/02-modulos.png) lista DLLs e ASIs com e sem sufixo `.disabled`. A importação pelo diálogo nativo verifica o cabeçalho x64, rejeita colisões, a DLL reservada do VISF e o proxy XInput. Importações entram desativadas. A reativação exige segunda confirmação de confiança. A extensão e o cabeçalho não comprovam compatibilidade ou segurança. O Kerosene precisa de ViceHook.dll. O usuário pode desativar módulos sem exclusão.
- [VISF](mods-tab/telas/03-visf.png) edita os 11 switches de `config/mods.ini` em UTF-8 sem BOM por substituição atômica. Preserva opções desconhecidas. Telefone, Pester, Fappages e Solicitação podem afetar a carteira. Desligar o mestre não desfaz efeitos gravados. Os patchers de textura Pester e Mandy não fazem parte do perfil.
- [Packs](mods-tab/telas/04-packs.png) usa os manifestos reais e mostra nome, âncora, estágios e categorias descobertas. Os 14 packs contêm 135 clipes `.panim`. A primeira seleção personalizada publica cópias em `packs-ativos`. As seguintes movem cópias entre essa pasta e `packs-inativos`. O último pack não pode ser desligado. Os originais são preservados. As operações de arquivo usam a trava do launcher e verificam processos ativos.
- [Atalhos e diagnóstico](mods-tab/telas/05-atalhos.png) mostra F7/F9/F10, F8 ou R1 + esquerda e as teclas configuradas no VISF. Home abre o menu, End inicia, Delete muda câmera, PgUp/PgDn mudam estágio e Backspace encerra. O log só pode ser aberto quando existir. O conteúdo pode ser de outra sessão.

## Despacho e segurança

O modelo Rust separa o mestre da preferência. A seleção é encaminhada pelo [despachante](C:/Users/joaop/Projetos/Lancador/executar-procedimento.ps1) ao [script da Next](C:/Users/joaop/Projetos/Lancador/jogar-sant-vi-next.ps1) apenas em partida ou simulação. A configuração de vídeo e o catálogo permanecem separados. O [procedimento](C:/Users/joaop/Projetos/Lancador/procedimento.ps1) limpa as variáveis BBC e LARP herdadas na Next antes de aplicar o plano do filho. O [resolvedor](C:/Users/joaop/Projetos/Lancador/mods-next.ps1) revalida a assinatura do plano sob a trava antes de iniciar. A verificação da instalação usa hashes do par oficial Kerosene, da DLL do VISF e do [manifesto instalado](VISF-INSTALL.md), incluindo hashes dos packs selecionados. Outra versão do pacote oficial exige revisar esses hashes.

| Estado | Despacho | Meu save | Save 70% |
|---|---|---|---|
| Desativado | `LARP_NO_MODS=1`, sem diretório ou BBC. Independe da biblioteca. | [OK](mods-tab/meu-desativado.json) | [OK](mods-tab/70pct-desativado.json) |
| Kerosene v0.12.1-alpha | `mods-trainer` e módulos individuais ativos, sem BBC. Padrão legado de `-ModoMods ativado`. | [OK](mods-tab/meu-kerosene.json) | [OK](mods-tab/70pct-kerosene.json) |
| VISF v0.1.11-wip | `biblioteca-mods/visf/native` e as três chaves BBC para INI, teclas e packs. | [OK](mods-tab/meu-visf.json) | [OK](mods-tab/70pct-visf.json) |
| Combinado experimental | `biblioteca-mods/combinado` com o par do trainer, junção para Kerosene, DLL do VISF e as três chaves BBC. | [OK](mods-tab/meu-combinado.json) | [OK](mods-tab/70pct-combinado.json) |

Combinado exibe aviso de incompatibilidade funcional de Body Shape. Apenas a partida real cria a pasta após conferir as origens. Uma pasta existente divergente não é sobrescrita. Os testes secos não criaram a pasta combinada ou uma seleção de packs na instalação real. Os dois INIs do VISF mantiveram os hashes da instalação.

## Evidências

- [Rust](mods-tab-tests.log) passou 67 testes, sem falhas, ignorados ou filtros. Foram exercitados foco, clique, retorno, teclado, relatórios sintéticos DS4, alturas 580 e 810, perfis, argumentos, confirmação, gravação, colisões, módulos e packs temporários. Comando `cargo +1.98.1 test --offline --release --locked -j 7`.
- [PowerShell novo](mods-tab/mods-perfis.log) verificou a matriz real via `-Modo teste-seco`, fixtures de criação e reutilização do combinado, alterações após prévia, pasta estranha, ausência de host, DLL e packs, seleção customizada e caminho de clipe inválido. [Legado](mods-tab/mods-next.log), [saves](mods-tab/save-next.log) e [vídeo](mods-tab/video-next.log) passaram. A prova de saves registrou inventário pessoal preservado.
- As sondas de [desativado](mods-tab/probe-desativado.json), [Kerosene](mods-tab/probe-kerosene.json), [VISF](mods-tab/probe-visf.json) e [combinado](mods-tab/probe-combinado.json) executaram exclusivamente pwsh inerte sob Executar-Passagem com variáveis conflitantes. As mensagens genéricas de runtime no log são dessas sondas. Os JSONs da primeira rodada foram gravados na pasta de evidências da CNF por uma colisão de nomes no teste, movidos para S e regenerados diretamente em S após a correção.
- [Comparação](mods-tab/comparacao.json) das onze capturas de Configurações a 920 × 580 com os mesmos dados, pelas versões anterior e nova. Todos os PNGs coincidem byte a byte. [Recursos](mods-tab/icone.json) conferidos no EXE, com sete imagens ICO idênticas e PNG incorporado. Para capturar apenas o início e as cinco abas, use `--capturas <diretório> --somente-mods` com a Next selecionada.
- [Build](mods-tab-release.log) por `cargo +1.98.1 build --offline --release --locked -j 7` com dois avisos anteriores de código sem uso. O diretório temporário `S:\Sant-VI-dev\engenharia\next\temp\target-launcher-mods-tab` foi removido e sua ausência foi confirmada.
- [Backup e hashes](backup-sant-launcher-pre-mods-tab/sha256.json) do executável, fontes e scripts. SHA-256 anterior `0AFB70FAAF8B739ED0600ACEBC881981E33F51774823EDC1D3D9D5E5D5A37C92`. [Instalação](mods-tab/instalacao.json) e build com SHA-256 `66AE3B93825A07F23EF5197113D1406616077C604812481FAE960C037A7BE662`.
- [Hashes finais](mods-tab/sha256-final.json) de settings.rs `2309610F02469BDFB6DB79B6774047C64B8E558C0CD950902A0B978C55508F43`, PNG `65B444DA185EE00E2BE03F55367662496EC145FBFA94F129FD51E93368EA87EA` e ICO `5778BA6DBA0B9BF40CFF6E885ADE1ABE90C7A328331739A3119C64C5C427A1CF`. main.rs e build.rs também mantiveram os hashes anteriores.

## Limites

Não houve teste com controle físico, abertura de menus em jogo, carregamento de DLLs do jogo, medição de desempenho ou prova de compatibilidade do Body Shape. O escopo de gestão cobre os pacotes instalados e a importação individual. O ciclo completo de instalação, atualização e reversão de ZIPs e os comandos administrativos propostos no parecer continuam fora desta entrega. Nenhuma gravação foi feita em bin, settings.ini, saves reais, cache de partida ou arquivos originais do GTA VI.
