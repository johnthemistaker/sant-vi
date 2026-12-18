# A/B do shader heap NVIDIA para Sant-VI NG C2

O ensaio requer autorização do João para gravação persistente no DRS. As duas condições usam o mesmo executável, driver e pacote C2. A medição roda como usuário comum.

- Braço A. Associação e valor efetivo originais, registrados pela inspeção. Guarde perfil base, global e do aplicativo, localização e valor do DWORD.
- Braço B. Perfil local novo, com associação somente a `larp.exe` e exatamente `0x001ABC0F = 0x40000000`. C1, C2 e a CNF de referência têm executáveis com o mesmo nome, então feche todos antes de alternar e mantenha os outros braços fechados durante B.

## Antes de aplicar

1. Com os runtimes encerrados, rode `python -I <CNF-referencia>\ferramentas\nvdrs.py inspecionar --json <captura>\drs-A.json`. Verifique a versão e o ramo do driver, associação e valor efetivo. Se `larp.exe` tiver um perfil próprio, registre e interrompa a aplicação desta receita para que o coordenador trate o conflito.
2. Em terminal administrativo dedicado ao DRS, use `python -I <CNF-referencia>\ferramentas\nvdrs.py exportar --saida <captura>\antes.nvdrs`. Guarde a inspeção adjacente e SHA-256 do backup. Compare a inspeção com A.
3. Depois da autorização, use `python -I <CNF-referencia>\ferramentas\nvdrs.py aplicar --registro <captura>\heap1g.json --perfil "Sant-VI NG C2 - shader heap 1 GiB" --exe larp.exe --valor 0x40000000`. O script cria o perfil apenas com o aplicativo e a opção pedidos, verifica o estado em sessão antes de salvar e relê após salvar. Preserve o registro e faça nova inspeção independente `drs-B.json`. Confirme a associação ao perfil novo, o valor literal, os estados base e global e a ausência de alterações em outros executáveis comparáveis.

## Medição e restauração

1. Execute blocos cruzados A/B e B/A com a mesma identidade do exe, mesma política de pipelines e memória, rota e save equivalentes, aquecimento e estado inicial de cache documentados. Guarde o snapshot DRS em cada corrida. Mantenha FG e Reflex desligados e a configuração visual constante.
2. Meça P50/P95/P99 e máximo de latência por criação de PSO quando a instrumentação fornecer eventos individuais. Registre contagem e tempo agregados separadamente por origem e política, startup até input, fases de render e trecho interativo, VRAM/budget/residência, Working Set, RAM, erros `DEVICE_REMOVED` e estabilidade. Compare também o estrato de cidade densa do launcher C2. Se o ensaio variar retenção, faça a comparação dentro de cada política.
3. Ao sair de B, encerre `larp.exe` e restaure com `python -I <CNF-referencia>\ferramentas\nvdrs.py restaurar --registro <captura>\heap1g.json`. Preserve a inspeção pós-rollback e compare com A em associação e valor efetivo, perfil global, perfil base e inventário. O comando só remove o perfil se a identidade, aplicativo e valor continuarem os registrados. Se houver divergência, preserve o estado para análise do coordenador. Restaurar o banco completo exige uma decisão separada e conferência de alterações legítimas ocorridas no intervalo.
4. Considere adoção somente se os blocos mostrarem benefício repetível e estabilidade e memória compatíveis. Uma corrida sem `DEVICE_REMOVED` sozinha é evidência de exposição limitada.

[E] Referência local em `C:\Users\joaop\Projetos\CNF-referencia\ferramentas\nvdrs.py`, funções `cmd_inspect`, `cmd_export`, `cmd_apply`, `verify_ours` e `cmd_restore`, e `LEIA-ME.md` §4. A interpretação nominal de tamanho de reserva virtual ainda depende da validação experimental no driver em uso.
