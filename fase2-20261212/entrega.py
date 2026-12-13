"""Executa somente a montagem, os atalhos em modo seco ou a auditoria. Nunca inicia um runtime."""
from pacote import *
def dry():
    m=load(ab/'candidata/manifest.json')
    assert m['shortcuts']==cmds
    outputs={}
    receipt=ev/'dry.json' if not (ev/'dry.json').exists() else ev/(os.environ['F2_TAG']+'-dry.json')
    env={**os.environ,'SANT_SOMENTE_CONFERIR':'1','LARP_FAKE_SHOULD_NOT_LEAK':'1'}
    # A chave sentinela confirma que o ambiente herdado é limpo pelo launcher.
    for file,profile in cmds.items():
        path=ab/file
        assert path.is_file() and path.suffix=='.cmd' and 'if defined SANT_SOMENTE_CONFERIR set "acao="' in path.read_text()
        r=sp.run([str(path),'verificar'],env=env,cwd=ab,stdout=sp.PIPE,stderr=sp.PIPE,timeout=120,creationflags=sp.CREATE_NO_WINDOW)
        if r.returncode:raise RuntimeError((file,r.returncode,r.stderr.decode('utf8','replace')[-2200:],r.stdout.decode('utf8','replace')[-500:]))
        result=json.loads(r.stdout.decode('utf-8-sig'))
        print('DRY',profile,result['revision'][:7],result['state']['files'],flush=True)
        outputs[profile]=result
        if len(outputs)==1 and not (ev/'dry-first.json').exists():save(ev/'dry-first.json',result)
    verify_dry(m,outputs)
    save(receipt,outputs)
def verify_dry(m,outputs):
    assert sorted(outputs)==sorted(cmds.values())
    assert len({r['cwd'] for r in outputs.values()})==len(outputs)
    for k,r in outputs.items():
        arm=m['profiles'][k]['arm']
        folder=ab/arm
        assert r['dry'] and k==r['profile'] and r['revision']==m['revisions'][arm]
        assert r['arguments']==['run',str(title),'--execute','--console','series-x','--stream-budget','2800']
        assert r['image']==m['support']['estado.json'] and r['state']==dict(mode='seco',files=m['seed']['files'],bytes=m['seed']['bytes'],blobs=3736)
        wd=Path(r['cwd'])
        assert wd.parent==estado.sessions and not wd.exists() and Path(r['exe'])==folder/'bin/vodka.exe'
        assert 'in_larp= True' in r['nv'] and r['nv'].endswith('value= 0x40000000')
        e=r['environment']
        assert e['LARP_FRAME_RATE']=={'B40':'40','B60':'60'}.get(k,'30')
        assert all(e[x]=='1' for x in ['LARP_LAZY_PIPELINES','LARP_WAIT_PIPELINES','LARP_QUAD_VARIANT_WAIT','LARP_NVPROFILE_READONLY'])
        assert e['LARP_UPSCALER']=='dlss' and e['LARP_DLSS_PRESET']=='K' and e['LARP_UPSCALER_SCALE']=='0.6666666666666666'
        assert e['LARP_FRAME_GENERATION']==e['LARP_RR']=='off' and e['LARP_XESS_FG']=='0'
        assert e['LARP_TEX_BLOCK_MB']=='32' and e['LARP_RESOLUTION']=='1920x1080'
        assert Path(e['LARP_CACHE_DIR'])==wd/'cache' and Path(e['LARP_DATA_DIR'])==wd/'data'
        assert Path(e['TEMP'])==Path(e['TMP'])==wd/'temp'
        assert Path(e['LARP_SHADER_REPLACE'])==folder/'bin/shader-replace'
        assert Path(e['LARP_PSO_SEED'])==folder/'first-use-seed.txt'
        assert not any(x in e for x in ('LARP_PRELOAD','LARP_FAKE_SHOULD_NOT_LEAK','LARP_WARM_MANIFEST'))
        assert e.get('LARP_SUBMIT_AHEAD','0')=='0'
        assert ('LARP_TIMELINE_PATH' in e)==(k=='B-timeline')
        if k=='B-timeline':assert Path(e['LARP_TIMELINE_PATH'])==wd/'logs/timeline.tsv'
        if k.startswith('B') and k not in ('B-interno','B-sem-catalogo'):assert Path(e['LARP_PSO_CATALOG'])==folder/'priority.f2'
        else:assert 'LARP_PSO_CATALOG' not in e
        template={key:val.replace(str(wd),'{run}').replace(str(folder),'{base}').replace('\\','/') for key,val in e.items()}
        def norm(d):
            return {name:value.replace('\\','/') for name,value in d.items() if value is not None}
        expected=norm(m['common']|m[arm]|m['profiles'][k]['env'])
        assert {n:v for n,v in template.items() if n not in ('LARP_GAME_DIR','LARP_CACHE_DIR','LARP_DATA_DIR','TEMP','TMP')}==expected,k
    assert not any(estado.sessions.iterdir()) or not any(Path(r['cwd']).exists() for r in outputs.values())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Requer Python sem -O')
    lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt')
    assert 'pid='+str(os.getppid()) in lock.read_text(encoding='utf-8-sig').splitlines()
    if sys.argv[1]=='Pacote' and ab.exists():
        from integridade import seal
        seal(ab,ev/'AB.sha256')
        print('Pacote existente idêntico ao inventário. Nenhum arquivo substituído.')
    elif sys.argv[1]=='Pacote':patches();prepare()
    elif sys.argv[1]=='Seco':dry()
    elif sys.argv[1]=='Auditar':
        from integridade import audit
        audit()
    else:raise ValueError(sys.argv[1])
