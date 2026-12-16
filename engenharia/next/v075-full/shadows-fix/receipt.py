from install import *
from pathlib import Path
import re,datetime
d=read(work/'installed.json')
assert git('rev-parse','HEAD')==d['commit'] and not git('status','--porcelain')
assert d['sha256']==sha(exe)==read(build)['files']['bin/SantVi.exe']
assert d['marker'].encode() in exe.read_bytes()
assert read(work/'before.json')==read(work/'after.json')
before=read(work/'before.json')
assert not target.exists()
assert inventory(installed)==read(work/'original.json')|d['new']
assert sha(ini)==before['settings'] and sha(bindings)==before['bindings'] and sha(profile)==before['profile']
assert read(work/'post-plans.json')['python']['code']==1
assert all(sha(Path(d['backup'])/p)==h for p,h in d['original'].items())
release=(work/'release.log').read_text(encoding='utf-8-sig')
duration=next(l for l in release.splitlines() if 'Finished ' in l and 'release' in l).split(' in ')[-1]
stats=read(work/'tests.json')
tests=['larp --bin SantVi subrender','larp-shader --test shadow_atlas','larp-gpu --test v072_cache_compat','larp-gpu --lib pipeline::host','larp-gpu --lib pipeline::manifest','larp-gpu --lib pieces','larp-gpu --lib framewarp','larp-gpu --lib rt::']
table='\n'.join(f'| [{label}](shadows-fix/{k}.log) | {n} | {i} | 0 |' for label,(k,(n,i)) in zip(tests,stats.items(),strict=True))
hashes='\n'.join(f'| {label} | `{n}` | `{v}` |' for label,(n,v) in zip(['Half','Full','Quarter','Eighth','FullAdaptive'],d['new'].items(),strict=True))
ids=', '.join(f'[#{n}](shadows-fix/{n}.diff)' for n in (1614,2460,3051,3186,2438,3009))
idle()
report=f"""# Sant-VI Next v0.7.5 · correções de sombras e gravação paralela

Instalação local verificada em {datetime.datetime.now():%d/%m/%Y às %Hh%M}. O jogo e a interface do Sant Launcher permaneceram fechados. Os dois modos secos PowerShell passaram. O verificador Python independente continuou recusando o mesmo arquivo de controles que já divergia antes.

## Identidade e arquivos instalados

- Branch `sant/v075-full` em `S:/Sant-VI-dev/engenharia/next/src`
- Base `{old}` com SHA-256 do executável `{oldsha}`
- Commit único `{d['commit']}` com 14 arquivos e `git diff --check` limpo
- Identificador lido na release e no executável instalado `{d['marker']}`
- [SantVi.exe](C:/Sant-VI-dev/Sant-VI-Next/bin/SantVi.exe) com SHA-256 `{d['sha256']}`

| Passe | Arquivo em bin/shader-replace | SHA-256 novo |
|---|---|---|
{hashes}

## Integração

Diffs obtidos por `gh pr diff` no repositório `skuza-oss/vodka` — {ids}.

- Atlas local RT. Half, Quarter, Eighth e FullAdaptive recebem a entrada do líder ativo de cada tile por operações de wave. Full combina as duas Wave32 de cada grupo de 64, inclusive o voto de histórico, antes da decisão de alocação. Os seis blobs de fonte conferem com os diffs.
- Lighting mantém quatro segmentos e o dimensionamento de seis workers da máquina. Viewports privados por papel, Past46 padrão, preservação de DIL em A2, prioridade do produtor no LPT e desconto da espera na EMA. No pop dinâmico Full, C respeita B também quando A2 já saiu. Há teste de regressão.
- P11 continua em duas partes. A reproduz EndRenderTargets e volta ao cleanup nativo. B solicita a UAV da cor da cena após o CBV de GI e antes do céu. A [inspeção do código da release](shadows-fix/tracker.log) confirma o temporário alinhado de oito bytes, a cópia de seis bytes com cauda zero, o marcador de alteração e o pedido 0x105. Os sete checks e dois pontos de chamada [coincidem com o PE local](shadows-fix/audit.log). A união textual antes dos refinamentos locais reproduziu o blob `10865759f20dfbfa457e7a0f2021b75a604833a5` do relatório B. `LARP_P11_SCENE_UAV` é runtime-only.
- `LARP_LEAN_SHADERS` permanece vazio por padrão. O guard solar NVIDIA tem precedência. A lista explícita segue participando da identidade do manifesto.
- Uploads de geometria em preparo e enfileirados contam separadamente. A submissão só descarrega os enfileirados e o cancelamento acorda quem aguarda. Permanecem o limite nominal de 256 MiB, a exceção de timeout e as proteções Wave C de geração e leitura de constantes.
- Sem mudanças no emissor, shader direcional 191ecaed66eea3b1, variante instalada nvidia-od, HUD-less, Frame Warp, RT, menu, parâmetros de qualidade, configurações ou saves.

## Testes e compilação

Comando comum `cargo test --offline --locked -p` seguido de cada alvo abaixo. O binário declarado é SantVi.

| Alvo e filtro | Aprovados | Ignorados | Falhas |
|---|---:|---:|---:|
{table}
| Total dos filtros | {sum(a[0] for a in stats.values())} | {sum(a[1] for a in stats.values())} | 0 |

Os cinco ignorados correspondem a quatro testes de dispositivo ou isolamento e um microbenchmark. A primeira chamada de compatibilidade não achou Get-FileHash. O [log inicial](shadows-fix/v072-first-psmodulepath.log) foi preservado. Repetição com PSModulePath do Windows PowerShell passou. Em uma cópia temporária via VODKA_SHADER_REPLACE_DIR, os 14 arquivos aposentados foram excluídos e 86 textos foram normalizados para LF, como no procedimento B1. Nenhum DXIL foi normalizado. As 182 linhas históricas continuam no teste, com cinco substituições exatas de SHA-256 e 177 hashes inalterados. BLAKE3 confirmado de fontes e opções `de1ed286d085f02992a2f37b5b621bece5bb234eb3b5a1faab2d39b7f06137dd`.

DXC 1.8.2502.11 do SDK 10.0.26100.0 x64 com `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. Antes dos patches reproduziu [os controles 02737aba304c298a e Full](shadows-fix/controls.txt). O [dump dos cinco DXILs](shadows-fix/dxil.log) confirma Wave32. Conferência dos 196 arquivos na saída de teste, na release e na instalação contra o [inventário anterior](shadows-fix/original.json) e os [cinco hashes recalculados](shadows-fix/new.json). Os outros 191 arquivos permaneceram idênticos.

[Release offline](shadows-fix/release.log) em {duration} por `cargo build --offline --locked --release -p larp`, quatro jobs, CPU nativa, LTO fat, otimização 3 e uma unidade de geração de código. CARGO_TARGET_DIR, TEMP e TMP em `S:/Sant-VI-dev/engenharia/next/temp/target-shadowfix`. Diretório removido depois da verificação. O build.rs também mantém sua saída compartilhada habitual em `src/target/shader-replace`.

## Backup, instalação e verificação

[Índice SHA-256 do backup](backup-130a8771/index.sha256) em `{d['backup']}`. Nove arquivos conferidos, incluindo executável, cinco DXILs originais, build.json, perfil.json e versoes.json. Ausência de SantVi, vodka e game_scarlett_master conferida antes e depois da troca. Arquivos preparados no mesmo volume, substituição atômica por arquivo com reversão em caso de falha. Sem transação única entre diretórios. Nenhuma reversão foi necessária.

Os dois JSONs não tinham campo próprio de build ID. Foi incluído `buildId` com o valor `sant-next-{d['commit']}` junto ao commit. Em build.json foram atualizados os seis hashes. Em versoes.json apenas a entrada sant-vi-next recebeu a nova identidade e o hash do executável. As {d['env']} chaves de ambiente, as demais entradas, perfil.json, epoch `{d['epoch']}` e shaderCacheCommit `{d['shaderCacheCommit']}` ficaram iguais.

- [Catálogo](shadows-fix/post-launcher.log) — `jogar-versao.ps1 -Versao sant-vi-next -Seco`, código 0.
- [Rota direta](shadows-fix/post-direct.log) — `jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json -Modo seco`, código 0. Ambos os planos coincidem e só diferem dos anteriores pelo commit. Series S, 1920×1080, DLSS FG 2×, RR ligado e Frame Warp desligado. manifestoAnteriorEncontrado=true e cacheShadersPreparado=false, como antes.
- [Python antes](shadows-fix/pre-python.log) e [depois](shadows-fix/post-python.log) — `python -B suporte/iniciar.py --dry-run`, código 1 em ambos. O arquivo bin/bindings.ini tem SHA-256 `{before['bindings']}` e o manifesto espera `{read(build)['files']['bin/bindings.ini']}`. Única divergência entre os arquivos do manifesto e o disco. O arquivo e a referência a ele foram preservados.
- `partida/data/7952987A/settings.ini` com SHA-256 `{before['settings']}` antes e depois. Perfil com SHA-256 `{before['profile']}`.
- [Cache antes](shadows-fix/before.json) e [depois](shadows-fix/after.json) com {before['count']} arquivos, {before['bytes']} bytes e a mesma assinatura SHA-256 de diretórios, nomes, tamanhos, horários de modificação de arquivos e hashes individuais `{before['tree_sha256']}`.

Os testes preservam VSH5, chave v2 e entradas do tradutor. Um executável novo muda a identidade do manifesto de aquecimento e os cinco DXILs podem exigir novos PSOs. A execução offline não mede hits futuros, a eliminação visual dos artefatos nem o impacto em FPS.
"""
dest=work.parent/'INSTALACAO-SHADOWS-FIX.md'
dest.write_bytes(report.encode('utf-8'))
assert dest.read_text(encoding='utf8')==report
print(dest,d['commit'],d['sha256'])

