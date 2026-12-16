# Sant Launcher — atualização de 15/12/2026

Release pronta em **Sant Launcher.new.exe**. A instalação continua intacta. Execute **Atualizar Sant Launcher.cmd** e feche o Sant Launcher normalmente. O atualizador aguarda a saída, confere o SHA-256, substitui o arquivo com backup local e reabre o aplicativo. Se a conferência após a troca ou o comando de abertura falhar, restaura o executável anterior. O backup recebe o nome Sant Launcher.anterior-<id>.bak.

## Recursos

- Início e Progresso oferecem **Encerrar jogo** quando a consulta em segundo plano encontra SantVi.exe, vodka.exe ou game_scarlett_master.exe. O diálogo mostra processos e PIDs e pergunta “Progresso desde o último save será perdido. Encerrar agora?”. O launcher verifica o alvo, pede o fechamento da janela e só força o encerramento se o processo continuar aberto após quatro segundos. A própria preparação VSH5 não habilita esse botão.
- Ferramentas e Diagnóstico incorpora **Shader Heap NVIDIA 2048 MiB (Admin)**. A ação solicita UAC com ShellExecuteW e runas para o CMD oficial da Next. A janela do script informa o resultado.
- A mesma tela consulta TdrDelay como DWORD. Sem o valor, mostra “2 s (padrão do Windows)”. Uma falha de leitura aparece como indisponível. As ações elevadas alteram somente esse valor em GraphicsDrivers, verificam o resultado de reg.exe e orientam a reiniciar o Windows. A opção de aumentar não reduz um tempo já superior a 10 s.
- Em Saves e Cache, a Next oferece **Preparar shaders (VSH5)** e **Abrir prepare.log**. O launcher verifica o hash do executável selecionado e executa somente `SantVi.exe prepare-shaders`. Usa LARP_CACHE_DIR, LARP_SHADER_REPLACE, LARP_GAME_DIR e LARP_DATA_DIR do catálogo. Exibe tempo, progresso quando disponível, contagem final, código de saída e falhas. As duas saídas vão para `logs\prepare.log` na raiz do launcher. A medição do cache é renovada ao terminar.
- **Diagnóstico da última sessão** consulta o diretório mais recente pelo nome datado da sessão da Next, até 128 KiB finais de cada log e o código de saída de sessao-resultado.json. Classifica falhas da GPU, de leitura e de memória, saída limpa ou registro inconclusivo. O histórico completo também é carregado em segundo plano. Início e Diagnóstico avisam sobre RTSS com geração de quadros e sobre economia de energia.
- Permanecem os ajustes da v0.7.5 para frame_warp_reach, rain_fix, neural_rendering, neural_rendering_scale, first_person_fov, depth_of_field e FSR, a medição de shaders e pipelines e as mensagens de erro de gravação. Foram reutilizados os componentes de navegação, linhas, avisos, rodapé, controles e fundo existentes. Nome, VERSIONINFO e ícones foram preservados.

## Testes e verificação

A suíte anterior instanciava o ambiente pessoal repetidamente. Cada snapshot varria até 36 sessões, analisava logs completos e verificava hashes de executáveis e SDKs. Testes de despacho abriam subprocessos PowerShell e aguardavam suas saídas. A proteção de gravação também detectava o próprio Cargo como processo pesado. Foram eliminadas essas dependências da suíte de unidade. Não há um rastreamento da execução interrompida que identifique um único ponto de bloqueio.

Os cenários do launcher recebem catálogo, matriz, INIs, fila, executáveis fictícios e receitas em pasta temporária própria sob app/target. O teste de gravação executa a persistência real com backup e restauração nessa pasta. O detector de processos do launcher de uso continua ativo. Os testes de despacho inspecionam os comandos antes da execução. O redirecionamento dos dois fluxos e o tratamento de saída foram exercitados com um processo de teste.

- `cargo test --offline --locked -j 4` passou em duas rodadas completas consecutivas. Na última, 53 passaram, 0 falharam, 0 ignorados e 0 filtrados em 1,44 s de execução dos testes. A contagem inclui 10 testes das ferramentas e 3 da integração com a interface.
- `tests/video-next.tests.ps1` passou em 1 de 1 script, com os 7 grupos de verificações concluídos e a resposta “Video Next: OK”.
- Interface verificada por renderização egui fora da tela em 920×580, 1280×720 e 1440×810. Cobertos o rodapé de Progresso, o diálogo de encerramento, o cancelamento, a mudança de PID, o diagnóstico e as linhas de cache. Não houve inspeção visual na área de trabalho.
- `cargo build --release --offline --locked -j 4` passou. Permanecem dois avisos de código sem uso em effective_ini_label e paint_palm_silhouettes.
- VERSIONINFO 1.0.0.0 conferido. ProductName, FileDescription e InternalName indicam Sant Launcher. OriginalFilename indica Sant Launcher.exe. As 7 de 7 imagens RT_ICON conferem byte a byte com o ICO, o grupo RT_GROUP_ICON confere e o PNG está embutido.
- Atualizador exercitado em cópia de teste com dois programas inofensivos. Passaram a espera, troca, conferência do backup, reabertura, rejeição por hash divergente e restauração após falha ao abrir.
- Na verificação de leitura, a entrada da Next apontava para dacc6c0547bde89cf63e8272e2cabfffef78cfa2. O hash de SantVi.exe correspondia ao catálogo e os quatro diretórios da preparação existiam.

Não foram iniciados o GTA VI nem o runtime real. Não houve elevação, alteração de registro ou perfil NVIDIA, encerramento de processo real de jogo ou troca do aplicativo instalado. O catálogo, a matriz, os scripts de jogo, os INIs e os saves de uso não foram editados por esta intervenção. O funcionamento com a GPU e o UAC reais ainda precisa de validação em uso.

## SHA-256 conferidos

| Arquivo | SHA-256 |
| --- | --- |
| app\target\release\lancador.exe | FE618C7BA94485F863BED826EFFAC6D3DE7C37A967F0C6FF0345B4D5EE0D5225 |
| Sant Launcher.new.exe | FE618C7BA94485F863BED826EFFAC6D3DE7C37A967F0C6FF0345B4D5EE0D5225 |
| Atualizar Sant Launcher.cmd | BC9524430E82FAAC0EADA0139CB33317814442E65E23610163D0C3AC8CAF55D1 |
| Sant Launcher.exe | C67C2551769F1E2EFECB427017DB3D94A72C8C8B5F0C95032237AAD0920D66B6 |
| app\assets\sant-launcher.ico | 5778BA6DBA0B9BF40CFF6E885ADE1ABE90C7A328331739A3119C64C5C427A1CF |
| app\assets\sant-launcher.png | 65B444DA185EE00E2BE03F55367662496EC145FBFA94F129FD51E93368EA87EA |
