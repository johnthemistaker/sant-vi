from common import *
save(work/'receipt.py', r'''from install import *
import datetime,re
info=read(work/'installed.json')
prior=read(work/'before.json')
current=read(work/'after.json')
preserved=read(work/'preserved-before.json')
post=read(work/'post-plans.json')
head=git('rev-parse','HEAD')
assert info['commit']==head and git('rev-parse','HEAD^')==old and not git('status','--porcelain')
assert prior==current and preserved==read(work/'preserved-after.json')
assert inventory(installed)==read(work/'original.json')|read(work/'new.json')
assert info['sha256']==sha(exe) and info['marker'].encode() in exe.read_bytes()
assert read(build)['commit']==entry(read(catalog))['commit']==read(caps)['installed']['sant-vi-next']['commit']==head
assert read(caps)['builds'][head]==read(caps)['builds'][old]
assert all(sha(f)==info['metadata'][f.name] for f in [caps,catalog,build])
assert not target.exists()
assert all(sha(backup/n)==digest for n,digest in info['original'].items())
new={'bin/SantVi.exe':sha(exe),**{'bin/shader-replace/'+n:sha(installed/n) for n in names},
     'suporte/build.json':sha(build),'launcher/versoes.json':sha(catalog),'launcher/capacidades-builds.json':sha(caps)}
assert set(new)==set(info['original'])
rows='\n'.join(f'| {n} | {info["original"][n]} | {new[n]} |' for n in new)
when=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
finished=next(line.strip() for line in (work/'release.log').read_text(encoding='utf-8-sig').splitlines() if 'Finished' in line)
idle()
text=f"""# Sant-VI Next · instalação dos pacotes A, B e C

Instalação conferida em {when}. Branch §sant/v075-full§. Commit local §{head}§ sobre §{old}§, sem push. Árvore limpa e §git diff --check HEAD^ HEAD§ sem erros. O GTA VI permaneceu fechado durante o trabalho.

**Resultado offline** — 1.633 testes aprovados, 50 ignorados e nenhuma falha na rodada final. Mudaram dois DXILs entre 196 arquivos. Cache integral conferido, sem reconstrução global VSH5. A fidelidade visual, o desempenho e o comportamento em falha real de GPU continuam sem medição em partida. Não há garantia experimental de zero regressão de FPS ou de imagem.

## A · estabilidade, diagnóstico e DS4

- DRED em §host::fail§ quando o dispositivo foi removido e o diagnóstico de hardware já está ativo, inclusive em modo §hw§. A coleta adicional evita textos repetidos, usa a fila sem esperar por sua trava e aceita listas vazias. Sem forçar instrumentação DRED na inicialização. Com DRED desligado não se recuperam breadcrumbs que o driver não registrou. Sem TDR provocado.
- §fixup_miss§ na versão conhecida 1.0.2.1. Confere a identificação da imagem e os bytes do trap e do chamador, lê memória pelo mecanismo de diagnóstico do Next e registra a primeira ocorrência, sem alterar o tratamento da exceção. Pode ser desativado por §LARP_FIXUP_MISS_REPORT=0§.
- HAGS consultado por LUID do adaptador escolhido e WDDM 2.7. A preferência HwSchMode é somente leitura. Estado efetivo desconhecido quando a consulta falha. O log de sessão explica §pso_wait_ms§ e o limiar de hitch já existente. Nenhuma mudança na compilação de PSOs.
- SDL limpa o pedido dos motores junto com a desconexão, ignora pedidos durante a vacância e preserva os outros slots. Teste de substituição imediata no mesmo índice. A ajuda de Automático no F10 contém o texto pedido. Sem ensaio físico de DS4.
- Paginação #120 com prazo compartilhado de 2 s para o fallback de CPU de um lote, evento não nulo, alternativa de consulta de 1 ms e tratamento separado de remoção do dispositivo. Se a espera falhar, a lista não é enviada. O prazo não limita chamadas internas do driver nem uma espera já enfileirada na GPU.
- Publicação bindless com espera de até 50 ms, suspensão de novas admissões assíncronas após timeout até a drenagem e uso da amostra de orçamento já existente. O ticket por heap e slot conserva a fence, revalida registro e geração e refaz o descritor depois da cópia. Uma promoção do mesmo registro pode manter o recurso anterior. Um slot novo pendente usa nulo tipado até a republicação, com possibilidade de ausência temporária da textura em caso de atraso. Slots de lista sem republicação têm espera final limitada. O caminho rápido §made_ready§ continua ativo. A promoção de mips invalida o histórico por endereço e a geração do SRV colocado.
- Sombras RT locais usam o nível efetivo na primeira aplicação. Quando o início em Baixo não garante o pool maior, o F10 salva a opção e exibe aplicação ao reiniciar. Médio ou superior no início mantém mudanças ao vivo. Correções P0 do atlas preservadas.
- Registro de 48 bytes em §heap_events.rs§. Quando a lista livre contém a sentinela de 17 bits, mantém o índice anterior com a máscara do título e deixa o pedido de reconstrução pendente. A leitura é preventiva e não reserva o slot atomicamente. Pode haver material antigo até a próxima tentativa. Não foi importado o descarte de registros.
- §bufahead.rs§ ficou fora. O worker especulativo poderia reter cópias adicionais e disputar CPU em 6C/12T, sem evidência de segurança na reutilização de endereços ou de benefício na placa de 8 GB.

## B · duas substituições e um diagnóstico passivo

[Compilação seletiva](portes-abc/compile.py) com §C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe§, [versão](portes-abc/dxc-version.txt) 1.8.2502.11, §-T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect§. Só foram recompilados os dois HLSLs abaixo. [Verificação DXIL](portes-abc/proof.json) com §dxc -dumpbin§, [inventário inicial](portes-abc/original.json) e [inventário final](portes-abc/after-shaders.json).

- [Água W1](portes-abc/6871d6e4b3ac9a10.compute.dxil.txt) exclui NaN e infinito das seis somas e do denominador, protege as saídas e limita as fatias ao intervalo inclusivo 0–67. Mantém a eleição por §inc§ para entradas finitas e as opções matemáticas originais. A mudança do Darner para §go§ alteraria participantes mesmo com dados válidos. As 19 barreiras e 26 operações de gravação de textura se mantêm. Os novos predicados têm custo GPU não medido.
- [Sombra fullres](portes-abc/4e816e1ef600ddcf.compute.dxil.txt) reúne as duas Wave32 no grupo de 64. Mínimo, somas e uniformidade usam 32 bytes compartilhados e reaproveitam a barreira existente, sem as três barreiras adicionais do Darner. O dump confirma oito palavras lidas e o recíproco de 64. Cinco barreiras e quatro gravações de textura antes e depois. Sem mudanças nos limites de heap ou nas interfaces.
- Espelho §f0c91b4d2578f5bf§ somente registra se o pipeline foi criado e se usou replacement, fallback ou lean. Nenhuma mudança de máscara, shader, bindings ou classificação visual.

§validate_shaders§ aprovou o pacote, inclusive a variante NVIDIA. Os 194 arquivos restantes mantiveram seus SHA-256, incluindo todos os sidecars. O teste de compatibilidade usou uma cópia temporária com 182 itens ativos, sem os 14 aposentados e com normalização LF apenas de texto. O BLAKE3 das fontes de substituições e opções mudou para §{(work/'blake3.txt').read_text().strip()}§. Os testes de versão, emissor e chaves de pipeline permaneceram intactos. O driver pode criar PSOs específicos dos dois programas.

## C · limpeza restrita

Removidos o contador, o bucket e o getter sem consumidor de §respriority.rs§ e as gravações e declaração de §XELL_OK§. §parse_off§ em §hudless.rs§ ficou sob §cfg(test)§. Mantidos prioridade WDDM, XeLL, as quatro chaves do manifesto v2 (§LARP_NVPROFILE_READONLY§, §LARP_S32_FRONTIER§, §LARP_S3_PLAN§ e §LARP_S3_COST_EPOCH§), VSync, entrada e qualidade. Sem VSH4, #133, #83 integral, novos limites de qualidade ou desligamento automático de RT. A política adaptativa de mips preexistente foi preservada.

## Validação

Comando comum §cargo test --offline --locked§, §RUST_TEST_THREADS=1§, no diretório de compilação temporário pedido. As contagens excluem repetições e subprocessos internos.

| Execução | Aprovados | Ignorados |
|---|---:|---:|
| [larp-gpu --lib](portes-abc/final.log) | 1136 | 45 |
| [larp-hle --lib](portes-abc/final.log) | 441 | 4 |
| [larp-loader --lib](portes-abc/final.log) | 39 | 0 |
| [larp --bin SantVi heap_events](portes-abc/records.log) | 2 | 1 |
| [larp-gpu --test v072_cache_compat](portes-abc/compat.log) | 5 | 0 |
| [larp-shader --test shadow_atlas](portes-abc/atlas.log) | 8 | 0 |
| [larp-shader --test texture_repairs](portes-abc/repairs.log) | 2 | 0 |

[Primeiro ensaio](portes-abc/paging.log) corrigido com o registro de um objeto real na montagem de teste de SRV colocado. As regressões usam fences D3D12 controladas, inclusive após poda, sobrescrita, liberação e destruição do heap. [Primeira suíte](portes-abc/all.log) reproduziu duas falhas anteriores. A expectativa de leitores em 16 CPUs lógicas foi alinhada à política de §mips::pool_workers§, com testes adicionais em 17 e 24 e sem mudar o número de workers. A limpeza do diretório de teste de teclado retornou erro 145 em S. A repetição integral com o TEMP padrão passou sem alterar o teste de teclado. Os testes HLSL verificam o código e modelos numéricos offline, sem capturas do jogo.

## Release, backup e instalação

[Release](portes-abc/release.log) após o commit, §cargo build --offline --locked --release -p larp --bin SantVi§, CPU nativa, LTO fat, nível 3, uma unidade de geração e quatro jobs. {finished}. Marcador conferido na release e no binário instalado §{info['marker']}§. O diretório §S:/Sant-VI-dev/engenharia/next/temp/build-abc-20261216§ foi removido.

[Índice SHA-256 do backup](backup-d0f1dc52/index.sha256) e [instalador](portes-abc/install.py). Seis arquivos guardados e conferidos antes das trocas. A substituição é atômica por arquivo no mesmo volume, com reversão em caso de falha. Sem transação única entre arquivos. Nenhuma reversão necessária. Destinos no runtime §C:/Sant-VI-dev/Sant-VI-Next§ e para as linhas launcher em §C:/Users/joaop/Projetos/Lancador§. O aplicativo e o executável do launcher ficaram fora do procedimento.

| Arquivo | SHA-256 anterior | SHA-256 instalado |
|---|---|---|
{rows}

§build.json§ manteve §bin/dlss/nvngx_dlssnr.dll§ com SHA-256 §{preserved['dlssnr']}§. §versoes.json§ recebeu apenas a identidade e o hash do runtime Next. Em §capacidades-builds.json§, §installed.sant-vi-next.commit§ aponta ao novo commit e §builds§ contém uma cópia exata das capacidades anteriores. A divergência anterior do hash de §bin/bindings.ini§ em relação ao manifesto foi preservada. SHA-256 real §{prior['bindings']}§ e cadastrado §{read(build)['files']['bin/bindings.ini']}§.

[Perfis, saves, configurações e mods antes](portes-abc/preserved-before.json) e [depois](portes-abc/preserved-after.json) idênticos. [Cache antes](portes-abc/before.json) e [depois](portes-abc/after.json) com {prior['count']} arquivos e {prior['bytes']} bytes. SHA-256 da árvore, incluindo caminhos, tamanhos, horários de modificação e SHA-256 dos conteúdos, §{prior['tree_sha256']}§. Epoch §{info['epoch']}§ e shaderCacheCommit §{info['shaderCacheCommit']}§ preservados.

## Launcher em modo seco

§jogar-sant-vi-next.ps1 -Config C:/Sant-VI-dev/Sant-VI-Next/suporte/build.json§ com [§-Console series-s -Modo seco§](portes-abc/post-series-s.log) e [§-Console series-x -Modo seco§](portes-abc/post-series-x.log). Ambos retornaram 0, §manifestoAnteriorEncontrado=true§ e §cacheShadersPreparado=false§. Os [planos anteriores](portes-abc/pre-plans.json) e [posteriores](portes-abc/post-plans.json) de cada console diferem apenas pelo commit. Nenhuma partida iniciada.
"""
dest=work.parent/'INSTALACAO-PORTES-A-B-C.md'
dest.write_bytes(text.replace('§',chr(96)).encode())
print(dest,head,sha(exe))
''')

