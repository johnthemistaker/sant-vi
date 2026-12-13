from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib,io
import campanha as c
import rodada

def rejects(fn):
    try:
        fn()
    except (ValueError,RuntimeError):
        return
    raise AssertionError('accepted unexpected configuration')

def quality():
    inv,files,flags=c.build()
    assert flags["B"]|{"LARP_S31_SUBMIT_US":"1"}==flags["W"]
    assert flags["B"]|{"LARP_SUBMIT_AHEAD":"1"}==flags["D"]
    assert flags["D"]|{"LARP_FLOW":"1"}==flags["F"]
    assert c.order=="BDFFDB"
    s=files['suporte/verify.py'].decode()
    profile=c.load(c.kit/'suporte/profile.json')
    scope={'profile':profile,'check':c.check}
    exec(s[s.index('def flags('):s.index('def verify():')],scope)
    rejects(lambda:scope["flags"]("unknown"))
    for k in ['LARP_RESOLUTION','LARP_UPSCALER_SCALE','LARP_DLSS_PRESET','LARP_UPSCALER','LARP_RT_INDEXED','LARP_FRAME_GENERATION']:
        v=profile['env'][k]
        profile['env'][k]='invalid'
        for arm in flags:
            rejects(lambda:scope['flags'](arm))
        profile['env'][k]=v
    assert 'render=1280x720 output=1920x1080' in files['suporte/session.py'].decode()
    assert 'EXPECTED_RENDER' not in files['suporte/session.py'].decode()
    assert "ValidateSet('W','B','D','F')" in files['Validar.ps1'].decode()
    assert set(files)<=set(inv)

def analysis():
    old=sorted((c.here/'resultados').glob('*-B/prazos.json'))
    assert len(old)==2
    fields=" ".join(f"{k}=100" for k in rodada.PHASES)
    sample="S31 submit us total=1400 "+fields
    assert rodada.phases([sample,sample],2)["ms"]["uploads"]==.1
    rejects(lambda:rodada.phases([sample.replace("1400","1500")],2))
    examples=[]
    for meta in old:
        log=meta.parent
        cfg=c.load(log/'config.json')
        row=rodada.inspect_run(log,'B',cfg['sha256'],cfg['env'])
        assert row['route']['fps']==c.load(meta)['route']['fps']
        assert row['prep']>0 and row['route']['over25_pct']>=row['route']['late_pct']
        examples.append(row)
    with TemporaryDirectory(dir=c.lab/'fluxo/temp') as tmp,contextlib.redirect_stdout(io.StringIO()):
        root=Path(tmp)
        rodada.start(root)
        rodada.record(root,0,'B','rejeitada','wrong_spawn',None)
        assert not rodada.summarize(root,c.order)
        for i,arm in enumerate('W'+c.order):
            rodada.record(root,i,arm,'fixture','ok',examples[i%2])
        assert rodada.summarize(root,c.order)
        assert not rodada.summarize(root,'BFDDFB')

def simulation():
    """Exercise orchestration with a fake process. No Windows input or game."""
    from unittest.mock import patch
    import arquivo,guardar,datetime as dt
    import json
    old=next((c.here/'resultados').glob('*-B/prazos.json')).parent
    cfg=c.load(old/'config.json')
    example=rodada.inspect_run(old,'B',cfg['sha256'],cfg['env'])
    with TemporaryDirectory(dir=c.lab/'fluxo/temp') as tmp,contextlib.redirect_stdout(io.StringIO()):
        dest=Path(tmp)/'copia'
        root=Path(tmp)/'resultados'
        rodada.start(root)
        launched=[]
        archived=[]
        def fake_stage(inv,files):
            (dest/'sessoes').mkdir(parents=True)
        def fake_run(argv,**kwargs):
            assert argv[0]=="pwsh.exe"
            if "-Braco" not in argv:
                return
            arm=argv[-1]
            launched.append(arm)
            log=dest/'sessoes'/f"{len(launched)}-{arm}"/'logs'
            log.mkdir(parents=True)
            if len(launched)==3:
                (log/'exit.json').write_text(json.dumps(dict(before=[1],after=[1],exit=1,reason="close")))
                (log/'play.err').write_text('')
                (log/'route-result.json').write_text(json.dumps(dict(reason='parking_obstacle')))
                raise c.sp.CalledProcessError(1,argv)
        with patch.object(c,'dst',dest),patch.object(c,'results',root),patch.object(c,'stage',fake_stage),\
             patch.object(c.sp,'run',fake_run),patch.object(arquivo,'archive',lambda f: archived.append(f.name)),\
             patch.object(guardar,'backup',lambda f: None),patch.object(rodada,'inspect_run',lambda *args: example.copy()):
            c.batch((dt.datetime.now().astimezone()+dt.timedelta(minutes=75)).isoformat())
        assert ''.join(launched)=='WBDDFFDB' and len(archived)==8
        assert rodada.summarize(root,c.order)
        assert 'parking_obstacle' in (root/'resumo.txt').read_text(encoding='utf8')


if __name__=='__main__':
    analysis()
    quality()
    simulation()
    print('OK — perfil, rejeição de desvios, reanálise dos dois controles cumulativos, tratamento de falhas e ordem')

