from snapshot import *
v=read(work/'evidence/verified.json')
g=read(work/'evidence/host-proof.json')
m=read(dest/'Jogar/manifesto.json')
check(sha(dest/'Jogar/bin/vodka.exe')==g['exe']==v['sha256'],'release')
files='\n'.join(f"- [{item['command']}](C:/Sant-VI-dev/experimentos-32/{item['command'].replace(' ','%20').replace('+','%2B')})"for item in v['profiles'].values())
s=f"""# Sant-VI 3.2 • variantes de mesh para João

Release local `{v['revision']}` na branch `sant/32-mesh-experimental`, um commit sobre `5c6e86d`. SHA-256 do executável `{v['sha256']}`.

## Abrir e comparar

{files}

Abra um perfil de cada vez e mantenha a janela do atalho aberta. Para um teste curto faça 01 → 04 → 05. Em seguida use 02 e 03 para separar as transformações. Comece do mesmo save e percorra a mesma rua em movimento, com os mesmos marcos, horário, clima e aplicativos de fundo quando possível. Um exemplo é sair do estacionamento, passar pela oficina, cruzar a NW 3rd Ave e seguir até o outro lado do viaduto. O cais parado serve apenas como carga leve. Registre todas as travadas. Separe a primeira travessia da repetição aquecida, sem comparar a primeira de um perfil com a segunda de outro. Se precisar confirmar uma diferença, repita o par em ordem inversa. O cache de driver global segue intacto e pode introduzir efeito de ordem.

Cada atalho mantém o próprio progresso em `perfis/NN/data`, o próprio cache e diário em `perfis/NN/cache`, e cria uma pasta com logs e temporários por execução em `perfis/NN/sessoes`. O progresso não retorna automaticamente à instalação de uso. A origem para todos é o SARC0015 v398, de 17h57. A sessão `{session}` tinha outros programas abertos. Serviu apenas para confirmar identidade e uso dos shaders. Não extraí comparações de desempenho dela.

Os perfis compartilham uma release e o conjunto de recursos somente para leitura. O 01 usa a rota nativa de B no mesmo executável, sem as duas transformações. Ele é um controle experimental separado do 01 pessoal. O 05 muda somente WATCH_BATCH em relação ao 04, além dos identificadores e caminhos privados. Todos mantêm F9/F10 da 3.2, Series X 1920×1080, DLSS Qualidade K, 40 FPS, Full, RT FP32, FG e RR desligados, FRONTIER 640, PIN_CACHE, REFILL, COPY_ORDER e WATCH_SWEEP. O ambiente de inicialização fixa FG desligado mesmo que o arquivo privado herdado contenha 2x. EMPTY_BLOCK e os demais braços experimentais continuam desligados.

## Por que o código chega ao driver

O corpus de laboratório `095d38c` foi validado pelo Windows SDK em quatro combinações, seis programas por combinação. Reaproveitei as 24 saídas conferindo seus hashes com [a matriz original](../fase32-20261212/evidence/gpu-matrix.json). A release embute apenas os cinco DXIL modificados distintos. Preservei o código-fonte do tradutor e o formato VSH1. O tratamento em `pipeline/host.rs` ocorre depois da tradução ou recarga do cache e da escolha de substituições. A mesma função recebe o código final usado para o nome do blob e para o subobjeto MS de CreatePipelineState. O pixel e o estado do PSO continuam os originais, inclusive na variante quad.

O seletor verifica estágio, identificador curto e o BLAKE3 integral do contêiner do título, do DXIL de entrada e da variante. Os três contêineres estão no catálogo da instalação e os três DXIL nativos coincidem byte a byte com os VSH1. Não há substituição ativa para esses meshes no conjunto distribuído. Uma substituição futura ou divergência de identidade preserva o caminho nativo. Uma recusa da variante pelo driver tenta novamente com o programa original e sua chave. Uma preparação adiada por blob já existente é registrada como adiada.

- `adc5c689b0552cc2` possui versões UMAD, ISSUE e combinada distintas. O pixel `64ea0f3428db6a24` permanece igual.
- `a6a6702e5c2a8ba9` e `df4b2c7798c14c90` não têm multiplicação e soma elegíveis. No 02 permanecem nativos. No 04/05 usam ISSUE, igual ao 03 em bytecode, com chave separada para a combinação. Os pixels `43fc2af1f70920f1` e `d9fcb8a4425fc59b` permanecem iguais.
- ISSUE desloca 12 leituras no total, com operandos conferidos na bancada. UMAD contrai aritmética inteira modular de 32 bits. A redução de tempo ou igualdade visual em cena não pode ser inferida dessa prova.

No `play.err`, procure `S32 mesh configuration`, `S32 mesh PSO ready`, `S32 mesh native path` e `S32 mesh driver refusal`. Os campos requested, loaded, key, blob e dxil discriminam a solicitação, a criação aceita, o programa e as identidades. O campo reason identifica o caminho alternativo, inclusive no-eligible-umad. Um PSO pronto na carga não comprova um draw. Para verificar uso, cruze a chave com `draws: mesh` nos blocos cardzones. A ausência de uma chave entre as zonas mais caras não prova ausência de uso. A leitura inicial da sessão de origem não reconheceu a cor ANSI no separador. Após normalização, confirmaram-se 48, 47 e 47 blocos, respectivamente, conforme [usage.json](evidence/usage.json).

## Integridade e limites

O validador distingue VICBLOB1 com comprimento e BLAKE3 de VICMAN01 com identidade e pares de chaves de 16 bytes. O manifesto antigo com 6.432 registros ficou arquivado no S. Cada perfil reconstrói seu próprio índice, que inclui diretório, hash da build, ambiente, tradutor, módulos, samplers e substituições. A primeira abertura pode custar mais. Os novos DXIL nunca usam a chave do PSO nativo. Arquivos não alvo mantêm os bytes e nomes originais. A comparação de cada inventário inicial inclui {v['common']['shader']} traduções, {v['common']['blob']} blobs, {v['common']['data']} arquivos de dados e {v['common']['other']} outros arquivos comuns. Os diários contêm {m['historico']['rows']} observações iguais no corpo, com cabeçalho e época próprios. O marcador de propriedade do diário original não foi copiado.

O [teste do caminho de criação](logs/host-0175fa2.log) exercitou base e quad nos quatro modos e três alvos, com callback de criação simulado, identidade inválida, recusa e adiamento. Os nomes foram recalculados independentemente em Python. Das 33 regressões selecionadas, duas são ignoradas por padrão, 30 passaram no grupo e uma falhou ao remover uma pasta temporária com erro 145. [A repetição isolada](logs/retry-0175fa2.log) passou sem alterar o teste. A verificação do pacote foi ajustada à instalação manual com 195 arquivos registrados, em lugar da contagem da bancada. Todos os 194 arquivos registrados além do executável mantiveram o hash anterior.

Os cinco atalhos passaram em `--dry-run`. Por perfil houve oito amostras reais de NVML/GPM a 250 ms na RTX 5060 Ti, driver 621.40, e cruzamento com 48 intervalos simulados em gpu-blocos.csv. A pasta temporária da prova é descartada. Os resultados estão em evidence/dry-01.json até dry-05.json. O watchdog permanece ativo nos atalhos reais. Não houve jogo, Vereda, replay ou automação de entrada. O teste não comprova a aceitação pelo driver em gameplay, o custo do aquecimento, o FPS ou a paridade visual. Observar estabilidade, artefatos, p95/p99, pausas e orçamento DXGI no mesmo percurso.

[Auditoria final](evidence/verified.json) com {v['original_verified']} arquivos de origem preservados e {v['private_files']} arquivos privados sem compartilhamento físico por hardlink. C livre de {v['before']/2**30:.2f} GiB para {v['after']/2**30:.2f} GiB. O saldo inclui outras atividades do computador. Os hashes DRS permaneceram iguais. Para voltar à rotina pessoal, use o 01 da pasta manual-5c6e86d. Os atalhos experimentais não dependem do S ou D.

[Prova de identidade](evidence/host-proof.json) · [Patch binário reversível](mesh.patch) · [Manifesto instalado](C:/Sant-VI-dev/experimentos-32/Jogar/manifesto.json)
"""
(work/'ENTREGA.md').write_text(s,encoding='utf8')
with (work/'PROGRESSO.md').open('a',encoding='utf8') as f:f.write('\nRelease concluída e cinco atalhos verificados. Ver ENTREGA.md e evidence/verified.json. Gameplay pendente com João.\n')
print(v['common'],len(v['package']),v['original_verified'],v['private_files'],v['before']/2**30,v['after']/2**30)
