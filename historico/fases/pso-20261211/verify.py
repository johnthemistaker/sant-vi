"""Read-only verification of release, test inputs and outputs. No executable under test runs."""
import csv,hashlib,json,subprocess,struct,sys
from pathlib import Path
lab=Path(__file__).resolve().parent
ev=lab/'evidence'
ssd=Path("C:/Sant-VI-dev/pso-20261211")
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def git(*s):return subprocess.check_output(['git','-C',str(lab/'src'),*s],text=True).strip()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def pairs(tag,expected):
    folder=ev/tag
    binary=load(folder/'binaries.json')
    for arm,(path,h) in binary.items():
        assert sha(Path(path))==h
        assert Path(path).name==('sant-f.exe' if arm=='B' or tag=='final-reads' else 'sant-a.exe')
    data=list(map(json.loads,(folder/'pairs.jsonl').read_text().splitlines()))
    assert len(data)==expected
    assert len({(r['id'],r['scenario']) for r in data})==expected
    for r in data:
        a,b=r['A'],r['B']
        assert a['hash']==b['hash'] and len(a['hash'])==64
        assert r['sequence']==('AB' if r['id']%2==0 else 'BA')
        for field in ('n','salt','hits','waste','lead'):assert a[field]==b[field]==r['config'][field]
        for side in (a,b):
            assert sum(side['order'])==side['wait_us']
            assert len(side['order'])==a['n']
            assert side['submit_us']<=side['fence_us']<=side['end_us']
            assert side['calls']==side['loaded']+side['made']
        if r['scenario']=='cached':
            assert a['loaded']==b['loaded']==a['n'] and a['made']==b['made']==0
            if tag=='final-reads':assert 'read_hits' not in a and b['read_hits']>0
        if r['scenario']=='driver':assert a['front_us']<1000 and b['front_us']<1000
        if r['scenario']=='wrong':assert b['made']==a['made']==a['n']
    return dict(pairs=len(data),commands_per_arm=sum(2*r['A']['n'] for r in data),outputs_equal=True)
def verify():
    ref='9ce1d887eb00ee79cb7f100540f69634b7e74a04'
    head=git('rev-parse','HEAD')
    assert not git('status','--porcelain')
    measured='654bc4e9643994e25e9fe3b8e0a940b3a18dce78'
    testfile='crates/larp-gpu/src/pipeline/blobs.rs'
    assert git('diff','--name-only',measured,head)==testfile
    def production(rev):
        return git('show',rev+':'+testfile).split('#[cfg(test)]\nmod tests {')[0]
    assert production(measured)==production(head) and 'fn remove_empty_fixture' not in production(head)
    assert head=='8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57'
    unchanged=['crates/larp-gpu/src/'+x+'.rs' for x in ['xess','xefg','shader_cache','streamline','pager','mips','rt','draw','descriptor','dlss','queue','pipeline/samplers']]
    unchanged+=['crates/larp-shader','shaders','Cargo.lock']
    assert not git('diff','--name-only',ref,head,'--',*unchanged)
    package=load(ev/'final-package.json')
    assert package==load(ssd/'candidata/manifest.json')
    assert package['revision']==head and package['upstream']==ref
    for file in package['files']:
        assert sha(ssd/'candidata'/file['name'])==file['sha256'].lower(),file
    release=lab/'bin'/head[:7]/'vodka.exe'
    assert sha(release)==sha(ssd/'candidata/bin/vodka.exe')
    assert sha(ssd/'candidata/first-use-seed.txt')==sha(lab/'metadata/priority-seed.txt')
    assert sha(lab/'metadata/catalog.tsv')==sha(lab/'metadata/catalog-first.tsv')
    keys=(lab/'metadata/priority-seed.txt').read_text().splitlines()[1:]
    assert len(set(keys))==len(keys)==3117
    assert set(keys)==set((lab/'metadata/later-seed.txt').read_text().splitlines()[1:])
    for item in load(ev/'priority.json'):assert keys[item['new']-1]==item['key']
    deps=(ev/'final-vodka.d').read_text().replace(chr(92),'/')
    assert 'pipeline/make/ahead.rs' in deps and 'pipeline/blobs/stage.rs' in deps and 'pipeline/replay.rs' not in deps
    data=release.read_bytes()
    stock=(lab/'bin/upstream/vodka.exe').read_bytes()
    assert data[:2]==b'MZ' and data[struct.unpack_from('<I',data,60)[0]:][:6]==b'PE\0\0d\x86'
    markers=['LARP_PSO_SEED','LARP_PSO_AHEAD','LARP_PSO_READ_AHEAD','first-use-v1.txt','pipeline ahead: live lazy creations only','pipeline ahead: validated blob reads','LARP_TITLE_PRESENT_RAW']
    offsets={m:data.find(m.encode()) for m in markers}
    assert all(i>=0 for i in offsets.values())
    assert all(m.encode() not in stock for m in markers)
    assert all(m in data for m in (b'LARP_XESS_PATH',b'LARP_XESS_FG'))
    assert b'SANT_FIXTURE' not in data and b'pipeline::replay::replay' not in data
    sdk=Path(package['common']['LARP_XESS_PATH'])
    intel={dll.name:sha(dll) for dll in sdk.glob('*.dll')}
    assert intel=={'libxess_fg.dll':'ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27','libxell.dll':'d2030dcd694fda8f2ec7e044b13e6db8f0b56d4ba9113a5efad334e3f3ded8c7','libxess.dll':'251659dd84a3e84de67c886a4186e01f3eca49b00641906fe38bb6b807e5d5b7'}
    checks=load(ev/'final-stress/stress.json')
    assert len(checks)==13
    assert all(x['result']['hash']==checks[0]['result']['hash'] for x in checks if x['result']['n']==12)
    sets={t:pairs(t,n) for t,n in [('final',36),('final-reads',8),('final-tails',24)]}
    print(json.dumps(dict(upstream=ref,revision=head,benchmark_revision=measured,sha256=sha(release),patch_sha256=sha(lab/'sant-vi.patch'),markers=offsets,
        package_files=len(package['files']),seed_sha256=sha(lab/'metadata/priority-seed.txt'),testsets=sets,stress=len(checks),intel=intel,unchanged=unchanged),indent=2))
if __name__=='__main__':verify()

