# VISF no Sant Launcher | parecer de integração

15/12/2026, São Paulo · auditoria estática, sem executar GTA VI, DLLs, ASIs, instaladores ou patchers. As únicas gravações do trabalho são deste relatório. Os arquivos remotos foram lidos em memória. As propostas de UI, CLI e armazenamento abaixo ainda não estão implementadas.

## Decisão

**Viável para ensaio com o carregador nativo da Next.** Importar apenas `bin/bbc_mods.dll` do ZIP para uma pasta de mods ativa externa a `bin`. Entregar os packs e INIs por variáveis do processo. O caminho direto existe na própria DLL. Dispensar o proxy XInput, o BBC Mod Manager e os dois patchers no perfil padrão. O VISF carrega independentemente de ViceHook.

**Separar os perfis Kerosene e VISF por padrão.** Podem ser descobertos na mesma pasta, mas a v0.12.1-alpha do Kerosene exige rotinas de esqueleto intactas que a v0.1.11-wip do VISF altera. O início conjunto é incerto e o Body Shape completo é incompatível com esses hooks. Manter ambos instalados, com seleção para a próxima partida. Tratar eventual combinação como experimental e avisar antes, sem trocar ou proibir o save pessoal.

**O desligamento geral precisa impedir a carga.** `LARP_NO_MODS=1` é efetivo no carregador nativo. Não controla um proxy encontrado pelo Windows, texturas já modificadas ou saldo que o jogo salvou. Ausência de código VISF no processo desligado é uma meta verificável. Não há medição de custo nem garantia de reversão de todos os efeitos da partida.

## 1. Identidade e evidência

- [fxceless/VISF](https://github.com/fxceless/VISF), **VI Sex Framework**, projeto adulto experimental de animação em pares e interações nativas de GTA VI para LARP e VODKA. Conta do proprietário e autor da release **fxceless**. Repositório público criado em 12/12/2026 às 00h40 UTC. `gh repo view`, `gh release list` e `gh api` mostraram uma branch `main` e 12 releases desde v0.1.0-wip.
- [Última release v0.1.11-wip](https://github.com/fxceless/VISF/releases/tag/v0.1.11-wip) publicada em 15/12/2026 às 21h54min37s UTC, marcada Latest, sem a flag prerelease. O título e as notas continuam indicando trabalho experimental. Tag anotada `da71ffb0231e200c94f3d0177de0be026f53ff83` resolvida para o mesmo [commit de main](https://github.com/fxceless/VISF/tree/272fed7b5512cee3d87296a97277dd7fcf7c0e71), `272fed7b5512cee3d87296a97277dd7fcf7c0e71`. [Histórico](https://github.com/fxceless/VISF/blob/v0.1.11-wip/CHANGELOG.md) e [README da versão](https://github.com/fxceless/VISF/blob/v0.1.11-wip/README.md).
- [Licença](https://github.com/fxceless/VISF/blob/v0.1.11-wip/LICENSE) GPL v3, `GPL-3.0-or-later` no README e nos manifestos. O ZIP não inclui o arquivo LICENSE. Registrar proveniência e apontar para a licença e fontes da tag. Preferir importar do upstream, sem incorporar código à UI nem redistribuir o acervo pela aplicação.
- Rust 2024 para Windows x86-64. [Raiz bbc-mods](https://github.com/fxceless/VISF/blob/v0.1.11-wip/Cargo.toml) e [loader](https://github.com/fxceless/VISF/blob/v0.1.11-wip/loader/Cargo.toml) 0.1.0, [payload](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/Cargo.toml) e [intimacy](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/Cargo.toml) 0.1.11. Há ferramentas Python de autoria e conversão, dados de rigs e dois projetos Rust independentes para texturas. [CI Windows](https://github.com/fxceless/VISF/actions/runs/49656599424) verde no commit, com [build dos dois módulos e testes do núcleo e patchers](https://github.com/fxceless/VISF/blob/v0.1.11-wip/.github/workflows/ci.yml). Há binários prontos. Para produzir só a DLL direta, a partir da tag em árvore separada, `cargo build --release --manifest-path payload/Cargo.toml`. O manifesto da raiz sozinho não gera o pacote completo. Não reproduzi o build nem provei equivalência das DLLs com a fonte.

### Inventário da [release](https://api.github.com/repos/fxceless/VISF/releases/tags/v0.1.11-wip)

| Artefato | Bytes | SHA-256 |
|---|---:|---|
| VISF-v0.1.11-wip.zip | 24.322.802 | `87cd2859131ea134b83b0d95aabc44955c53babb7fcf9e7993207909b2ee40f9` |
| ↳ bin/bbc_mods.dll | 1.476.608 | `d146b37a32076634a6310d085c4251137da9607698f02e9ac8aa94c939573db9` |
| ↳ bin/xinput1_4.dll | 145.920 | `4301a201ec73acc078d0a92df7f6df929b24d09230f2e478a13e4e5448b44556` |
| Pester-UI-Patcher.exe | 4.356.096 | `ee85dcf59d67cd6dc03640b7298596e2673055f3e3d81d9d35d1cc15c3634403` |
| Mandy-Areola-Patcher.exe | 493.568 | `671b0a44bc8a55b892dc0bb5eff9d1193abde6807bd35e0955f33203d4651cc4` |

ZIP conferido pelo digest da API, CRC íntegro, 153 entradas, 90.983.667 bytes expandidos. DLLs conferidas dentro do ZIP, ambas PE AMD64, dependem do runtime VC++ e UCRT. Hashes dos EXEs separados vieram da API, sem baixar ou executá-los. Um hash confirma identidade com o artefato consultado, sem certificar segurança. Árvore Git recursiva não truncada, 73 arquivos textuais, 135 PANM e um banco binário de arte do patcher. README.txt e CHANGELOG.md do ZIP correspondem à tag após normalizar quebras de linha. Os 14 manifestos coincidem semanticamente e os 135 clipes são byte a byte iguais aos do Git, sem referências duplicadas, faltantes ou órfãs. Nenhum plugin ASI, gerenciador, INI pré-configurado ou EXE no ZIP.

## 2. Recursos efetivos

Confronto do [README, linhas 14–75](https://github.com/fxceless/VISF/blob/v0.1.11-wip/README.md#L14-L75), notas, [módulos do núcleo](https://github.com/fxceless/VISF/tree/v0.1.11-wip/mods/intimacy/src) e dados. São capacidades documentadas e implementadas, ainda sem teste funcional nesta máquina.

- Motor de poses para dois atores, transição entre estágios e packs compatíveis, velocidade, alinhamento individual e conjunto, altura, rotação e reposicionamento. Ajuste ao piso, limites e veículos, correções de cabelo, física corporal, rig, expressões faciais, áudio VOFX compartilhado, remoção e restauração de roupas. Câmera normal, órbita livre, duas perspectivas dos participantes e close cinematográfico. Notificações opcionais, prompts, diálogos, ícones de controle e menu de pausa nativos. Suporta teclado, mouse e controle. Não traz overlay gráfico externo.
- Jason e Lucia, com reconhecimento de Mandy e Vicki quando já houve troca de modelo. Escolha contextual de parceiro, interação rápida e repetição, mobiliário em 15 residências, paredes, bancos de veículos parados, carroceria de picape, capô, porta-malas e laterais. O número de casas é o declarado pelo autor. [Seleção por tipo de superfície e protagonista](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/lib.rs#L477-L529).
- Integração com Pipework (`COM_KBOS_NEIGHB`), escolha de diálogo e retorno à missão. Após a missão, Mandy nos Contatos e WhatUp! de Jason. Lucia tem seis contatos masculinos de história. Pester oferece 20 perfis para Jason e 12 para Lucia, com navegação, match e encontro gratuito via WhatUp!. Fappages oferece dez perfis por protagonista, com agendamento e cobrança. Encontro na residência ou em ponto de busca, GPS, acompanhante a pé e em veículo. Um acompanhante por vez. Apps de exploração livre ocultados durante missões, mensagens de texto, histórico de matches transitório.
- Nesta release, dança em poste e na rua, abordagem de cliente, negociação, viagem e pagamento no jogo para Lucia e modelos femininos compatíveis. Valores anunciados de $200 ou $350. O autor alerta para problemas de alinhamento em carros pequenos e movimentos ainda em ajuste. A proteção de desaparecimento de pedestres e carros utiliza hooks adicionais. Retratos personalizados da edição masculina de Pester e expansão das combinações de parceiros continuam no [roadmap](https://github.com/fxceless/VISF/blob/v0.1.11-wip/README.md#L146-L175).
- [Ferramentas de autoria](https://github.com/fxceless/VISF/blob/v0.1.11-wip/tools/intimacy/README.md) para rigs, Blender/GLB, conversão e geração de packs. Não são dependências de execução. O BBC Mod Manager é [outro projeto](https://github.com/fxceless/bbc-mods), dispensável na Next.

| `anchor_type` real | IDs e quantidade de estágios no ZIP |
|---|---|
| bed | mandy_bedroom_core 11, billyy_extended 8, crib_bed_extra 10, lucia_pleasure_bed 14, lucia_femdom_riding 12 |
| couch | crib_couch 10, lucia_furniture_pleasure 8 |
| chair | crib_chair 10 |
| table | crib_table 12, lucia_table_pleasure 6 |
| wall | public_wall 12, lucia_wall_pleasure 6 |
| car_front / car_rear | car_front 8, car_rear 8 |

Usar o [manifesto de cada pack](https://github.com/fxceless/VISF/tree/v0.1.11-wip/packs) para preencher a UI. `lucia_furniture_pleasure` declara `couch`, apesar do texto também citar cadeiras. Alertar se a seleção deixar alguma categoria descoberta.

## 3. Acoplamento ao SantVi.exe e prova local

O [procedimento manual upstream](https://github.com/fxceless/VISF/blob/v0.1.11-wip/README.md#L98-L114) usa duas DLLs ao lado do executável e `mods\intimacy\packs` na raiz. O [proxy xinput1_4.dll](https://github.com/fxceless/VISF/blob/v0.1.11-wip/loader/src/lib.rs#L378-L478) encaminha XInput ao sistema, carrega o payload e procura outras DLLs em `mods` e `bin\mods`. O PE local importa XInputGetState e XInputSetState. Esse proxy poderia executar mesmo com mods desligados e tem o mesmo nome de outro proxy, diferente, do pacote Kerosene. **Não instalar nenhum dos dois proxies.**

A alternativa de [inicialização direta](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/self_bootstrap.rs#L1-L10) está implementada no próprio `bbc_mods.dll`. O binário exporta `DllMain` e `bbc_mod_init`, sem dependência de ViceHook. O [carregador local](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/mods.rs:68) abre DLLs antes da imagem do jogo, via [main.rs](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/main.rs:346). Procura primeiro `LARP_MODS_DIR` e depois `bin\mods`, sem recursão, ordena por caminho e elimina nomes repetidos sem diferenciar caixa ASCII, inclusive se a primeira carga falha. Havendo ViceHook carregado, deixa as ASIs vizinhas para ele. Se o host falhar, tenta abri-las diretamente. Não prometer ordem arbitrária nem que selecionar só uma pasta elimina outras fontes.

1. [DllMain](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/self_bootstrap.rs#L286-L298) evita dupla inicialização se encontrar o marcador `bbc_loader_active` do proxy e exclui `vodka-launcher.exe` e `bbc-mod-manager.exe`. Não exige `vodka.exe` nem `larp.exe` para carregar. Observa a chamada `LoadLibraryExW` do host e identifica a imagem por PE, tamanho, entrada e TLS. A [Next mapeia a cópia preparada](S:/Sant-VI-dev/engenharia/next/src/crates/larp-loader/src/windows.rs:54) por essa API antes do redirecionamento de TLS. O nome [larp-image-*.dll](S:/Sant-VI-dev/engenharia/next/src/crates/larp-loader/src/prepare.rs:29) também atende ao critério de localização observado no ViceHook.
2. Antes da entrada do título, o [bootstrap](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/self_bootstrap.rs#L208-L284) restaura a entrada e testa o primeiro byte de `RVA_TEXT_LOOKUP`. Se já encontrar `E9`, pula a inicialização. Caso contrário chama [bbc_mod_init](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/lib.rs#L27-L65) uma vez, instala núcleo e Mod Settings. O VISF escreve na memória do processo, sem montagem RPF, VFS ou substituição de executável.
3. **Segunda busca independente** na rota direta. Depois do próprio núcleo, o VISF enumera e carrega `C:\Sant-VI-dev\Sant-VI-Next\mods\*.dll`, exceto o próprio nome, e chama `bbc_mod_init` onde existir. Uma DLL sem esse export já executou seu DllMain. Essa pasta é diferente de `bin\mods` e de `mods-trainer`. Não há filtro por lista do launcher. Reservar a raiz `mods` sem DLLs e verificar também `bin\mods` antes de ativar um perfil. Não copiar plug-ins BBC que dependam desse export indiscriminadamente para a pasta nativa.
4. O log de `mod loaded` da Next confirma apenas abertura da DLL. O [núcleo](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/lib.rs#L2269-L2286) pode retornar antes dos hooks ou instalá-los parcialmente. O payload emite `VISF: initialized cleanly` mesmo se isso ocorreu. Usar `C:\Sant-VI-dev\Sant-VI-Next\logs\visf.log`, truncado a cada inicialização, com hora atual, contagens, avisos e caminhos. `bbc-loader.log` pertence ao proxy. O nome do log no código desta tag prevalece sobre comentários de issues.

### Verificação em disco

[build.json](C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json) e HEAD local em `d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415`, `git describe` = `v0.7.5-11-gd0f1dc52`. Derivação Sant-VI Next de VODKA, 11 commits além da tag. SHA-256 do [SantVi.exe](C:/Sant-VI-dev/Sant-VI-Next/bin/SantVi.exe) `ae10b832e6111207a0014231d4685a720a5637db465aa26798e3bee6419e9ef6` igual ao manifesto. Importação nominal de LoadLibraryExW presente. SHA-256 de [game_scarlett_master.exe](C:/Users/joaop/Projetos/Sant-VI/gta-6/GTA6.Xbox.v1.0.2.1/game_scarlett_master.exe) `e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993`.

Comparei o PE original em leitura com as constantes da tag, por tradução de RVA para dados em disco com pefile, sem mapear ou executar o título.

| Critério | Resultado |
|---|---|
| [Entrada e imagem](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/self_bootstrap.rs#L137-L165) | SizeOfImage `0x0B06D000`, acima de `0x0A000000`. EntryPoint `0x056A1EC8`, 14 bytes iguais. Diretório TLS presente. Text lookup começa por `56`, sem `E9` no original. |
| [verify_all_entries](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/rva.rs#L1178-L1395) | 202 de 202 assinaturas iguais. Uma divergência na imagem em memória já faz o núcleo recusar a instalação. |
| [Tabela de hooks](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/lib.rs#L2286-L2615) | 39 da tabela mais 2 especiais, 41 de 41 prólogos iguais. Há sobreposição com a verificação acima. |
| [Menu de pausa](https://github.com/fxceless/VISF/blob/v0.1.11-wip/src/pause_entries.rs#L1099-L1175) | 4 prólogos e 4 ponteiros de tabela virtual conforme a base preferida do PE. |

**Limite da prova** — a imagem preparada e modificada por outros componentes pode divergir quando o VISF entra. A busca por constantes nos fontes locais não apontou intervenção direta da Next em `0x0375D280`. A [câmera local](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/first_person_fov.rs:224) redireciona um local de chamada, enquanto o VISF usa a entrada da função. O [unlock](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/hooks.rs:741) também é usado pela Next, mas referência não prova detour. A [instrumentação de fala](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/run.rs:322) sob `diagnostics` pode disputar `aud_speech_line_play_q`. Revisar builds de diagnóstico separadamente. [Issue 13](https://github.com/fxceless/VISF/issues/13) registra falha de menu no VODKA sem diagnóstico conclusivo, [14](https://github.com/fxceless/VISF/issues/14) refere LARP 1.4. Nenhuma comprova falha ou êxito na Next.

## 4. Kerosene, ViceHook e controles

Os hashes locais coincidem com os dois arquivos do [ZIP larp de Kerosene v0.12.1-alpha](https://github.com/ACDevkit/Kerosene/releases/tag/v0.12.1-alpha) conferido em memória (`c37936f81447fedcf4291df5c6453ef8808c725db894169f2a0861d62d47b806`). `Kerosene.asi` = `890f474ded258485e4139f3bfd365bcb40f4c0c8f64c4be839fadc48b7eeb65a`, `ViceHook.dll` = `f9925ee7590e8d06f4d4e8a0e1ea7922a268b86b993008e852df206a63cd406b`. A ASI importa ViceHook.dll. Manter o par e a árvore `Kerosene\` juntos. O [fork de ViceHook](https://github.com/ACDevkit/vicehook/blob/7490df3785124d520f6271d6fed5b6a3189045e5/src/core.cpp#L149-L152) é referência, sem equivalência de build presumida. Os textos do binário local corroboram a detecção da imagem e a busca de ASIs vizinhas.

**Conflito concreto de Body Shape.** O [VISF](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/rva.rs#L17-L27) verifica e intercepta `crSkeleton::Update` (`0x04DA4DB0`) e `PoseAndUpdateFused` (`0x04DA5740`). O [Body Shape](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/bodyshape.cpp#L335-L417) verifica os bytes originais da primeira e, [quando necessário](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/bodyshape.cpp#L1570-L1601), tenta interceptar a segunda com [validação estrita](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/bodyshape.cpp#L642-L653). VISF primeiro pode desabilitar rosto, ajuste de roupa, física e postura do Body Shape. Outra intervenção anterior na pose pode reprovar o VISF inteiro. O [encadeamento interno](https://github.com/fxceless/VISF/blob/v0.1.11-wip/payload/src/larp_loader.rs#L79-L106) não resolve hooks de terceiros arbitrários. Mudar ordem ou simplesmente desligar opções no menu não desfaz os hooks instalados. Isso não demonstra que todo o trainer necessariamente falhe.

O autor [não oferece suporte à combinação](https://github.com/fxceless/VISF/issues/11#issuecomment-7718097958). O relator da [issue 11](https://github.com/fxceless/VISF/issues/11) chegou a iniciar com ViceHook + Kerosene sob outra revisão e guarda modificada, sem testar as funções completas. O travamento relatado envolvia VISE 0.4.0. A [issue 12](https://github.com/fxceless/VISF/issues/12) trata de Modmee e outra camada. Não extrapolar esses relatos para o par local. Não incluir VISE automaticamente.

### Efeito de SantVi.exe

[`running_in_vodka()`](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/keybinds.rs#L1019-L1067) exige exatamente `vodka.exe` sem diferenciar caixa. Em SantVi.exe, [sem arquivo de teclas](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/keybinds.rs#L1141-L1178), seleciona `Default` e usa mapa LARP se não achar bindings. O `bin\bindings.ini` existente é candidato de leitura, mesmo com o nome alterado. Não encontrei exigência de `larp.exe` na lógica de carga. O [Kerosene](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L850-L907) cai em `Layer::Victory` e pode não reservar as teclas VODKA. Conferir o [INI efetivamente instalado](C:/Sant-VI-dev/Sant-VI-Next/mods-trainer/Kerosene/settings.ini) em vez de assumir F4.

| Entrada | Sobreposição observada |
|---|---|
| F5 / F6 / F7 | Next força modo a pé, alterna captura de mouse e primeira pessoa. VISF usa F7 para diálogo, F5 no preset vodka_safe, F6 para câmera. |
| F8 | Menu Kerosene local, ação rápida VISF e recentralização veicular se habilitada na Next. |
| F9 / F10 | HUD e menu Next contra roupa e encerramento VISF. Backspace também é B no bindings local. |
| [ e ] / IJKL | Sensibilidade de mira e olhar na Next contra estágios e câmera do VISF. |
| RB + esquerda | Menu Kerosene contra modificador RB de posicionamento VISF e direcional. Com modificadores invertidos pode virar estágio anterior. |
| T / LB + baixo | Atalhos fixos do [recurso de rua](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/lib.rs#L1371-L1379), fora de cena. O autor também aponta conflito com VI OBody. Não oferecer remapeamento inexistente. |

Fontes locais de [teclado](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput/mnk.rs:2914), [HUD e menu](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput.rs:382) e [bindings](C:/Sant-VI-dev/Sant-VI-Next/bin/bindings.ini). A coincidência de teclas depende de foco e contexto. [Os quatro presets](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/keybinds.rs#L502-L596) não eliminam todas as colisões. Propor um perfil próprio, editável e em prévia, sem sobrescrever configuração existente. Exemplo inicial para teste, sem garantia em jogo, no arquivo de teclas privado do VISF.

```ini
preset = vodka_safe
open_modal = Home
quick_start = End
cycle_camera = Delete
cycle_outfit = None
next_stage = PageUp
prev_stage = PageDown
end_scene = Backspace
controller_swap_modifiers = 0
```

Nesse exemplo, a troca de roupa fica no controle. Oferecer captura de uma tecla livre para uso exclusivo de teclado. Alertar sobre Backspace, IJKL e colisões de modificadores. Para o trainer isolado sugerir F4 em vez de F8, só após verificar as demais escolhas de hotkeys. Não alterar os atalhos Next nem os do usuário automaticamente.

## 5. Configuração, gravações e reversibilidade

Diretório base neste relatório, `R = C:\Sant-VI-dev\Sant-VI-Next`. O diretório de trabalho `R\partida` não redefine a raiz calculada por `current_exe()`. O VISF reconhece a pasta `bin` e sobe um nível.

| Contrato da versão | Administração recomendada |
|---|---|
| [`BBC_MODS_INI`](https://github.com/fxceless/VISF/blob/v0.1.11-wip/src/switches.rs#L296-L379), padrão `R\mods.ini` | Caminho absoluto privado. UTF-8 sem BOM, uma chave por linha, `chave = 0/1`, sem seção obrigatória. O primeiro valor exato prevalece. O jogo reescreve switches em segundo plano, após cerca de 300 ms. Reabrir após a sessão e preservar mudanças. |
| [`BBC_INTIMACY_KEYS_INI`](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/keybinds.rs#L1112-L1229), padrão `R\intimacy-keys.ini` | Criado automaticamente se ausente. [Sintaxe](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/keybinds.rs#L731-L802) com preset, modificador, ações, duas alternativas por tecla e entradas `pad_*`. O VISF monitora mudanças em teclas e bindings a cada ~1,5 s. Limitar a UI de edição à partida fechada para evitar concorrência. |
| [`BBC_INTIMACY_PACKS`](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/pack.rs#L282-L343) | Diretório único contendo `<id>\pack.json` e clipes. Primeiro candidato com algum manifesto vence. Se vazio, busca também caminhos relativos ao EXE e à DLL, inclusive `..\mods\intimacy\packs`, `mods\intimacy\packs`, `..\packs` e `packs`. Não mescla diretórios. Validar previamente pelo menos um pack ativo ou retirar a DLL do plano. |
| `BBC_MOD_INTIMACY` / `BBC_PAUSE_ENTRIES` | Sanitizar e deixar ausentes normalmente. O primeiro em 0 retorna após iniciar as teclas, em 1 pré-ativa antes de ler switches. O segundo em 0 [omite a instalação do menu](https://github.com/fxceless/VISF/blob/v0.1.11-wip/src/pause_entries.rs#L1099-L1108). Nenhum substitui o desligamento da DLL. |
| `R\logs\visf.log` | Sem override encontrado. Arquivar uma cópia na sessão apenas quando novo, sem confundir execução antiga. Verificar que o caminho não redireciona por junção, link ou hardlink antes de carregar. |

O [registro dos switches](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/lib.rs#L1853-L1972) contém exatamente estes 11 booleanos. O mestre interno começa falso e os outros dez começam verdadeiros. Este é um exemplo explícito dos padrões do autor, com o mestre alterado para 1 **somente ao selecionar o VISF**.

```ini
intimacy.enabled = 1
intimacy.escort_dance = 1
intimacy.escort_solicit = 1
intimacy.mandy_sink = 1
intimacy.mandy_bootycall = 1
intimacy.auto_undress = 1
intimacy.erect_pose = 1
intimacy.breast_physics = 1
intimacy.butt_physics = 1
intimacy.scene_camera = 1
intimacy.scene_toasts = 1
```

- O [switch de telefone](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/phone.rs#L550-L559) também liga e desliga Pester e Fappages. Mostrar **Telefone, Pester e Fappages** em conjunto. Cobrança e pagamentos devem estar claros na UI. Não há opção isolada para cada app ou para desligar apenas cobranças. Oferecer uma configuração conservadora opcional com telefone e solicitação desligados.
- `intimacy.pack` e as demais escolhas do menu são `Choice`. [A gravação padrão](https://github.com/fxceless/VISF/blob/v0.1.11-wip/src/switches.rs#L258-L279) percorre switches. O seletor de pack é um índice em memória. Não inventar `intimacy.pack=<id>` persistente. O launcher pode controlar o conjunto de packs presentes e mostrar a ordem [aplicada pelo VISF](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/pack.rs#L551-L599). O jogo escolhe entre eles. Mudanças de pacote ou DLL valem no próximo processo.
- `intimacy.enabled=0` pode suspender funções mas manter hooks, menu, thread de mouse e logs. No launcher, desmarcar VISF deve omitir o binário, mesmo se outros mods permanecerem ligados. Distinguir **Instalado**, **Selecionado para a próxima partida**, **Ativo pelo INI** e **Confirmado nos logs**.

### Patches de textura, fora do perfil limpo

A DLL principal não mostra gravação direta de arquivos do título ou de `bin` na rota proposta. Ela pode ler `bin\bindings.ini` e `launcher-config.json`. O núcleo usa assets e funções já presentes no jogo. O ZIP inclui caminhos `bin/`, portanto extrair tudo sobre a Next violaria o requisito. O executável de terceiros roda com as permissões do processo, sem isolamento. A análise de fontes não pode dar garantia absoluta sobre binários ou plugins arbitrários.

| Patcher opcional para o núcleo | Arquivo sob a raiz original de GTA VI | Consequência |
|---|---|---|
| [Pester UI](https://github.com/fxceless/VISF/blob/v0.1.11-wip/tools/pester-ui-patcher/src/lib.rs#L510-L595) | `data\ttdb\ui\ttdb_ui.ttpf`, 845.115.648 bytes locais | 20 retratos e dois ícones. Sem o patch o autor prevê apps funcionais com imagens padrão. O modo in-place move o original para `.bbc-orig` e substitui o arquivo. Restore remove o atual e renomeia o backup sem validar a cópia integral. |
| [Mandy](https://github.com/fxceless/VISF/blob/v0.1.11-wip/tools/mandy-areola-patcher/src/lib.rs#L1106-L1212) | `data\ttdb\peds\ttdb_peds_1_3.ttpf`, 965.556.736 bytes locais | Ajuste visual de textura da personagem. O autor o pede para o aspecto completo. Há backup `.bbc-orig`, verificação de textura e troca por temporário. Não é condição para o bootstrap. |

Os dois arquivos estão presentes, sem backups adjacentes com esses nomes na inspeção. Isso não atesta conteúdo original. Ambos têm GUI e CLI `--status`, `--patch`, `--restore` e `--patch-copy`, inclusive a [opção pouco documentada de Mandy](https://github.com/fxceless/VISF/blob/v0.1.11-wip/tools/mandy-areola-patcher/src/main.rs#L89-L115) e [Pester](https://github.com/fxceless/VISF/blob/v0.1.11-wip/tools/pester-ui-patcher/src/main.rs#L134-L158). Não executar nenhum deles automaticamente. Uma cópia externa sozinha não é lida pelo jogo. O [script](C:/Users/joaop/Projetos/Lancador/jogar-sant-vi-next.ps1:76) fixa título e pasta real. Não encontrei montagem de TTPF alternativo pelo VISF ou pelo seletor de mods atual.

**Proposta para recursos visuais opcionais** — exibir status e explicação em Mods, com ativação indisponível no perfil original. Para suporte posterior, criar um perfil de conteúdo independente com cópias físicas verificadas, sem hardlinks ou junções para o original e com manifesto próprio. Gerar as cópias dos dois TTPF com `--patch-copy` fora das árvores protegidas, validar hashes e redirecionar apenas em execução selecionada por uma camada futura de arquivos explicitamente suportada e testada, ou por uma instalação isolada com catálogo próprio. Conferir todas as rotas de abertura do título antes de anunciar funcionamento. Desativar volta à origem sem restauração in-place. Um backup ao lado do original não oferece essa propriedade.

### Save pessoal

Não encontrei editor direto de saves no núcleo. A afirmação de ausência de mutação no README não cobre a [cobrança de Fappages](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/bootycall.rs#L1160-L1200) nem o [crédito na carteira](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/escort.rs#L2760-L2804) pela [API de inventário](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/rva.rs#L4319-L4350). Efeitos podem ser gravados pelo próprio jogo. Não se deve prometer desfazê-los ao desligar. Manter `Meu save` disponível nos dois modos e `70%` como opção independente. Mostrar aviso não bloqueante e atalho para o backup já existente. Nunca trocar perfil, restaurar o 70%, mover junção ou reverter dinheiro automaticamente.

## 6. Desenho proposto da aba Mods

### Alterações restritas à interface necessária

1. Em [ui/mod.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/mod.rs:37) adicionar `Screen::Mods`, nome de captura, título, despacho de render e retorno. Registrar `pub mod mods` em [screens/mod.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/mod.rs), criar `ui/screens/mods.rs`. Inserir como sétima entrada, índice 6 após Perfis, em [pause_home.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/pause_home.rs:26) e no [despacho](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/pause_home.rs:275). Mostrar apenas na Next, limitar o índice ao trocar versão e testar altura mínima. Manter o rótulo atual “Gráficos e Vídeo”, o layout, abas, foco, cores e render de Configurações. Usar os mesmos componentes visuais, sem alterar o tema compartilhado.
2. [NextMods](C:/Users/joaop/Projetos/Lancador/app/src/core/model.rs:414) hoje representa `Disabled | Kerosene`. Generalizar para `Disabled | Enabled`, mantendo `Default=Disabled` e as chaves `desativado/ativado`. Separar seleção de pacotes em um modelo próprio, por exemplo `ModsProfile`. Persistir escolhas individuais, jamais religar automaticamente o mestre ao abrir o app. Compartilhar `app.next_mods` com o [seletor inicial](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/pause_home.rs:40). Preservar PgUp/PgDn e gatilhos, independentes de Q/E e dos botões de ombro para saves.
3. Exibir **Mods / Trainer — Desativado | Ativado**, resumo da seleção, perfil de save e aviso. Na área de Mods usar lista à esquerda e detalhes à direita, com foco por teclado, controle e mouse. Seções **Instalados**, **VISF**, **Atalhos** e **Diagnóstico**. Oferecer Importar ZIP/pasta/arquivo, Verificar, Ativar na próxima partida, Desativar, Atualizar, Voltar à versão anterior, Remover e Abrir pasta. Com mestre desligado, permitir preparar o perfil e manter a partida limpa. Com jogo ou trabalho ativo, impedir mutação. Conflitos visíveis antes do despacho.
4. Listar **Kerosene + ViceHook** como pacote com dependência mostrada e versão do ZIP. Mostrar **VISF** com versão WIP, seleção das funções do `mods.ini`, editor de teclas, lista dos packs com categoria e contagem, patches de textura em seção própria. Arquivos individuais precisam de identificação de host, origem e estado de compatibilidade. Uma ASI para outro host não deve ir ao lado de ViceHook automaticamente. Plugins que exigem um host não suportado ficam instalados inativos com motivo. Um plug-in BBC pode precisar de inicialização especial. Não inferir compatibilidade pela extensão.
5. Atualizar [components.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/components.rs:20), [portable.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/portable.rs:742), [progress.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/progress.rs:156) e o [atalho de pasta](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/cache_saves.rs:599) para refletir pacotes e caminhos efetivos. Capturar o perfil resolvido no job ao lado do [SaveChoice](C:/Users/joaop/Projetos/Lancador/app/src/ui/mod.rs:1331), sem reler seleção mutável para exibir o progresso. Reutilizar o [backup verificado](C:/Users/joaop/Projetos/Lancador/procedimento.ps1:360).

**Preservação visual** — não editar [settings.rs](C:/Users/joaop/Projetos/Lancador/app/src/ui/screens/settings.rs), [main.rs](C:/Users/joaop/Projetos/Lancador/app/src/main.rs:73), [build.rs](C:/Users/joaop/Projetos/Lancador/app/build.rs:25), [PNG](C:/Users/joaop/Projetos/Lancador/app/assets/sant-launcher.png) ou [ICO](C:/Users/joaop/Projetos/Lancador/app/assets/sant-launcher.ico). Baseline SHA-256 de settings.rs `2309610f02469bdfb6db79b6774047c64b8e558c0cd950902a0b978c55508f43`, PNG `65b444da185ee00e2be03f55367662496ec145fbfa94f129fd51e93368ea87ea` e ICO `5778ba6dba0b9bf40cff6e885ade1abe90c7a328331739a3119c64c5c427a1cf`. Comparar também pixels das onze capturas existentes de Configurações, com dados, DPI e animações controlados. A igualdade do fonte isolado não prova igualdade visual.

### Armazenamento e instalação

Modelo sugerido, com todos os novos arquivos sob R e fora das árvores verificadas. O `mods-trainer` atual continua utilizável pelo perfil legado.

```text
R\
  mods-trainer\                         ViceHook.dll + Kerosene.asi + Kerosene\ existentes
  biblioteca-mods\
    pacotes\<id>\<versao>\              conteúdo conferido, separado por origem
    perfis\<id>.json                     versão do esquema, IDs, versões, hashes, dependências
    estado\visf\mods.ini
    estado\visf\intimacy-keys.ini
    ativos\<geracao>\native\             apenas DLLs e ASIs ativas e respectivos dados
    ativos\<geracao>\packs\<id>\         pack.json e PANM selecionados
  logs\visf.log                          criado pelo VISF
```

- Importar o ZIP oficial por versão e hash fixos. Extrair por lista permitida, excluindo `bin/xinput1_4.dll`. Remapear só `bin/bbc_mods.dll` para `native\bbc_mods.dll` e `mods/intimacy/packs/<id>` para `packs\<id>`. Manter licença, procedência e documentação na biblioteca. Nunca extrair diretamente no destino do jogo. Um arquivo avulso de origem desconhecida deve iniciar inativo. Não carregar DLLs no processo do launcher para inspecioná-las.
- No importador e novamente antes de publicar, verificar arquitetura, nomes duplicados sem distinção de caixa, hashes, dependências, colisões, tamanho expandido e quantidade de entradas. Recusar caminhos absolutos, UNC, travessia, fluxos alternativos de dados, links e pontos de nova análise. Validar também `stages[].file` dentro do pack, pois [o parser do VISF](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/pack.rs#L466-L481) concatena e lê esse caminho. Exigir JSON sem duplicatas ou ambiguidades, IDs únicos, estágios existentes e [PANM v1 válido](https://github.com/fxceless/VISF/blob/v0.1.11-wip/mods/intimacy/src/pack.rs#L166-L203), com limites de contagem e tamanho. Manter os 14 ativos na primeira instalação completa.
- Usar uma geração já verificada, publicada por renomeação e troca atômica de referência sob trava. Separar dados mutáveis, preservar INIs, traduções e criações do usuário. Para Kerosene sozinho pode-se reutilizar `mods-trainer` após inventário exato. Para um conjunto novo, copiar a árvore Kerosene completa e importar de volta apenas estado conhecido após saída, mantendo cópia de recuperação em falha. Não copiar executáveis modificados de volta. Uma pasta de perfil estável evita perder configurações por sessão. Nunca substituir ou limpar arquivos estranhos ao manifesto. Remoção desassocia e limpa apenas os arquivos próprios, com aviso se divergirem. Manter a versão anterior para reversão.
- Conferir as entradas externas antes de habilitar. No inventário observado, `bin` tinha somente SantVi.exe e bindings.ini na raiz, sem proxy, `bin\mods` ou `R\mods`. Se surgirem DLLs fora do plano, informar caminhos e recusar anunciar isolamento. Não excluir nem renomear conteúdo alheio. O perfil desligado não deve depender da biblioteca, do catálogo de mods ou da presença de Kerosene.

### Contrato Rust e PowerShell

O [despacho Rust](C:/Users/joaop/Projetos/Lancador/app/src/core/launcher.rs:1145) já passa `-ModoMods` só em Play e DryRun. O [helper atual](C:/Users/joaop/Projetos/Lancador/mods-next.ps1:1) apenas exige uma DLL ou ASI e entrega a pasta inteira. Copiar VISF ali hoje faria “Ativado (Kerosene)” ativar tudo. A implementação deve resolver um manifesto de componentes efetivamente selecionados.

| Modo | Ambiente exclusivo do processo filho |
|---|---|
| Desativado, padrão | `LARP_NO_MODS=1`, remover `LARP_MODS_DIR` e variáveis BBC. Sem montar, ler packs, atualizar, baixar, copiar ou gerar INIs. |
| Kerosene | Remover `LARP_NO_MODS`. `LARP_MODS_DIR` aponta ao conjunto com ViceHook.dll, Kerosene.asi e dados. Sem BBC. |
| VISF | Remover `LARP_NO_MODS`. `LARP_MODS_DIR=<geração>\native` apenas com bbc_mods.dll. `BBC_MODS_INI`, `BBC_INTIMACY_KEYS_INI` e `BBC_INTIMACY_PACKS` apontam aos três destinos privados absolutos. |
| Personalizado | Mesmo raciocínio por dependências. Nenhum ativo com mestre ligado deve produzir erro claro antes da partida, sem cair na pasta padrão. Mistura VISF + Kerosene apenas com aviso de incompatibilidade funcional. |

1. Preservar `-Config`, `-Modo`, `-Seco`, `-PerfilSave meu|70pct` e `-ModoMods desativado|ativado`. Acrescentar `-PerfilMods` como ID restrito selecionado na biblioteca, com hash do manifesto esperado quando vier da UI. Ausência com mestre ativo usa o perfil legado verificado. Não aceitar argumentos de comandos ou caminhos arbitrários do JSON. UI e CLI chamam o mesmo resolvedor. Não inserir esses valores no catálogo base, no INI gráfico nem em presets de vídeo.
2. Estender [jogar-sant-vi-next.ps1](C:/Users/joaop/Projetos/Lancador/jogar-sant-vi-next.ps1:107) depois de Hash-Ambiente, preservando as validações de build, cache, vídeo, save e galeria. Separar resolução em memória de materialização. `-Seco` apenas calcula e confere, incluindo plano e conflitos no JSON, sem gravar, baixar ou adquirir trava de execução. No lançamento revalidar o mesmo plano dentro da trava existente, após `Confirmar-PCDisponivel` e imediatamente antes de `Executar-Passagem`. Ambiente deve sobreviver à montagem de vídeo. O [filtro atual](C:/Users/joaop/Projetos/Lancador/procedimento.ps1:569) limpa LARP herdado, mas não BBC. Acrescentar `BBC_` à limpeza do filho Next antes de sobrepor as chaves explícitas. Não alterar o ambiente global.
3. Gestão direta pelo script, como extensão proposta. Criar modos de listar, importar, verificar, selecionar, configurar, ativar, desativar, atualizar, reverter e remover, com opções tipadas para origem, IDs, packs e chaves. Antes de entrar no fluxo de `partida`, esses modos retornam sem abrir o runtime. Para escrita usar trava, validação de processo e transação próprias. Respeitar `-Seco` inclusive na gestão. O mestre continua por execução. Backup, preparo e restauração de save não consultam mods.
4. Exemplos de **interface futura**, não executados. `-PerfilMods`, `-Modo mods` e parâmetros de gestão são novos. A opção `-Seco` do terceiro exemplo já existe.

```powershell
$config = 'C:\Sant-VI-dev\Sant-VI-Next\suporte\build.json'
.\jogar-sant-vi-next.ps1 -Config $config -Modo mods -AcaoMods importar -IdMod visf -Origem '<ZIP local>' -Seco
.\jogar-sant-vi-next.ps1 -Config $config -Modo mods -AcaoMods ativar -IdMod visf -PerfilMods visf -Seco
.\jogar-sant-vi-next.ps1 -Config $config -PerfilSave meu -ModoMods desativado -Seco
.\jogar-sant-vi-next.ps1 -Config $config -PerfilSave 70pct -ModoMods ativado -PerfilMods visf -Seco
```

## 7. Critérios de aceite

- Atualizar os [testes da UI](C:/Users/joaop/Projetos/Lancador/app/src/ui/maintenance.rs:400) e [do despacho](C:/Users/joaop/Projetos/Lancador/app/src/core/launcher.rs:1876). Confirmar foco e retorno da sétima linha, clique, teclado, controle, janela 920×580, resolução usual, save independente, reinício desligado, ajuda e progresso consistentes. Comparar capturas e recursos do EXE.
- Em fixture externa, cruzar `meu` e `70pct` com padrão, desligado explícito, trainer, VISF e misto. Conferir ambiente efetivamente recebido por um substituto inerte, inclusive com `BBC_*` e `LARP_*` herdados. Garantir que desligado funcione sem biblioteca e não processe arquivos de mods. Verificar prévia sem gravações, hash alterado após prévia, colisões, arquivo desconhecido, pasta vazia, links, ZIP malformado, pack faltante, host ausente, restauração de versão e encerramento inesperado.
- Ensaio posterior, somente quando autorizado, começando pelo 70% isolado. Comparar desligado, apenas trainer, apenas VISF e desligado novamente. No primeiro e último, confirmar ausência dos módulos, de novo log VISF e de mutações de mods. Com trainer, conferir entrega da ASI e log do ViceHook. Com VISF procurar versão, caminhos, `41/41`, `8/8` com menu, `14` packs quando completos, `enabled=true` e ausência de alertas. Validar abertura do menu, controles, contexto, saída, persistência das opções, retorno limpo e hashes protegidos. No misto, se autorizado, verificar explicitamente o diagnóstico Body Shape e evitar testes de carteira no save pessoal.
- Medir custo do desligado apenas em condições pareadas. Não deduzir FPS, estabilidade ou segurança do save a partir de hashes, CI, contagem de hooks ou logs de abertura. A validação entregue aqui cobre fonte, pacotes, PE em disco, configuração e arquitetura de integração. A execução em jogo ficou fora do escopo.
