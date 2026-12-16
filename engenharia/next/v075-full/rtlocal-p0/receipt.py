from audit import *
from datetime import datetime
main()
assert not target.exists()
oldstate=read(work/'before.json')
inst=read(work/'installed.json')
proof=read(work/'proof.json')
plan=read(work/'post-plans.json')['launcher']['plan']
duration=next(l.strip() for l in (work/'release.log').read_text(encoding='utf-8-sig').splitlines() if 'Finished `release`' in l)
tab='\n'.join(f"| [{k}](rtlocal-p0/{k}.txt) | `{v}` |" for k,v in inst['new'].items())
meta='\n'.join(f"- [{p.name}]({p.as_posix()}) com SHA-256 `{sha(p)}`" for p in [build,catalog,caps])
text=f"""# Sant-VI Next · sombras RT locais e pilha dos workers

Instalação verificada em {datetime.now().astimezone().isoformat(timespec='seconds')}. Branch `sant/v075-full`, base `{old}`, commit local `{inst['commit']}`. Árvore limpa e `git diff HEAD^ HEAD --check` sem erros. O processo que estava ativo na inspeção inicial terminou por conta própria. Não iniciei o jogo nem encerrei processos.

## Arquivos instalados

[SantVi.exe]({exe.as_posix()}) com SHA-256 `{inst['sha256']}`. Marcador conferido no executável da release e após a cópia `{inst['marker']}`.

| DXIL e dump | SHA-256 |
|---|---|
{tab}

O pacote de testes, a release e a instalação contêm 196 arquivos. A comparação com o [inventário anterior](rtlocal-p0/original.json) preservou 192 arquivos byte a byte, incluindo Full `07c93bfb77fecebb` recompilado com SHA-256 `{sha(installed/control)}`, os dois filtros e a variante direcional.

## Prova no DXIL

[DXC 1.8.2502.11](rtlocal-p0/dxc-version.txt), SDK 10.0.26100.0 x64, `-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect`. [Verificação](rtlocal-p0/proof.py) com `dxc -dumpbin` em cada binário e [resultados por linha](rtlocal-p0/proof.json).

- Half, linhas 7954–7963, e FullAdaptive, 14646–14655. Duas leituras `waveReadLaneFirst`, seguidas por dois conjuntos de duas comparações, `and i1` e `dx.op.waveAllTrue`. Nenhum desvio nesse trecho. Votos nas linhas 7959 e 7963, 14651 e 14655.
- Quarter tem XOR 1, 2, 4 e 16 nas linhas 9758, 9772, 9786 e 9800. Eighth tem XOR 1, 2 e 4 nas linhas 12843, 12857 e 12871. Há seis `waveReadLaneAt` por passo e zero `atomicrmw` em `addrspace(3)` nos dois módulos. Os testes de zero dos momentos foram preservados.
- Só o líder já usado para o atlas grava o parâmetro de filtro +512. Mantive as flags de histórico +672 porque há leituras e limpezas em caminhos distintos. Descritor +384, empacotamento do atlas e emissor Rust intactos.
- A reserva padrão da pilha nativa passou de 8 para 32 MiB. Wine continua com 64 MiB e os valores explícitos continuam válidos, inclusive 0. O código de saída informado, −1073741819 (0xC0000005), isoladamente não comprova estouro de pilha. A causa do crash, o FPS e o resultado visual aguardam evidência em jogo.

## Validação offline

Comando comum `cargo test --offline --locked -p`. Os quatro filtros concluíram com 181 aprovações, 2 ignorados e nenhuma falha na rodada final.

| Alvo | Aprovados | Ignorados |
|---|---:|---:|
| [larp-shader --test shadow_atlas](rtlocal-p0/atlas.log) | 8 | 0 |
| [larp-gpu --test v072_cache_compat](rtlocal-p0/compat.log) | 5 | 0 |
| [larp-gpu --lib pipeline](rtlocal-p0/pipeline-serial.log) | 141 | 2 |
| [larp --bin SantVi subrender](rtlocal-p0/subrender.log) | 27 | 0 |

Na [primeira execução](rtlocal-p0/pipeline.log), `flush_waits_for_writes_on_every_shard` observou 30 gravações pendentes após o limite de dois segundos. A suíte integral passou com `RUST_TEST_THREADS=1`, sem modificar o teste ou o timeout. Os dois ignorados dependem de recursos privados de teste. [Cargo recusou --bin larp](rtlocal-p0/subrender-requested.log) e indicou o binário declarado SantVi.

BLAKE3 das fontes de substituição e opções `{(work/'blake3.txt').read_text().strip()}`. Na cópia de compatibilidade, 14 arquivos aposentados foram excluídos e 86 textos normalizados para LF. Os DXILs ficaram binários. De 182 hashes esperados, mudaram somente quatro. O teste de tradução VSH5 passou. A identidade do executável mudou e a aceitação de PSOs pelo driver não foi medida.

[Release](rtlocal-p0/release.log) com `cargo build --offline --locked --release -p larp`, após o commit, CPU nativa, LTO fat, otimização 3 e uma unidade de geração. {duration}. Removi o diretório temporário `{target.as_posix()}` após a auditoria.

## Backup e launcher

[Índice do backup](backup-102ef1b7/index.sha256) com oito arquivos verificados, incluindo o executável anterior `{oldsha}`. O [instalador local](rtlocal-p0/install.py) conferiu a ausência de SantVi, vodka e game_scarlett_master por Get-Process, preparou arquivos no mesmo volume, substituiu cada destino atomicamente com reversão em caso de erro e validou os hashes. A atomicidade é por arquivo. Não houve reversão.

{meta}

Em build.json mudaram commit, buildId e cinco hashes. Em versoes.json mudaram somente commit, buildId e SHA-256 de sant-vi-next. Em capacidades-builds.json o commit instalado aponta para a nova revisão e a nova entrada em builds é idêntica à da base, que foi preservada. Comparei os três JSONs com o backup. A divergência anterior de bin/bindings.ini permanece, com SHA-256 real `{oldstate['bindings']}` e esperado `{read(build)['files']['bin/bindings.ini']}`.

- [Catálogo](rtlocal-p0/post-launcher.log) com `jogar-versao.ps1 -Versao sant-vi-next -Seco` retornou 0.
- [Direto](rtlocal-p0/post-direct.log) com `jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json -Modo seco` retornou 0.
- Planos idênticos entre si, com apenas o commit diferente dos [planos anteriores](rtlocal-p0/pre-plans.json). Console `{plan['console']}`, `manifestoAnteriorEncontrado={str(plan['manifestoAnteriorEncontrado']).lower()}` e `cacheShadersPreparado={str(plan['cacheShadersPreparado']).lower()}`. Epoch `{inst['epoch']}` e shaderCacheCommit `{inst['shaderCacheCommit']}` preservados.
- [Antes](rtlocal-p0/before.json) e [depois](rtlocal-p0/after.json) idênticos. SHA-256 de settings.ini `{oldstate['settings']}`. Cache com {oldstate['count']} arquivos, {oldstate['bytes']} bytes. Assinatura SHA-256 de diretórios, nomes, tamanhos, horários de modificação e SHA-256 de cada arquivo `{oldstate['tree_sha256']}`. Perfil intacto.
"""
receipt=work.parent/'INSTALACAO-RTLOCAL-P0.md'
receipt.write_text(text,encoding='utf-8')
print(receipt)
