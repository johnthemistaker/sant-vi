"""Auditoria exclusivamente local. Executa apenas o binário de teste para conferir a ABI dos leitores."""
from pacote import *
from entrega import verify_dry
from collections import Counter
import struct,tempfile
import control
from blake3 import blake3
def hashes(root):
    chain(root)
    def fail(e):raise e
    files={}
    for d,dirs,names in os.walk(root,onerror=fail):
        for name in dirs+names:estado.direct(Path(d)/name)
        for name in names:
            p=Path(d)/name
            assert p.stat().st_nlink==1,p
            files[p.relative_to(root).as_posix()]=sha(p)
    return dict(sorted(files.items()))
def seal(root,out):
    files=hashes(root)
    body=''.join(h+'  '+p+'\n' for p,h in files.items())
    if out.exists():assert out.read_text(encoding='utf8')==body,out
    else:out.write_text(body,encoding='utf8',newline='\n')
    return files
def abi(p):
    dxc=Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe')
    dump=sp.check_output([dxc,'-dumpbin',p]).decode('utf8')
    rows=dump.split('; Resource Bindings:',1)[1].split('target datalayout',1)[0].splitlines()[4:]
    entries=sorted(r.split()[1:] for r in rows if r.startswith('; ') and len(r.split())>=7)
    assert len(entries)>4 and any('u254,space1' in r for r in entries),p
    return dict(threads=re.search(r'NumThreads=\([^\n]+\)',dump)[0],bindings=entries)
def compare_shader_files(m):
    root=ab/'candidata/bin/shader-replace'
    assert len(list(root.iterdir()))==176
    assert {p.name for p in root.iterdir()}=={p.name for p in (built/'shader-replace').iterdir()}
    diff=Counter()
    for p in root.iterdir():
        q=built/'shader-replace'/p.name
        if sha(p)!=sha(q):
            assert p.suffix in ('.views','.interface') and p.read_bytes().replace(b'\r\n',b'\n')==q.read_bytes().replace(b'\r\n',b'\n'),p
            diff[p.suffix]+=1
    stock=Path('C:/Sant-VI-dev/pso-20261211/candidata/bin/shader-replace')
    rust=(src/'crates/larp-gpu/src/shader_replace.rs').read_text(encoding='utf8')
    known={h:int(d,16).to_bytes(16,'little') for h,d in re.findall(r'\(0x([0-9a-f]{16}), 0x([0-9a-f]{32})\)',rust)}
    readers={}
    for rel in m['rtReaders']:
        p=ab/'candidata'/rel
        k=p.name.split('.')[0]
        assert p.read_bytes()[4:20]==known[k] and sha(p)==sha(ref/rel)==sha(rt/'reader-dxil'/p.name)
        a=abi(p)
        assert a==abi(stock/p.name) and a==abi(built/'shader-replace'/p.name)
        readers[p.name]=dict(**a,sha256=sha(p),dxbc=known[k].hex())
    assert len(readers)==6
    env={k:v for k,v in os.environ.items() if not k.startswith(('LARP_','SANT_'))}
    env.update(SANT_READER_DIR=str(root),SANT_STOCK_READERS=str(stock),LARP_NVPROFILE_READONLY='1')
    assert qa.parent==ssd and sha(qa)=='123ab0a06ededb696ea35ae24cf93c3c8b17e07f95ee212ac553ef7c538f0622'
    out=sp.check_output([qa,'--exact','--ignored','--test-threads=1','shader_replace::indexed_package'],env=env)
    assert b'1 passed; 0 failed' in out
    print(out.decode().strip(),flush=True)
    return dict(readers=readers,metadataCRLF=diff)
def release(m):
    p=ab/'candidata/bin/vodka.exe'
    assert sha(p)==sha(built/'vodka.exe')=='fe5f93380032a9294e29b722a322386dfbc1aa30403638e357f5fbe50aa58f7a'
    pe=p.read_bytes()
    assert pe[:2]==b'MZ' and pe[struct.unpack_from('<I',pe,60)[0]:][:6]==b'PE\0\0d\x86'
    positive=list(m['common'])+list(m['candidata'])+['VODKA-BUILD-ID:sant-f2-'+revision+';','LARP_TIMELINE_PATH','Sant-VI RT: indexed FP32','SANTCAT1']
    markers={x:pe.find(x.encode()) for x in positive}
    assert all(i>0 for i in markers.values()),[k for k,v in markers.items() if v<1]
    negative=['SANT_FIXTURE','SANT_TRACE_TEST','SANT_READER_DIR','SANT_STOCK_READERS','synthetic_timeline','indexed_package','validate_index','HEAPROW','RTROW','COMBROW','RESROW','RETIRE n=','EDGE kind=','SWEEP n=','BATCH limit=','measure_retirement','measure_edges','d3d_window_boundaries','texture_compaction_d3d12_replay','d3d_relocate']
    harness=qa.read_bytes()
    for word in negative:assert word.encode() not in pe and word.encode() in harness,word
    for word in ('test::test_main','libtest','SANT_BYTECODE','SANT_PRESSURE','SANT_SALT','SANT_RACE','SANT_REJECT'):assert word.encode() not in pe,word
    deps=(built/'vodka.d').read_text(encoding='utf8').replace('\\','/')
    names='host/table_page.rs rt/vertex.hlsli heaps.rs rt.rs shader_replace.rs pipeline/make/ahead.rs pipeline/blobs/stage.rs f2.rs pipeline/make/catalog.rs sparse/relocate.rs texheap/streamed.rs texheap/compaction.rs timeline.rs heapfeed/conflict.rs shadow.rs list/thin/batch.rs submitahead.rs'.split()
    excluded='rt/gpu_test.rs rt/composed.rs rt/residency.rs heaps/replay.rs pipeline/replay.rs texheap/replay.rs sparse/relocate/test.rs shadow/retire_bench.rs'.split()
    for k in names:assert 'larp-gpu/src/'+k in deps,k
    for k in excluded:assert 'larp-gpu/src/'+k not in deps,k
    assert 'larp-shader/tests/' not in deps
    return dict(sha256=sha(p),bytes=len(pe),releaseMarkers=markers,qaOnly=negative,excluded=excluded,depsSHA256=sha(built/'vodka.d'))
def compare_source():
    assert git('rev-parse','HEAD').decode().strip()==revision and not git('status','--porcelain')
    git('merge-base','--is-ancestor',base,revision)
    assert not git('rev-list','--merges',base+'..HEAD')
    assert not git('diff','--name-only',base,'HEAD','--','Cargo.lock','crates/larp-shader','shaders','crates/larp-gpu/src/shader_cache.rs','crates/larp-gpu/src/host/table_page.rs',*['crates/larp-gpu/src/'+x+'.rs' for x in ['xess','xefg','dlss','dlssfg','pager','cardmem','streamline','shader_replace']])
    tr=src/'crates/larp-shader'
    translator={p.relative_to(tr).as_posix():sha(p) for p in tr.rglob('*') if p.is_file()}
    assert len(translator)==62
    for rel in translator:
        data=(tr/rel).read_bytes()
        assert b'\n' in data and b'\n' not in data.replace(b'\r\n',b'') and data==(control.orig/'crates/larp-shader'/rel).read_bytes()
    assert b'budget / 16' in (src/'crates/larp-gpu/src/cardmem.rs').read_bytes()
    assert b'const BLOCK_COMPACT: u64 = 32 << 20;' in (src/'crates/larp-gpu/src/texheap.rs').read_bytes()
    for path,rev in [('fase2.patch',base),('sant-vi-integral.patch','9ce1d887')]:
        git('diff','--check',rev,'HEAD')
        patch=lab/'patches'/path
        assert patch.read_bytes()==git('diff','--binary',rev,'HEAD')
        git('apply','--reverse','--check',str(patch))
        with tempfile.TemporaryDirectory(dir=lab/'temp') as d:
            env={**os.environ,'GIT_INDEX_FILE':str(Path(d)/'check.index')}
            sp.check_call(['git','-C',src,'read-tree',rev],env=env)
            sp.check_call(['git','-C',src,'apply','--check','--cached',patch],env=env)
    assert (lab/'patches/serie.mbox').read_bytes()==git('format-patch','--stdout','--binary','--no-signature',base+'..HEAD')
    assert (lab/'patches/commits.txt').read_bytes()==git('log','--reverse','--format=%H %s',base+'..HEAD')
    return dict(translatorCRLF=translator,patches=hashes(lab/'patches'),commits=len(git('rev-list',base+'..HEAD').splitlines()))
def inspect_reference():
    assert sha(ev/'control.json')=='9ae23ddc6e7215382f08948cfeee8822a18a9139dad5a8de91fcd1b8f855644e'
    assert sha(ref/'manifest.json')=='e82a381fe6767975006342d080b892f0325e07d6ac3190f745b723da5e4129b9'
    assert not (ev/'control.json').is_symlink()
    control.check()
    original=load(ev/'control.json')
    pin=load(ab/'estado.json')
    assert estado.tree(estado.source)=={rel:v[0] for rel,v in pin.items()}
    assert len(pin)==29712
    shaders=0
    for rel,(_,h) in pin.items():
        path=estado.source/rel
        if rel.startswith('cache/'):assert original[rel[6:]]==h
        else:assert sha(path)==h
        if rel.startswith('cache/shaders/'):
            with path.open('rb') as f:assert f.read(4)==b'VSH1'
            shaders+=1
    n=sum(1 for k in pin if k.startswith('cache/pipelines/blobs/'))
    assert n==3736 and shaders==25946
    drs=load(ev/'drs-before.json')
    assert {Path(d['Path']) for d in drs}==set(Path('C:/ProgramData/NVIDIA Corporation/Drs').glob('nvdrsdb*.bin'))
    for d in drs:assert sha(Path(d['Path']))==d['Hash'].lower()
    return dict(drs=drs,blobs=n,initial=3529,additional=n-3529,shaders=shaders,cacheFiles=len(original)-2,inventory=sha(ev/'control.json'),saveAndData=sum(k.startswith('data/') for k in pin))
def audit():
    mp=ab/'candidata/manifest.json'
    assert sha(mp)==sha(ev/'manifest.json')=='1a53fb095d803b9eba850e5ce23fba67e67a8702e892b925bf1c362d153c4b89'
    m=load(mp)
    assert m['revision']==revision and m['revisions']['controle']==base
    assert all(m[k]==v for k,v in mapping(load(ref/'manifest.json')).items())
    assert sha(title)==m['title']['sha256']
    assert {p.name:sha(p) for p in Path(m['common']['LARP_XESS_PATH']).glob('*.dll')}==m['intel']
    assert (ab/'partida.ps1').read_text(encoding='utf8')==(lab/'partida.ps1').read_text(encoding='utf8').replace('@MANIFEST@',sha(mp))
    assert sha(lab/'estado.py')==sha(ab/'estado.py')
    for name,s in m['support'].items():assert sha(ab/name)==s
    expected=set(cmds)|set(m['support'])|{'partida.ps1','candidata/manifest.json'}
    a,b=[{x['name']:x['sha256'] for x in m[k]} for k in ('controlFiles','files')]
    assert len(a)==190 and len(b)==191
    assert a=={f['name']:f['sha256'].lower() for f in load(ref/'manifest.json')['files']}
    assert sorted(k for k in b if b[k]!=a.get(k))==['bin/vodka.exe','priority.f2']
    for arm,key in [('controle','controlFiles'),('candidata','files')]:
        for row in m[key]:
            rel=arm+'/'+row['name']
            expected.add(rel)
            p=ab/rel
            assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],rel
    assert b['priority.f2']==sha(lab/'catalog/priority.f2')
    header,body=(ab/'candidata/priority.f2').read_bytes().split(b'\n',1)
    assert header==b'SANTCAT1 '+blake3(body).hexdigest().encode()
    selection=load(ev/'selection.json')
    assert len(selection)==len(body.splitlines())==63
    assert Counter((r['key'],int(r['quad'])) for r in selection)==Counter((l.split()[2].decode(),int(l.split()[3])) for l in body.splitlines())
    assert sum(int(r['quad']) for r in selection)==5
    verify_dry(m,load(ev/'dry.json'))
    # verify_dry checks every recorded output path, independent of subsequent real sessions.
    log=next((lab/'logs').glob(buildtag+'-*.log')).read_text(encoding='utf-8-sig')
    tests=[int(k) for k in re.findall('test result: ok. ([0-9]+) passed; 0 failed',log)]
    assert tests==[299,0,141,4,2,2,0] and sha(qa).upper() in log and b['bin/vodka.exe'].upper() in log and 'DRS unchanged' in log and 'código 0 em' in log
    assert all(x in log for x in ['30 ignored;','7 ignored;'])
    print('Checking PE, source and D3D12 ABI',flush=True)
    data=dict(revision=revision,base=base,release=release(m),source=compare_source(),shaderCheck=compare_shader_files(m),qa=sha(qa),gpu=tests[0],translator=sum(tests[2:]),manual=[30,7],dry=len(cmds),manifest=sha(mp),controlFiles=len(a),candidateFiles=len(b),buildLog=sha(next((lab/'logs').glob(buildtag+'-*.log'))))
    print('Checking cache, saves and DRS',flush=True)
    data['reference']=inspect_reference()
    files=hashes(ab)
    assert set(files)==expected,set(files)^expected
    index=ev/'AB.sha256'
    assert files==seal(ab,index)
    data.update(allFiles=len(files),index=sha(index))
    save(ev/'auditoria.json',data)
    print('OK',data['revision'],data['allFiles'],data['dry'],data['index'],flush=True)
