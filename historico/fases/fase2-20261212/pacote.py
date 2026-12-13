"""Montagem local do pacote fechado. A referência é sempre aberta para leitura."""
import os,sys,json,subprocess as sp,hashlib,re,shutil
from pathlib import Path
import estado
from estado import sha,chain
lab=Path(__file__).resolve().parent
src=lab/'src'
ev=lab/'evidence'
ssd=estado.sessions.parent
ab=ssd/'AB'
ref=estado.source.parent/'candidata'
rt=lab.parent/'runtime-20261211'
revision='9d90fec28b803b53b115f2bcd6a392302dd454e8'
base='3ebf188afbcecbce7f0cce92e796d2a3874000ef'
buildtag='F2-Final-20261211-232409-222'
built=lab/'bin'/buildtag
qa=ssd/(buildtag+'.exe')
title=Path('C:/Users/joaop/Projetos/Sant-VI/gta-6/GTA6.Xbox.v1.0.2.1/game_scarlett_master.exe')
cmds={
 '01 A - Controle 30.cmd':'A30','02 B - Fase 2 30.cmd':'B30','03 B - Fase 2 40.cmd':'B40',
 'opcoes/04 A - Sem tempos GPU 30.cmd':'A-sem-tempos',
 'opcoes/05 B - Sem catalogo 30.cmd':'B-sem-catalogo',
 'opcoes/06 B - Sem retencao 30.cmd':'B-sem-retencao',
 'opcoes/07 B - Sem leitura antecipada 30.cmd':'B-sem-leitura',
 'opcoes/08 B - Telemetria 30.cmd':'B-trace',
 'opcoes/09 B - Telemetria e timeline 30.cmd':'B-timeline',
 'opcoes/10 B - DLSS 30.cmd':'B-dlss',
 'opcoes/11 B - Fase 2 60.cmd':'B60',
 'opcoes/12 B - Sem RT indexado 30.cmd':'B-rt-original',
 'opcoes/13 B - Sem paginas 30.cmd':'B-sem-paginas',
 'opcoes/14 B - Mixed128 30.cmd':'B-mixed128',
 'opcoes/15 B - Compactar texturas 30.cmd':'B-texturas',
 'opcoes/16 B - Ends64 30.cmd':'B-ends64',
 'opcoes/17 B - Retirada fora da trava 30.cmd':'B-retire',
 'opcoes/18 B - Agrupar descritores 30.cmd':'B-batch',
 'opcoes/19 B - Busca de uploads 30.cmd':'B-sweep',
 'opcoes/20 B - Sem criar do disco 30.cmd':'B-sem-disco',
 'opcoes/21 B - Controle interno 30.cmd':'B-interno',
 'opcoes/22 B - Encaixe de geometria 30.cmd':'B-fit',
 'opcoes/23 B - Geometria 1 MiB 30.cmd':'B-1m',
 'opcoes/24 B - Tiles RT 30.cmd':'B-tiles',
 'opcoes/25 B - Tiles separados 30.cmd':'B-split',
 'opcoes/26 B - Tiles separados e mover 30.cmd':'B-move',
 'opcoes/27 B - Scratch de stencil 30.cmd':'B-stencil',
 'opcoes/28 B - Temporarios de copia 30.cmd':'B-copias',
 'opcoes/29 B - Alias 30.cmd':'B-alias',
}
def git(*args):
    return sp.check_output(['git','-C',src,*args])
def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def mapping(legacy):
    common={k:v.replace(ref.as_posix(),'{base}') for k,v in (legacy['common']|legacy['candidateOnly']).items()}
    common.update(LARP_UPSCALER='dlss',LARP_DLSS_PRESET='K',LARP_XESS_FG='0',LARP_FRAME_GENERATION='off',
                  LARP_NVPROFILE_READONLY='1',LARP_FRAME_RATE='30',LARP_TEX_BLOCK_MB='32',
                  LARP_UPSCALER_SCALE='0.6666666666666666',LARP_RR='off')
    b=dict(LARP_PSO_CATALOG='{base}/priority.f2',LARP_PSO_DISK_CREATE='1',LARP_PSO_HOLD_MIB='48',
           LARP_RT_GUARDS='1',LARP_WINDOW_GAP='1',LARP_ALIAS_INIT='0',LARP_TEX_COMPACT='0',
           LARP_TILE_HEAPS='off',LARP_HELD_FIT='0',LARP_GEOMETRY_MIB='4',LARP_GEOMETRY_MOVE='0',
           LARP_COPY_POOL='0',LARP_TWIN_SCRATCH='0',LARP_THIN_BATCH='0',LARP_RETIRE_OUTSIDE='0',
           LARP_FEED_SWEEP='0',LARP_SUBMIT_AHEAD='0',LARP_F2_TRACE='0')
    mods={'A30':{},'B30':{},'B40':dict(FRAME_RATE='40'),'B60':dict(FRAME_RATE='60'),
          'A-sem-tempos':dict(CARD_TIMES='0'),'B-sem-catalogo':dict(PSO_CATALOG=None),
          'B-sem-retencao':dict(PSO_HOLD_MIB='0'),'B-sem-leitura':dict(PSO_READ_AHEAD='0'),
          'B-sem-disco':dict(PSO_DISK_CREATE='0'),'B-trace':dict(F2_TRACE='1'),
          'B-timeline':dict(F2_TRACE='1',TIMELINE_PATH='{run}/logs/timeline.tsv'),
          'B-dlss':dict(UPSCALER='dlss'),'B-rt-original':dict(RT_INDEXED='0'),
          'B-sem-paginas':dict(TABLE_PAGES='0'),'B-mixed128':dict(CARD_HEAPS='mixed128'),
          'B-texturas':dict(TEX_COMPACT='1'),'B-ends64':dict(CARD_HEAPS='ends64'),
          'B-retire':dict(RETIRE_OUTSIDE='1'),'B-batch':dict(THIN_BATCH='1'),'B-sweep':dict(FEED_SWEEP='1'),
          'B-interno':dict(PSO_CATALOG=None,RT_GUARDS='0',WINDOW_GAP='0'),
          'B-fit':dict(HELD_FIT='1'),'B-1m':dict(GEOMETRY_MIB='1'),'B-tiles':dict(TILE_HEAPS='rt'),
          'B-split':dict(TILE_HEAPS='split'),'B-move':dict(TILE_HEAPS='split',GEOMETRY_MOVE='1'),
          'B-stencil':dict(TWIN_SCRATCH='1'),'B-copias':dict(COPY_POOL='1'),'B-alias':dict(ALIAS_INIT='1')}
    assert sorted(mods)==sorted(cmds.values())
    profiles={k:dict(arm='candidata' if k.startswith('B') else 'controle',env={'LARP_'+n:x for n,x in v.items()}) for k,v in mods.items()}
    return dict(common=common,candidata=b,controle={},profiles=profiles,defaultProfile='B30')
def prepare():
    assert __debug__ and git('rev-parse','HEAD').decode().strip()==revision and not git('status','--porcelain')
    assert not os.path.lexists(ab),'Pacote já existe. Use Auditar.'
    chain(ssd);chain(ref);chain(built);chain(title)
    legacy=load(ref/'manifest.json')
    assert legacy['revision']==base and len(legacy['files'])==190
    assert sha(title)=='e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993'
    assert ('VODKA-BUILD-ID:sant-f2-'+revision+';').encode() in (built/'vodka.exe').read_bytes()
    assert all(sha(ref/f['name'])==f['sha256'].lower() for f in legacy['files'])
    assert all(sha(built/'shader-replace'/Path(n).name)==sha(ref/n) for n in legacy['changes'] if n.endswith('.dxil'))
    state=estado.inventory(estado.source)
    refhash=load(ev/'control.json')
    assert {k[6:]:v[1] for k,v in state.items() if k.startswith('cache/')}=={k:v for k,v in refhash.items() if k not in ('exe','drs')}
    size=estado.inspect(state)
    assert not os.path.lexists(estado.sessions) or not any(estado.sessions.iterdir())
    estado.sessions.mkdir(exist_ok=True)
    chain(estado.sessions)
    ab.mkdir()
    estado.dump(ab/'estado.json',state)
    shutil.copyfile(lab/'estado.py',ab/'estado.py')
    query=(ref.parent/'consultar-perfil.py').read_text(encoding='utf8')
    assert query.count("'candidata/bin/vodka.exe'")==1
    query="import sys\nassert sys.argv[1] in ('controle','candidata')\n"+query.replace("'candidata/bin/vodka.exe'","sys.argv[1]/'bin/vodka.exe'")
    (ab/'consultar-perfil.py').write_text(query,encoding='utf8')
    m=mapping(legacy)
    def copy(arm,rel,origin):
        chain(origin)
        dst=ab/arm/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(origin,dst)
        assert dst.stat().st_nlink==1 and sha(dst)==sha(origin)
        return dict(name=rel,sha256=sha(dst),bytes=dst.stat().st_size)
    for arm,key in [('controle','controlFiles'),('candidata','files')]:
        m[key]=[]
        for row in legacy['files']:
            rel=row['name']
            orig=ref/rel
            if arm=='candidata':
                if rel=='bin/vodka.exe':orig=built/'vodka.exe'
                elif rel in legacy['changes']:orig=built/'shader-replace'/Path(rel).name
            m[key].append(copy(arm,rel,orig))
    m['files'].append(copy('candidata','priority.f2',lab/'catalog/priority.f2'))
    sdk=Path(m['common']['LARP_XESS_PATH'])
    intel=load(lab.parent/'pso-20261211/evidence/verified.json')['intel']
    assert {p.name:sha(p) for p in sdk.glob('*.dll')}==intel
    m.update(revision=revision,revisions=dict(candidata=revision,controle=base),upstream=legacy['upstream'],
             build=str(built),privateOnly=True,console=legacy['console'],texture=legacy['texture'],
             streamBudget=legacy['streamBudget'],intel=intel,title=dict(file=str(title),sha256=sha(title)),
             support={n:sha(ab/n) for n in ['estado.json','estado.py','consultar-perfil.py']},
             shortcuts=cmds,seed=dict(files=len(state),bytes=size,blobs=3736,original=3529,additional=207),
             rtReaders=[n for n in legacy['changes'] if n.endswith('.dxil')])
    mp=ab/'candidata/manifest.json'
    save(mp,m)
    shutil.copyfile(mp,ev/'manifest.json')
    script=(lab/'partida.ps1').read_text(encoding='utf8').replace('@MANIFEST@',sha(mp))
    (ab/'partida.ps1').write_text(script,encoding='utf8')
    for name,profile in cmds.items():
        dest=ab/name
        dest.parent.mkdir(exist_ok=True)
        up='..\\' if '/' in name else ''
        body=f'''@echo off
setlocal
set "acao=-Jogar"
if /i "%~1"=="verificar" set "acao="
if defined SANT_SOMENTE_CONFERIR set "acao="
if not "%~1"=="" if /i not "%~1"=="verificar" exit /b 2
"%LOCALAPPDATA%\\Microsoft\\WindowsApps\\pwsh.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0{up}partida.ps1" -Perfil "{profile}" %acao%
set "rc=%errorlevel%"
if not "%rc%"=="0" if defined acao pause
exit /b %rc%
'''
        dest.write_text(body,encoding='ascii',newline='\r\n')
    print('Package',m['seed'],sha(mp),flush=True)
def patches():
    folder=lab/'patches'
    folder.mkdir(exist_ok=True)
    for n,start in [('fase2.patch',base),('sant-vi-integral.patch','9ce1d887')]:
        git('diff','--check',start,'HEAD')
        patch=git('diff','--binary',start,'HEAD')
        (folder/n).write_bytes(patch)
    (folder/'commits.txt').write_bytes(git('log','--reverse','--format=%H %s',base+'..HEAD'))
    (folder/'serie.mbox').write_bytes(git('format-patch','--stdout','--binary','--no-signature',base+'..HEAD'))
    print('Patches',len(git('rev-list',base+'..HEAD').splitlines()),flush=True)
