# Kerosene v0.12.1-alpha e ViceHook 0.3.5 no Sant-VI Next

**Instalação isolada conferida em disco em 15/12/2026.** Pacote oficial `larp`, 234 arquivos originais e um INI local. O teste de descoberta e encaminhamento da ASI passou. A inicialização no SantVi.exe e a resposta dos controles continuam sem teste em jogo.

**Atenção ao F8.** Mantive a tecla solicitada. O Sant-VI também pode alternar e gravar a centralização da câmera veicular ao receber F8. No DualShock 4, segure **R1 e pressione ← no direcional** para abrir ou fechar o menu sem emitir F8. A alternativa de teclado do perfil Vodka é `menu_key=F4`, caso o conflito se manifeste.

## Origem e integridade

- [Release oficial](https://github.com/ACDevkit/Kerosene/releases/tag/v0.12.1-alpha) consultada com `gh release view v0.12.1-alpha -R ACDevkit/Kerosene --json assets,body`. A release oferece dois ZIPs, `larp` e `victory-darner`, e a lista de hashes. Baixei apenas o primeiro e a lista via `gh release download`.
- [Kerosene-0.12.1-alpha-larp.zip](https://github.com/ACDevkit/Kerosene/releases/download/v0.12.1-alpha/Kerosene-0.12.1-alpha-larp.zip), 7.825.247 bytes, SHA-256 `c37936f81447fedcf4291df5c6453ef8808c725db894169f2a0861d62d47b806`. Coincide com o digest do GitHub e o [SHA256SUMS do projeto](https://github.com/ACDevkit/Kerosene/releases/download/v0.12.1-alpha/Kerosene-0.12.1-alpha-SHA256SUMS.txt). A própria lista confere com o digest `6146ca2b551d0f9f937548fa0b7ea23b3151781cd8649f46cd97aeb8d30f66be`.
- Código consultado por `gh api` nas tags [Kerosene ba9169a](https://github.com/ACDevkit/Kerosene/tree/ba9169ab45012678344d6495597385c6962bf197) e [ViceHook cf3a3b0](https://github.com/ACDevkit/vicehook/tree/cf3a3b08790937e9c1ebb50a180121cbe4e4e945). O recurso de versão da DLL indica **0.3.5** e o fork ACDevkit/vicehook, ramo larp-support. O texto `licenses/THIRD-PARTY.txt` ainda cita 0.3.3. Usei a tag correspondente ao binário. O [empacotamento](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/release.bat#L19-L21) recebe ViceHook pré-compilado. A conferência de hashes demonstra correspondência com a distribuição publicada. Não houve recompilação para provar equivalência dos binários com o código.
- Inspeção estática com pefile. `Kerosene.asi` versão 0.12.1-alpha e `ViceHook.dll` versão 0.3.5 são DLLs PE x64. Os 22 símbolos importados da ViceHook pela ASI existem na tabela de exportação da DLL. A ASI depende da DLL inclusive se o carregador tentar a via direta.

## Diretório e carregamento

```text
LARP_MODS_DIR=C:\Sant-VI-dev\Sant-VI-Next\mods-trainer
```

A variável deve chegar ao processo SantVi.exe e `LARP_NO_MODS` não pode valer `1`. Nenhuma variável persistente foi criada. O [relatório de pesquisa](S:/Sant-VI-dev/engenharia/next/v075-full/TRAINER-RESEARCH.md) descreve a filtragem do ambiente pelo iniciador padrão. Este recibo cobre a instalação e o comportamento do carregador com a variável presente. O Sant Launcher ficou fora do escopo.

1. [main.rs 344–350](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/main.rs#L344) chama o carregador antes do mapeamento em `run --execute`. [mods.rs 121–134](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/mods.rs#L121) prioriza o diretório externo e também consulta `mods` ao lado do executável. [Linhas 233–269](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/mods.rs#L233) filtram DLL e ASI diretamente na raiz, sem recursão.
2. [Linhas 20–21 e 68–119](S:/Sant-VI-dev/engenharia/next/src/apps/larp/src/mods.rs#L68) reconhecem `ViceHook.dll`, ignoram nomes duplicados e retêm `Kerosene.asi` até saber o resultado da DLL. Se a DLL abrir, a ASI fica a cargo dela. Se falhar, o carregador tenta a ASI diretamente. Não há nível extra `mods` nem proxy XInput no destino.
3. [ViceHook 0.3.5](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L927-L934) deriva `g_dir` do caminho da própria DLL. [Procura *.asi nesse diretório](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L671-L706) e grava `ViceHook.log` ali. [ViceHook.ini](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L255-L328) é opcional ao lado da DLL. Mantive os padrões de `[keys]` para `console_key` (VK_OEM_3) e `reload_key` (Insert), e `[debug] perf_log` desligado. Nenhum INI do host foi necessário.
4. [ViceHook reconhece larp-image-](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L123-L129), prefixo [preservado localmente](S:/Sant-VI-dev/engenharia/next/src/crates/larp-loader/src/prepare.rs#L30). [A inicialização do host](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L740-L786) aguarda a imagem por até dez minutos e depende da resolução das funções do jogo. Uma DLL aberta não garante que a ASI iniciou. Em execução futura, o host pode usar cópias em `%TEMP%\ViceHook` para recarga e [reportar o caminho original do módulo](https://github.com/ACDevkit/vicehook/blob/v0.3.5/src/core.cpp#L581-L649).
5. Teste isolado com `rustc 1.99.1 --test` e trechos copiados de `mods.rs` (SHA-256 `7ec0c8a63b8cfbb92074cd26aeae36925cbea95d374245bef507c65c58ce1004`). **3/3 passaram**. Dois testes originais cobrem duplicatas, sucesso e falha do host. Um terceiro conferiu a prioridade da variável e os arquivos reais instalados, simulando sucesso de carregamento. Resultado esperado e observado na simulação, em ordem, `Loaded(ViceHook.dll)` e `LeftToHost(Kerosene.asi, ViceHook.dll)`. Nenhuma biblioteca do pacote foi executada.

## Configuração efetiva em disco

[INI exclusivo do plugin](C:/Sant-VI-dev/Sant-VI-Next/mods-trainer/Kerosene/settings.ini), texto sem BOM e com CRLF. [util.cpp](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/util.cpp#L210-L231) calcula a pasta da ASI e acrescenta `Kerosene\`. [settings.cpp](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/settings.cpp#L10) acrescenta `settings.ini`. O [leitor](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/util.cpp#L425-L441) aceita pares chave=valor sem seção. Não depende do diretório de trabalho, AppData ou pasta do executável.

```ini
language=pt-BR
menu_key=F8
menu_pad=RB+Left
clean_key=F3
ghost_key=F2
first_person_key=F12
spooner_key=F1
update_check=0
```

- [Idioma](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/i18n.cpp#L129-L157) em `pt-BR`, com `Kerosene\locales\pt-BR.ini` e `en-US.ini` presentes. Textos que ainda não têm tradução podem aparecer em inglês.
- [Detecção pelo prefixo](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L850-L869) classifica `SantVi.exe` como `Layer::Victory`. A [tabela automática](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L748-L775) usaria F7 para o menu, F8 para gravação limpa e F9 para Ghost Observer. [keyFromName e reservedKey](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L885-L946) aceitam `F8` e `0x77` como VK_F8. A reserva F5–F10 de Vodka não se aplica com esse nome de EXE. [O valor explícito tem prioridade](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L991-L1021).
- Apliquei os atalhos auxiliares da tabela Vodka para evitar disputas. F3 gravação limpa, F2 Ghost Observer, F12 primeira pessoa do plugin, F1 Spooner. Noclip segue em F11. Permanecem livres no Kerosene [F7 e F10 do Sant-VI](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput.rs#L433), [F9 do HUD](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput.rs#L382) e F5/F6 do teclado e mouse.
- **F8 tem uso condicional no Sant-VI.** Com o menu nativo fechado, [mnk.rs 2910–2931](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput/mnk.rs#L2928) pode alternar a câmera quando `auto_center_hook_active()` e [persistir VehicleAutoCenter](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput/mnk.rs#L1724). Em builds de diagnóstico, [F8 também controla a gravação de passes se habilitada](S:/Sant-VI-dev/engenharia/next/src/crates/larp-hle/src/modules/gameinput.rs#L395). Não testei se os dois recebem a mesma tecla.
- [Controle](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/ui.cpp#L1078-L1141) em `RB+Left` no INI, equivalente a **R1 + direcional esquerdo** no DualShock 4. A detecção física do controle não foi ensaiada. Desativei a [consulta de atualizações](https://github.com/ACDevkit/Kerosene/blob/v0.12.1-alpha/src/settings.cpp#L273) para manter a instalação isolada.

## Limites e limpeza

Nesta tarefa, `bin\`, o `settings.ini` do Sant-VI, `saves\` e `partida\cache\` ficaram intocados. Não percorri esses diretórios para calcular hashes. A confirmação refere-se às operações desta instalação. Código local consultado somente para leitura. Nenhuma alteração no Sant Launcher. Não abri GTA VI, atalho, instalador ou atualizador. A única configuração criada é a do plugin. O diretório temporário `S:\Sant-VI-dev\engenharia\next\temp\kerosene-download\` foi removido após a verificação dos hashes e sua ausência foi confirmada.

## Inventário e SHA-256

O ZIP contém 261 entradas, sendo 251 arquivos e 10 diretórios. A lista instalada e a lista excluída cobrem todos os arquivos. Os arquivos originais foram lidos do ZIP e conferidos novamente no destino. O INI foi criado localmente.

### Arquivos instalados

Caminhos relativos a `C:\Sant-VI-dev\Sant-VI-Next\mods-trainer\`. Para obter o nome original no ZIP, prefixe `mods/` a cada caminho, exceto `Kerosene/settings.ini`.

| Caminho | SHA-256 |
|---|---|
| `Kerosene.asi` | `890f474ded258485e4139f3bfd365bcb40f4c0c8f64c4be839fadc48b7eeb65a` |
| `Kerosene/banner.png` | `dec20b8280ddbb90cd7016b4d38d823edb1f267aad8414ba780b218676e46c94` |
| `Kerosene/locales/de-DE.ini` | `bf7b82730088f646e9c0c4d31bb5a83f5b7dc378db899ec5f451af6080c93a2f` |
| `Kerosene/locales/en-US.ini` | `4e8b5a9350c497bc19f29ae66bf992222c0e50d9cae17058a58f7ec8f77c0043` |
| `Kerosene/locales/es-MX.ini` | `1e17f20a1590fa1ee455f70eedef0dfdd1ce67c3f0eb3ebe725339600c7c661f` |
| `Kerosene/locales/fr-FR.ini` | `e20ff1f735565bdf495a45910c70b8581caa20b65e3dfc96fc056a4206c92b53` |
| `Kerosene/locales/pl-PL.ini` | `acb9c4370b30df9aaa10fa5ae8f0518e7d181d4fae4cc7115a85c8a782b128aa` |
| `Kerosene/locales/pt-BR.ini` | `3842316e3bd5dd8d3fc1ff0f2589f46a5a42c247a3fae599e00fb27b5f5f4e3f` |
| `Kerosene/locales/ru-RU.ini` | `9939e2bcc9bad412357540f7915c72335476d9ed40fa87798dde968d307a3fdc` |
| `Kerosene/locales/tr-TR.ini` | `84292af3fa572ef523d5608dc4ac6984b1f05838c0e8bf4c754c272c27f28e4d` |
| `Kerosene/locales/zh-CN.ini` | `286028dc0dcb177b2283b83c24f977684adcbd9b55119cdfb0a56eef45a74510` |
| `Kerosene/locations.txt` | `e24e128e89760bb299c27ea54122e20a9f023222936bbc97633f0160b9efac5d` |
| `Kerosene/objects.txt` | `dba78601b7aae0a89aefc7e842dee4fb729f2afb994602670336ad44728e9ddf` |
| `Kerosene/peds.txt` | `a0cab683ccbfb48a92fa066232742fa6b36ca423b84fef4aaf10eabacf4fad1b` |
| `Kerosene/pricedown/g_033.png` | `82fee8a44bbfb1b89eb6de39e4ffdad7ef7b74c1f27f12f8b1cdbd35c40047a3` |
| `Kerosene/pricedown/g_034.png` | `a85c595b0f37fddf17f5004ed411cb40a0c776d748739be82af3092badc98cbc` |
| `Kerosene/pricedown/g_035.png` | `ebd6776eb4738cca3dd0c4fd9f1cf29d696ecc95d71a7e8d830d1148b60d3eb7` |
| `Kerosene/pricedown/g_036.png` | `1d59b0532cbd9cbdc800566503b40f27837258d3549e7cde500052cd173b0614` |
| `Kerosene/pricedown/g_037.png` | `101a30342fe95c1c1bf4e59a4fda8697be4db4667c43e4bc3bdd68730ac6816d` |
| `Kerosene/pricedown/g_038.png` | `2266062532e5d95325680c724fd1337a371fffdc4814473091477f8bb977398e` |
| `Kerosene/pricedown/g_039.png` | `4d4ea248f779c5f85161198523f71fd1aae260b3e4e466802d7f7f3d02d74dce` |
| `Kerosene/pricedown/g_040.png` | `5d48b8b6c5e69742d6b39597c6eabdc6f3fd34d04ca51ea97c6b5b9cee96399a` |
| `Kerosene/pricedown/g_041.png` | `1196efac3a85b81e388d4ff6fdca718fdbc5230a8e3f437764c8fd668fe50d04` |
| `Kerosene/pricedown/g_042.png` | `1be1ee70188896c1209e2a77b70e5bd790bb2b23025c8cace00abe2c511b847c` |
| `Kerosene/pricedown/g_043.png` | `eaa4c24b11613b99a943a379f6d67170f8b3b9adb3c6a5465ed6da7bf4067e6e` |
| `Kerosene/pricedown/g_044.png` | `3403eb89460fcc47e098af458d545a360e2aa47324816f3af69bdfa01e81a104` |
| `Kerosene/pricedown/g_045.png` | `216279d23dcaf2235f31119ffe5278a2aed36579b6160c2c60194793e48b8e72` |
| `Kerosene/pricedown/g_046.png` | `7be7f27a1d40655d0773315cc15abea299ff75dc559e016cf4d468ee2d158ede` |
| `Kerosene/pricedown/g_047.png` | `a0f278729af45bc9b6b4ec9c10d404dc940583c15fc786906a61efb514a1ec51` |
| `Kerosene/pricedown/g_048.png` | `7fdcc699d139da5de3276c40ee47b72705a2098bce6010d2b0ade8b8519d8696` |
| `Kerosene/pricedown/g_049.png` | `c9201ae2dd1f7e77441944396a8d2bf5eccd1c38456cd7c0bd82311437e6ca3e` |
| `Kerosene/pricedown/g_050.png` | `f6057cb4e27479077c3ea70295e8c5389159f0da07c1c067f371814baabe580c` |
| `Kerosene/pricedown/g_051.png` | `0c2da5ebcf818d4b123f9a846496f68e7cc9b2c3b4daeb527718946efe6bb331` |
| `Kerosene/pricedown/g_052.png` | `5081bc9d39d44dd40ec9b5325985e6f5760048478ea96a17943444e991ba96e2` |
| `Kerosene/pricedown/g_053.png` | `de518799f5e010c6236e587922ec3e51430c867573b0febd98211ec7390c1aab` |
| `Kerosene/pricedown/g_054.png` | `84096a12de793b3c4018428d6c8eaa61792c0e6824c99a6774d632d69c3b8378` |
| `Kerosene/pricedown/g_055.png` | `d1a02fd86c8a80ac723802adbdf9275022fbdfaa6a7774132699b041ebb1f87e` |
| `Kerosene/pricedown/g_056.png` | `b194664d1c56034275c3daa1c1f4bc031bd8ef9ffc47c866ed8c3b51b25915e0` |
| `Kerosene/pricedown/g_057.png` | `2e369697a315864bf07b1669a53456ea31eaf0103a5517e6f3d1b408587c0822` |
| `Kerosene/pricedown/g_058.png` | `0afac0e2a8535e7afb64dbe29cb0217bde0570ae8d31daa0e9bb545ba07abd39` |
| `Kerosene/pricedown/g_059.png` | `a9ad1d78116e5ad7efc99ae4f9cdaec5d4f8882a41ff37fa68452a44441403d3` |
| `Kerosene/pricedown/g_060.png` | `e54d2fbf903e7622a0df8a5b242edb91aeff84b6ba2c63040b7d4664976ad191` |
| `Kerosene/pricedown/g_061.png` | `8db74106f77d43f6a073c6acdfed363378152b115f33fe6d5abc74752b2f8894` |
| `Kerosene/pricedown/g_062.png` | `5f7a3c6d41eae5487e26760e9e522b9925aa0a3e70754aca5b113fe660fb3032` |
| `Kerosene/pricedown/g_063.png` | `fef443eec91911c7e844a119fdb8688740a36dfa37dae38ab310f9fdf5cd12d7` |
| `Kerosene/pricedown/g_064.png` | `00f1e30720b521f8d32e8d9622fdcb5489e00cb4f1d95d90563e175de8916b30` |
| `Kerosene/pricedown/g_065.png` | `650c788be64cdd84f076f72bbabd2af68c44a27e9ddb82ced5b0bdc88870593b` |
| `Kerosene/pricedown/g_066.png` | `206bfd32d9be905e5c1a9b35717cc3415d75bfbaf4c3f7c717790e806abcfcc6` |
| `Kerosene/pricedown/g_067.png` | `fb400c1c3e2e6afa98f6147e37d40f42b2b43150250786c944fe3afcb8be7893` |
| `Kerosene/pricedown/g_068.png` | `db604fd94474263971e85888baaa7676b8e7b79a1e7699665127d589ca890615` |
| `Kerosene/pricedown/g_069.png` | `b040fe5f0b2caec51e0eb6c90113267c782c0e70f459aa11f05fe6e2e0673b84` |
| `Kerosene/pricedown/g_070.png` | `e32520ef3e89861b91dc65944454238498aa79cffd06ae979934fedbbf289d1e` |
| `Kerosene/pricedown/g_071.png` | `5276f7c215698a167d59d77f903d91f8663a5eda546ac11ace0955c6bd8b7816` |
| `Kerosene/pricedown/g_072.png` | `ebc87f4c5105e180942486ce4fc36d28a4b1ad5984f68ca2c5ddc8cb327e0b57` |
| `Kerosene/pricedown/g_073.png` | `c9201ae2dd1f7e77441944396a8d2bf5eccd1c38456cd7c0bd82311437e6ca3e` |
| `Kerosene/pricedown/g_074.png` | `845f9097539fcae2c2749f3211a968abbcdba5907f48651b6c873492c73edd6d` |
| `Kerosene/pricedown/g_075.png` | `a5f5577cc67b0d6d2d96adfe450c4338f8f1f831382c2f817c843bf31f8df1a7` |
| `Kerosene/pricedown/g_076.png` | `126aef348cbbccdbdd7a524b3be3e74e94af199f2e1d46548726c4149d654435` |
| `Kerosene/pricedown/g_077.png` | `327e68a568ad2cf78289768bde24f56ee49d5f5cc499178f78074713dc002a4e` |
| `Kerosene/pricedown/g_078.png` | `f44fd451a7a17172f4f2e063b97742f69cd21a0a6077097b99c26541f38b191c` |
| `Kerosene/pricedown/g_079.png` | `fe81d9755cacd557695406736ae7b62813974f64ccc5e9ea18606dec8140b6c1` |
| `Kerosene/pricedown/g_080.png` | `47d3cda64f3ab389b53662c42d54cb07096842b3e5a8809a03bffc52f5a9dc3e` |
| `Kerosene/pricedown/g_081.png` | `c6d4550f535bd1ffd7587f2b33828701d146ddad3cdc0be4b9aeef8ec9762ad6` |
| `Kerosene/pricedown/g_082.png` | `1439598efb792ee05b667e4a73bae3d18b87b8763947788bd05aa8ffbee3c442` |
| `Kerosene/pricedown/g_083.png` | `b6cc108dcf99a88026edc43a94846e29312a596fedbb735ed2a35174a0ccc219` |
| `Kerosene/pricedown/g_084.png` | `159671ac5006d86cece079997e4d51d420c3dee3d602a7e5441b56d9d9c16bde` |
| `Kerosene/pricedown/g_085.png` | `5177c8ee682cd63e3371198f97fc3a73f2dd9658d9b84ac217014c4c673f785a` |
| `Kerosene/pricedown/g_086.png` | `2b11639bc68cf243c9f1280425ed14c7d305c54ea3b18ebb761e405ead940a38` |
| `Kerosene/pricedown/g_087.png` | `8f3bbfddf2d35bf1f60c6589f8bd38fce6ab517edbb297f90c638c02dd2a7263` |
| `Kerosene/pricedown/g_088.png` | `5aafbcc1a3b458080da76568eafe95a020935b5bfed524912ce31db627d61093` |
| `Kerosene/pricedown/g_089.png` | `7b3f3785e74308d43a4b4c9288b3bec39b4fefd75342dcc731aec13d946d605f` |
| `Kerosene/pricedown/g_090.png` | `07ccc800c1e3ec8f3d7746f54833162681bdeeeaef4171e7925b09e3d6e17c15` |
| `Kerosene/pricedown/g_091.png` | `9691e0475d489b47ecd48673fffc75311c83468e5bc5d2b977d5d84d2eec577e` |
| `Kerosene/pricedown/g_092.png` | `668214232a25961d5555f5ca1ee8e3066210c6aee6686be1bdb02f111442225d` |
| `Kerosene/pricedown/g_093.png` | `2fc006f05e3050b39031df37c52320435200f5e595d5737273e7863453f093e3` |
| `Kerosene/pricedown/g_094.png` | `1c7f8fa6444e39739c5a1b5d3917311e966c93932d1031c479f6c99d008ae9e3` |
| `Kerosene/pricedown/g_095.png` | `bd62af5d5b30bbe9bddb80128b357bd5ea1b0966129f621eaa635f6b90a92d92` |
| `Kerosene/pricedown/g_096.png` | `bd00e8bff312aecbbc2690f67f04f3578807670b3b9484a8ba509b79a3e7a470` |
| `Kerosene/pricedown/g_097.png` | `a04dd4f51200c6ccac1d35adf5a3d6c836db529db57d972966fb76c151b69c65` |
| `Kerosene/pricedown/g_098.png` | `46970e074125b5e670e74a5456456ed3884da04c754e30f56357cda11ac231ec` |
| `Kerosene/pricedown/g_099.png` | `fb400c1c3e2e6afa98f6147e37d40f42b2b43150250786c944fe3afcb8be7893` |
| `Kerosene/pricedown/g_100.png` | `cd323db14e5d6dfbfffbd3f80b8ab838642d1aba51a87c904e591353854f4cac` |
| `Kerosene/pricedown/g_101.png` | `72768933b19a34171f3641f42620cd7f2153aefb8fd8cfba1fd07d2fb4538632` |
| `Kerosene/pricedown/g_102.png` | `e32520ef3e89861b91dc65944454238498aa79cffd06ae979934fedbbf289d1e` |
| `Kerosene/pricedown/g_103.png` | `12c965bab8b80990f43e4541b46e27cf98a230c8eed1417eca35ffd29431883d` |
| `Kerosene/pricedown/g_104.png` | `dd36a897f9dcd441d3cfc82c8e320d916650cf6a93882877c04b02c5f80bbe9b` |
| `Kerosene/pricedown/g_105.png` | `c9201ae2dd1f7e77441944396a8d2bf5eccd1c38456cd7c0bd82311437e6ca3e` |
| `Kerosene/pricedown/g_106.png` | `845f9097539fcae2c2749f3211a968abbcdba5907f48651b6c873492c73edd6d` |
| `Kerosene/pricedown/g_107.png` | `a5f5577cc67b0d6d2d96adfe450c4338f8f1f831382c2f817c843bf31f8df1a7` |
| `Kerosene/pricedown/g_108.png` | `126aef348cbbccdbdd7a524b3be3e74e94af199f2e1d46548726c4149d654435` |
| `Kerosene/pricedown/g_109.png` | `327e68a568ad2cf78289768bde24f56ee49d5f5cc499178f78074713dc002a4e` |
| `Kerosene/pricedown/g_110.png` | `f44fd451a7a17172f4f2e063b97742f69cd21a0a6077097b99c26541f38b191c` |
| `Kerosene/pricedown/g_111.png` | `fe81d9755cacd557695406736ae7b62813974f64ccc5e9ea18606dec8140b6c1` |
| `Kerosene/pricedown/g_112.png` | `7a599772710d2f73d04245f64076c0e1d5ad6ebae0230ae356707d88b1949f3b` |
| `Kerosene/pricedown/g_113.png` | `6f1117b92f6bc239b889bc6ad7198676d19b02bec105989e1279d672a9ed3d30` |
| `Kerosene/pricedown/g_114.png` | `1439598efb792ee05b667e4a73bae3d18b87b8763947788bd05aa8ffbee3c442` |
| `Kerosene/pricedown/g_115.png` | `b6cc108dcf99a88026edc43a94846e29312a596fedbb735ed2a35174a0ccc219` |
| `Kerosene/pricedown/g_116.png` | `159671ac5006d86cece079997e4d51d420c3dee3d602a7e5441b56d9d9c16bde` |
| `Kerosene/pricedown/g_117.png` | `354583618265aee359a0cd8327fa1269be53bd673b77cb2079408a279c9a3def` |
| `Kerosene/pricedown/g_118.png` | `2b11639bc68cf243c9f1280425ed14c7d305c54ea3b18ebb761e405ead940a38` |
| `Kerosene/pricedown/g_119.png` | `8f3bbfddf2d35bf1f60c6589f8bd38fce6ab517edbb297f90c638c02dd2a7263` |
| `Kerosene/pricedown/g_120.png` | `5aafbcc1a3b458080da76568eafe95a020935b5bfed524912ce31db627d61093` |
| `Kerosene/pricedown/g_121.png` | `db57d1a9348277f6d8f89c89c235def56334d605d53850409878f09f5ddce78a` |
| `Kerosene/pricedown/g_122.png` | `07ccc800c1e3ec8f3d7746f54833162681bdeeeaef4171e7925b09e3d6e17c15` |
| `Kerosene/pricedown/g_123.png` | `1f8676d71472f1bf277911bca835951dddb2241c53430abfa569400b1ba59873` |
| `Kerosene/pricedown/g_124.png` | `4946191fe58b19f91a5801f71c6433e074fbd991f6441b3035f8f9b0fd9918dc` |
| `Kerosene/pricedown/g_125.png` | `a04436db7770f57c27a5a3ac919d5fee6b589a482ae2931eed8721596837d3ab` |
| `Kerosene/pricedown/g_126.png` | `05d0d1a7b7bf02caf903f83660ce45e035455bf880ce49d6f0f21fbac133a02d` |
| `Kerosene/pricedown/metrics.txt` | `e5a191d487f7138ca8bed75d72f8bc8e0a8dda27b42b4cb9803c2fe9a82bff2f` |
| `Kerosene/pricedown/w_033.png` | `abc3e2f6ef168c585a7b387f816647d85717c92f295cab93f7c756703bdfd3d6` |
| `Kerosene/pricedown/w_034.png` | `26e3208f59d1e135e5cc3dd5d9f58d4adbf38282fc4f590f379cd19b0b16bfc3` |
| `Kerosene/pricedown/w_035.png` | `208c99fcff3275b22765d31d82e9384905aac79e37ed932636c9907b3fc61091` |
| `Kerosene/pricedown/w_036.png` | `677d17bd705eb4d08d090b2436d6d8e797b9f8fc56bbb7f6c2cdfa3f5c6828ab` |
| `Kerosene/pricedown/w_037.png` | `2a8c78a3bb1f1a184af0df1b5534e85b537453c98fce801ed3137327a1d959c6` |
| `Kerosene/pricedown/w_038.png` | `203f0d599278d2c97efc83d85cd39aa91753e2cba6aeef7032968d77cf114b51` |
| `Kerosene/pricedown/w_039.png` | `1521d857c0d3fdf7573bb4a76c6212576ea4861088c8c661dee914d62da40c90` |
| `Kerosene/pricedown/w_040.png` | `7acb2e529260625cab456e609a69f79f4d8d859257e2a4d9d70e28e5ab13cd1a` |
| `Kerosene/pricedown/w_041.png` | `a9b6237a955c5d9f03ad339f245f9af6b653b96faed961be45abd2d2dfbce310` |
| `Kerosene/pricedown/w_042.png` | `3068be206979acd07d175b69997ef5cf24a142701c38469ef4392bb83cf21878` |
| `Kerosene/pricedown/w_043.png` | `cde8034af3151e4096a3635027cebdc93ffcc06d1752f02c7680231c4aa944e7` |
| `Kerosene/pricedown/w_044.png` | `a09b89b115bbae0b4716c27bdbe28cfb7de7bf2cecf672714fa47948f5036d7e` |
| `Kerosene/pricedown/w_045.png` | `94a6e11fd3914ae365e439f3c26a2463152236be8a139de0463e59cfe261ebb4` |
| `Kerosene/pricedown/w_046.png` | `675bfca415fbefcb4570861dbfd2b201b8533c4a93d784cf24bf44c7108cbb5f` |
| `Kerosene/pricedown/w_047.png` | `375538be0ddb56a87321fc01d682c86bcd7f0e86b44e58b07d503b00ba4fc13a` |
| `Kerosene/pricedown/w_048.png` | `5ed083fc32428e9b28eb0e616a0a3672fb681e710071606c08750ded7d06f61b` |
| `Kerosene/pricedown/w_049.png` | `38d4366eab6862d74386e5f9489320121ef7be059f7fdfb845b49337f1f520d9` |
| `Kerosene/pricedown/w_050.png` | `e6b7191725dc0074fccd6a9db85eac2f746753d639718b8eee624d4658612f88` |
| `Kerosene/pricedown/w_051.png` | `21f585dcec35f877996fa14c3926a6490a7f0ce575106db092eb9f06505ec611` |
| `Kerosene/pricedown/w_052.png` | `1cb5fac57f4ae5316b44233304a374853607654ff28b03e21362722cc34118da` |
| `Kerosene/pricedown/w_053.png` | `73c96fdffa30652c5c2bcf293649c575a6349dd59ff2d6b041e4e91047ebcecd` |
| `Kerosene/pricedown/w_054.png` | `f3466f69a78bdfa20688ac343261c699ec2c35c11f85c13285a5feaacee9c720` |
| `Kerosene/pricedown/w_055.png` | `5d9466c07be68b107531dcfbeeae5ae0a6caa6118041b5df1a338d7b7276d84f` |
| `Kerosene/pricedown/w_056.png` | `19a1340caf74513ec026b397edc5d6de380b75b650e410598f78681e6237ec0c` |
| `Kerosene/pricedown/w_057.png` | `927611a57cf31caa377b79375c44ae59fffd9d3098a0cd3c833a9fe99eb14941` |
| `Kerosene/pricedown/w_058.png` | `6f82b74f2cd15ad73611eefd4abe0777dc917730990083facad890f5ee1013dd` |
| `Kerosene/pricedown/w_059.png` | `b536c37327096042fa48302f94f5f4ef52920cb81582188e3898c4f9ffad5f84` |
| `Kerosene/pricedown/w_060.png` | `e83726de0a13d08abf41ea33460b5e1a4d57cf8e711cd4a881e2a7fffa606c35` |
| `Kerosene/pricedown/w_061.png` | `03ce50f0bf62e25e973147e85ca315207e97985de0fea961854b5880cdccd411` |
| `Kerosene/pricedown/w_062.png` | `32ae8bc1daac24fe2f079098b2fb9ea6bccd5b16ff77135eae616b8e18d2a56b` |
| `Kerosene/pricedown/w_063.png` | `fa3033c9eacce05daca99fb103fa5a9acdb172db50bdf08a46ca5e54c8a1bf29` |
| `Kerosene/pricedown/w_064.png` | `a66d15dd4d62498a7890a791fa6461c79d6b3c5010303e8369ec731e3885a736` |
| `Kerosene/pricedown/w_065.png` | `cfe909dcb43185e2d9f9dc2d7941bfc49b0abab3b132e51226e76b83ef77a4c5` |
| `Kerosene/pricedown/w_066.png` | `d2e8fb7b08c20d955a16e9985c7d2608423b997f71c49491cdbe916a2e2e3779` |
| `Kerosene/pricedown/w_067.png` | `b1e26699edf257ec2c8568797162e4273171889392f8419343986337a4da3f0e` |
| `Kerosene/pricedown/w_068.png` | `75ea3c4690e7b0a629c8e2fa4327197645fc7d6c681ee256c5327e650b6f9a8a` |
| `Kerosene/pricedown/w_069.png` | `5856facb64b984b7a5d00ce8f830863c0597603582fd2084f3ea7fdcba455a53` |
| `Kerosene/pricedown/w_070.png` | `fceb399d029f5d876daf2c12f218c9ba1fcce8b5495b431a80c48e6376668352` |
| `Kerosene/pricedown/w_071.png` | `2b4629e17000067178231df87aa150370915f29b614fd6107ab5a2e127be0d49` |
| `Kerosene/pricedown/w_072.png` | `8bef0d5278e059097b1e858fbfbdbdda3a15d119bb5f5bba0b9eb297104dd331` |
| `Kerosene/pricedown/w_073.png` | `38d4366eab6862d74386e5f9489320121ef7be059f7fdfb845b49337f1f520d9` |
| `Kerosene/pricedown/w_074.png` | `2e23afd83e48834246de184812b4da926cde2333bb3002453d434212f3cb147d` |
| `Kerosene/pricedown/w_075.png` | `43897158f7a2190a9f38aec78f400555502880db83cc2053f9f929739b51727f` |
| `Kerosene/pricedown/w_076.png` | `04d2e88bf7535165bfc715e362fc37e03b34d07ae640e7c203fd98afe0208757` |
| `Kerosene/pricedown/w_077.png` | `1157175cca27fc49f031dac66a427e34fef9ae6c7b1e092f240b22923a548653` |
| `Kerosene/pricedown/w_078.png` | `734fbebc0544d20a0d1d7908e3f78d636ffedf6ddd127ece26dd90ed63058205` |
| `Kerosene/pricedown/w_079.png` | `b606c4431ccf433555d4293015c34cca84dd0cb1c5b757e6a8392a949015c250` |
| `Kerosene/pricedown/w_080.png` | `dee15d6a6195a7ac90ae448eb04d9e15f52ecce4f6981314e7b025c4e761b5bc` |
| `Kerosene/pricedown/w_081.png` | `8bc6e4376eed013cb76bbf0806fd08949522b251d9ea04214a9ce02037fdbc70` |
| `Kerosene/pricedown/w_082.png` | `f203a73406cea473e7574bc76d2d6a0abea478b5320d690054ebb8e41b52b972` |
| `Kerosene/pricedown/w_083.png` | `c316ec2390e449629070854c3ceb26eb343c771d6cb5b0e1925f0e57568c894a` |
| `Kerosene/pricedown/w_084.png` | `97cbb881ffc6b6b418aea41e801f0b71726708042b651f0f7c7a5cbc9a6b5219` |
| `Kerosene/pricedown/w_085.png` | `4a31654e476567aa7bd9dc737aeccf9256e2e7ea97d363d6af07322dc39af68b` |
| `Kerosene/pricedown/w_086.png` | `2552002e7162b8358e9cd362812fe1815be4bfa026026801b817e1a86f4bacb3` |
| `Kerosene/pricedown/w_087.png` | `d2ec8d0c3ce94e44fe8a54c8355d2f062d9a5a8bb3535e21f0da0e9c5548a6ed` |
| `Kerosene/pricedown/w_088.png` | `268f9c8d28a059817e15be3e5e84c0bf2d10a51695189e9f83632ad366a8f298` |
| `Kerosene/pricedown/w_089.png` | `0967d3aeeb9d2cba776c2f26fb6df581cab2c2b5e74a60daa2eca644000e6d0c` |
| `Kerosene/pricedown/w_090.png` | `f6d60dd999cc4bc7a0bb88b57d454978f4fada14fc83719f5a940326e9a66ed7` |
| `Kerosene/pricedown/w_091.png` | `33a5429ef6b66d6dde7bc06e8b03b25475a49f3a8f160760c47c390d4c1b96fc` |
| `Kerosene/pricedown/w_092.png` | `a0af7ac26356715ad7440b0d6f3fe0693b205dcde6cc491ea9e46b8ac79a27f0` |
| `Kerosene/pricedown/w_093.png` | `b3fd129a161efb4efcb7326bddbdb83ad51ce8ebebd3968bc0ba03a64dd288d3` |
| `Kerosene/pricedown/w_094.png` | `23f545a80c06a8649f390200d3c367e6f66cf3b2bd021ba7f662b0d742205d5e` |
| `Kerosene/pricedown/w_095.png` | `73de4f6612b761c6d9198022f7a5fbde0cfbe19b9494b5918ee863aa6883c8f3` |
| `Kerosene/pricedown/w_096.png` | `8c1c61e8e6e161cdeb3994ccb8f7d34957951a8e2a3ebb6a88158492a8ab1cf2` |
| `Kerosene/pricedown/w_097.png` | `34e2c68318cdc8d6fba58591f2d241eb328939c21506c2a5d416691521097551` |
| `Kerosene/pricedown/w_098.png` | `29a32d087fb1e540b545aea7644c0f0ad5372d63deb55ebf6cb36b52db41f340` |
| `Kerosene/pricedown/w_099.png` | `b1e26699edf257ec2c8568797162e4273171889392f8419343986337a4da3f0e` |
| `Kerosene/pricedown/w_100.png` | `652fb5b821ebcb4b01041da4de4e9e1a96180b78d947dc12146512da94975132` |
| `Kerosene/pricedown/w_101.png` | `10acce3e5ade22a70be7afcca0990d17dbbe2c96405aee0947f45c88e05da317` |
| `Kerosene/pricedown/w_102.png` | `fceb399d029f5d876daf2c12f218c9ba1fcce8b5495b431a80c48e6376668352` |
| `Kerosene/pricedown/w_103.png` | `59ff005e07cb26678520e93c95ebb347b2eca756574d71bbe875c55937f5d684` |
| `Kerosene/pricedown/w_104.png` | `320697aff5923581353d7d7405c6ea85000a9b3c1fe5a66ae936c05af45b6410` |
| `Kerosene/pricedown/w_105.png` | `38d4366eab6862d74386e5f9489320121ef7be059f7fdfb845b49337f1f520d9` |
| `Kerosene/pricedown/w_106.png` | `2e23afd83e48834246de184812b4da926cde2333bb3002453d434212f3cb147d` |
| `Kerosene/pricedown/w_107.png` | `43897158f7a2190a9f38aec78f400555502880db83cc2053f9f929739b51727f` |
| `Kerosene/pricedown/w_108.png` | `04d2e88bf7535165bfc715e362fc37e03b34d07ae640e7c203fd98afe0208757` |
| `Kerosene/pricedown/w_109.png` | `1157175cca27fc49f031dac66a427e34fef9ae6c7b1e092f240b22923a548653` |
| `Kerosene/pricedown/w_110.png` | `734fbebc0544d20a0d1d7908e3f78d636ffedf6ddd127ece26dd90ed63058205` |
| `Kerosene/pricedown/w_111.png` | `b606c4431ccf433555d4293015c34cca84dd0cb1c5b757e6a8392a949015c250` |
| `Kerosene/pricedown/w_112.png` | `4bd983841da92d1ce98d574cac9aa9d81e5e9f6b5bac498046a6d1ddebde1344` |
| `Kerosene/pricedown/w_113.png` | `d16b05704f7c4bb2028208c52306e57cf33607870cd3995a93d57f8b389629d0` |
| `Kerosene/pricedown/w_114.png` | `f203a73406cea473e7574bc76d2d6a0abea478b5320d690054ebb8e41b52b972` |
| `Kerosene/pricedown/w_115.png` | `c316ec2390e449629070854c3ceb26eb343c771d6cb5b0e1925f0e57568c894a` |
| `Kerosene/pricedown/w_116.png` | `97cbb881ffc6b6b418aea41e801f0b71726708042b651f0f7c7a5cbc9a6b5219` |
| `Kerosene/pricedown/w_117.png` | `e8e9aa216226fb9d588fab0c1c6ead972edbaf04f21190d88942ea5db5670d3e` |
| `Kerosene/pricedown/w_118.png` | `2552002e7162b8358e9cd362812fe1815be4bfa026026801b817e1a86f4bacb3` |
| `Kerosene/pricedown/w_119.png` | `d2ec8d0c3ce94e44fe8a54c8355d2f062d9a5a8bb3535e21f0da0e9c5548a6ed` |
| `Kerosene/pricedown/w_120.png` | `268f9c8d28a059817e15be3e5e84c0bf2d10a51695189e9f83632ad366a8f298` |
| `Kerosene/pricedown/w_121.png` | `80758d8c4727abd70f3c66d3b25441907e12ce0ad304200c04a82904e2b88526` |
| `Kerosene/pricedown/w_122.png` | `f6d60dd999cc4bc7a0bb88b57d454978f4fada14fc83719f5a940326e9a66ed7` |
| `Kerosene/pricedown/w_123.png` | `ef4f94bd8244600c77c05025a63012c3a006ac4ef337f0ce2ebdcfd955d4a47f` |
| `Kerosene/pricedown/w_124.png` | `befedcbc443753c4c5fe8657136d450dfc7d5fe4a1f5986ab6389d8e5cd8c15c` |
| `Kerosene/pricedown/w_125.png` | `4e188b2c80b5df68b36f870aeadd09d9d99f34ed3cbaef3ae9a407948058fe92` |
| `Kerosene/pricedown/w_126.png` | `75ec52b0f9023b8ba7395c7735cd617edce3d1b523506db6377b19743fa563a2` |
| `Kerosene/scenarios.txt` | `39515a2c3b1048191f356ba6e0fc1dec51168efe8694e368382eda0ef39e4ab3` |
| `Kerosene/settings.ini` | `e55f33458f4a125e56d062474924149314458eab3768a87b30f1c599f1673aa7` |
| `Kerosene/themes/README.txt` | `d16b6f03b5620e46c9b719c6c1ea1919258bbdf9192ea9454c339a2117685ff3` |
| `Kerosene/themes/midnight_gold.ini` | `dd6d75a6be96ebed0d2d625dcf317953cff91fea2f9f81e714ff61accc336747` |
| `Kerosene/vehicle_model_parts.txt` | `755fd95efe6d97f6240ad0b6eca0e694fe6dd0cc577cf5af9b3f25140d31c5b0` |
| `Kerosene/vehicle_parts.txt` | `87cbf962531a55ee1f863475aaa4d69c3ce7d858577d7453526d044400f725f0` |
| `Kerosene/vehicles.txt` | `73c3a90d3b168d8a47b72a13b82777cae7ca14cc0e5ab26ec784a962ed984711` |
| `Kerosene/weapons.txt` | `948706b455f635fcb5314b73e3a72bf998e55e6aa6ffa7210957f226a02f0259` |
| `Kerosene/xmas/bokeh_gold.png` | `d8e6534800ae82d523451de514e294ff893f7995d63ce58afae262eeef7047de` |
| `Kerosene/xmas/bokeh_green.png` | `e84ff3413089a9ff77aa8a2172275698f9038bd07dbc5525824a46dca74bf938` |
| `Kerosene/xmas/bokeh_red.png` | `be76072b64808b7065eb35f162d90c73d3a9e866ddb6640377f8a5e09644602e` |
| `Kerosene/xmas/bulb_blue.png` | `06bc42099b9aa7d137ea3008824114cdc0bfd74b7d7b141d18cdf4d49507a118` |
| `Kerosene/xmas/bulb_gold.png` | `6cdade9c296270e2e85d334acaf22c2640b82e1e8888848f27d471addda1e96e` |
| `Kerosene/xmas/bulb_green.png` | `52cbdbb0d1179219547f02e396a896428aec5a7ef034005af19828c714f7a612` |
| `Kerosene/xmas/bulb_red.png` | `81e5c1194fc44043e5640018536859e455b7c9d3805c613111378a73cab28115` |
| `Kerosene/xmas/bulb_white.png` | `603e9e4461dcb947bb99be27657b48a363570620dd5188a40ddb2caf2420ce2c` |
| `Kerosene/xmas/dot.png` | `8bb55215417525410c28c81a6803e6e090e275698e4c548881a2ba7db1a8ee92` |
| `Kerosene/xmas/flake_0.png` | `35a0e65c1fe0daf22aa2e3e216d46395cd4f8bda8874d7b8493e71677d3272d2` |
| `Kerosene/xmas/flake_1.png` | `d5b138030e1d04df43cb42fe714b13a86ba9603fc3e44d651794b03b674493f2` |
| `Kerosene/xmas/flake_2.png` | `a35d2bfece6232a3c37bd012901fc0e5588a715a36f5a05a23fa515b562f3967` |
| `Kerosene/xmas/flake_3.png` | `f2194d18be6548a5d96cb94e33bb6965b590d107233fdad268fce3650440d825` |
| `Kerosene/xmas/glow_blue.png` | `15761040a68e7594c27c74deb1e5e97260e94ce28f5654e53bdb95c551b59d05` |
| `Kerosene/xmas/glow_gold.png` | `7f9218c9149ab43750812315103ad7e559d85002ba1913f8eace646cc02986ee` |
| `Kerosene/xmas/glow_green.png` | `82f8edf90d69a858a4df5d9207af0595fefb6d7710e481592ba484623b1ba958` |
| `Kerosene/xmas/glow_red.png` | `57939d16a1456d0a8c1e8c7b837f9f232c135414034dc6b0c595fc1afed3c493` |
| `Kerosene/xmas/glow_white.png` | `25a50eb8094a14bd12551157d28f689c0c9c50446dba001754b1dafcac266655` |
| `Kerosene/xmas/holly_left.png` | `8be17c46e7dbbc18fddacf3c356e03a15decd542edc7041b881771ee2e4d7b1e` |
| `Kerosene/xmas/holly_right.png` | `2787551101caa3e59f27b9b13cb96f752ce7fd1632fac19ee35e93c6a3d621ed` |
| `Kerosene/xmas/snowcap.png` | `44b48f1404f1c82a61ca86fc91eaadf899065e7a3d00b059953559c2e9a87404` |
| `Kerosene/xmas/star.png` | `b4dbfd596a7d65926f67bb8bb1974e9466fe9709bfcdd5e5332eb5a99ffd442d` |
| `Kerosene/xmas/stripe.png` | `a48802f232f5171f7e2f796979239257e9ced229899fc87c0b32314960a074ab` |
| `ViceHook.dll` | `f9925ee7590e8d06f4d4e8a0e1ea7922a268b86b993008e852df206a63cd406b` |

### Arquivos do ZIP fora da instalação

Os instaladores, atualizadores, proxies, SDL3 e documentos avulsos não são necessários para a descoberta pelo carregador nativo. Excluí também os quatro scripts de atualização e instalação internos a `mods/Kerosene/` para evitar alterações em outras instalações.

| Caminho | SHA-256 |
|---|---|
| `CHANGELOG.md` | `472ca8e0667d18e383fee69acb0e1703fc08ed2f5cfed46122124b6d32178f08` |
| `INSTALL.txt` | `fa28537f159b39086267e201323538cf6acf6067838d2e965e09eb51b2ddd4fa` |
| `bin/xinput1_4.dll` | `a186b0f93585a7c9a2561207bd9f362127dd94f3e9dc6ba9b7fcc0b34f196089` |
| `install.bat` | `8e89924ff396ba02330a6b73f3a4252716df86636ab8d60714368a17e2575cf9` |
| `install.sh` | `28c679636115ccfab7849d089d40a589a18a0e4c826d52fb3a33515a963a4f8d` |
| `licenses/Kerosene-LICENSE.txt` | `b02fe5bfe7a3d44c52223b68621d5455e01a3e0e5694893b59c42a4f1e9ecd18` |
| `licenses/SDL3-LICENSE.txt` | `1c040b8271b37e5076359f8fd54240e371114112924d2df81ef87c7d6a1dfdfd` |
| `licenses/THIRD-PARTY.txt` | `72527036e1185c11e037fffb1c0aa9012af852026083ef0935a5f566c9d9f49d` |
| `licenses/ViceHook-LICENSE.txt` | `9e8d8a269b27678d68d53ad7bc4289829d007ada86c7d6bd1e9b8234d0905013` |
| `licenses/ViceHook-NOTICE.md` | `a5815198372ac36adeea0e5dbf32534482264b064567351b66c2068980b575f0` |
| `mods/Kerosene/update.bat` | `8211774ed2770d0c96a871b5e239a7cf8d8df2b235da49e2a9b30f38981e1b6a` |
| `mods/Kerosene/update.sh` | `0b6fb9ed4270c8ace367e8247a70dc1ecf063360379a179d72fda1c2b2190ccb` |
| `mods/Kerosene/updater/install.bat` | `8e89924ff396ba02330a6b73f3a4252716df86636ab8d60714368a17e2575cf9` |
| `mods/Kerosene/updater/install.sh` | `28c679636115ccfab7849d089d40a589a18a0e4c826d52fb3a33515a963a4f8d` |
| `sdl3/SDL3.dll` | `6cffcf8abea2d0368ac7685e1e9bdf02a4f8d02bc33f623801f5898de70c9aa1` |
| `update.bat` | `8211774ed2770d0c96a871b5e239a7cf8d8df2b235da49e2a9b30f38981e1b6a` |
| `update.sh` | `0b6fb9ed4270c8ace367e8247a70dc1ecf063360379a179d72fda1c2b2190ccb` |

### Entradas de diretório do ZIP

- `bin/`
- `sdl3/`
- `mods/`
- `mods/Kerosene/`
- `mods/Kerosene/locales/`
- `mods/Kerosene/pricedown/`
- `mods/Kerosene/themes/`
- `mods/Kerosene/updater/`
- `mods/Kerosene/xmas/`
- `licenses/`

