"""Private chain, artifact, identity and inherited test checks. Run from this package."""
from pathlib import Path
import hashlib,json,os,re,subprocess,tempfile,zipfile,shutil,sys
here=Path(__file__).resolve().parent
os.chdir(here)
os.environ.update(GIT_OPTIONAL_LOCKS='0',TEMP=str(here/'temp'),TMP=str(here/'temp'))
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def git(*args,repo='src',env=None):
    return subprocess.check_output(['git','--no-lazy-fetch','-C',repo,*args],env=env).decode().strip()
def log(p):
    b=p.read_bytes()
    return b.decode('utf-16' if b.startswith(b'\xff\xfe') else 'utf-8-sig',errors='replace')
def save(name,data):Path('evidence/'+name+'.json').write_text(json.dumps(data,indent=2))
base=Path('../baseline-0175fa2');entry=Path('../02-pso-r2')
b=json.loads((base/'BASELINE.json').read_text('utf-8-sig'))
start='0175fa27aa00da84991a54cf769c4db64be707a0'
prior='56af84187a818d7c148da0d73bf6ad839ad669a9'
assert b['commit']==start and git('rev-parse',start+'^{tree}')==b['tree']
assert git('rev-parse',prior+'^{tree}')=='b54a4eaa94cf799139cfedc96d911a052ee872e0'
assert git('rev-parse','HEAD',repo=entry/'src')==prior
assert git('branch','--show-current',repo=entry/'src')=='sant/02-base-r2'
assert not git('status','--porcelain',repo=entry/'src')
head=git('rev-parse','HEAD'); tree=git('rev-parse','HEAD^{tree}')
assert head=='f8ebe4b10568ef4ad8cfb099609ac57785c6717d' and tree=='ae59bc10e7d1d1b88fd0c23a5e9fb59e40bd221e'
assert git('branch','--show-current')=='sant/03a-submissao' and not git('status','--porcelain')
assert not git('remote')
git('diff','--check',start,head)
git('fsck','--no-dangling')
chain=git('rev-list','--reverse',start+'..'+head).splitlines()
assert chain[:5]==json.loads((entry/'evidence/verified.json').read_text())['commits_from_baseline']
assert chain[4]==prior and len(chain)==10
for h,label in [(prior,'entry'),(start,'baseline')]:
    Path('evidence/'+label+'-diff.txt').write_text(git('diff','--stat',h,head)+'\n')
paths=git('diff','--name-only',prior,head).splitlines()
assert set(paths)==set(['apps/larp/Cargo.toml','crates/larp-gpu/Cargo.toml']+
    ['apps/larp/src/'+f+'.rs' for f in ('main','run','hooks','heap_events','submission')]+
    ['crates/larp-gpu/src/'+f+'.rs' for f in ('fence','heapfeed','host','lib','list','list/thin','probe','queue','queue/progress','residency','timeline')])
assert not git('diff','--name-only',prior,head,'--','crates/larp-shader','launcher','shaders','crates/larp-gpu/src/pipeline','crates/larp-gpu/src/overlay')
patches=Path('patches');patches.mkdir(exist_ok=True);proof=[]
for c in chain:
    (patches/(c+'.patch')).write_bytes(subprocess.check_output(['git','-C','src','diff','--binary',c+'^',c]))
with tempfile.TemporaryDirectory(dir=here/'temp') as tmp:
    env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'proof.index'))
    git('read-tree',head,env=env)
    for reverse in (True,False):
        for c in (reversed(chain) if reverse else chain):
            path=(patches/(c+'.patch')).resolve()
            git('apply','--cached','--whitespace=nowarn',*(['--reverse'] if reverse else []),path,env=env)
            actual=git('write-tree',env=env)
            dest=git('rev-parse',c+'^' if reverse else c)
            assert actual==git('rev-parse',dest+'^{tree}'),(c,actual)
            proof.append(dict(commit=c,reverse=reverse,target=dest,tree=actual,sha=sha(path)))
assert proof[4]['target']==prior and proof[9]['target']==start and proof[-1]['tree']==tree
save('rollback',proof)
print('rollback',len(proof),head,tree,flush=True)
if '--quick' in sys.argv:sys.exit()
for name,h in b['artifacts'].items():assert sha(base/name)==h
assert sha(entry/'SHA256SUMS.txt')=='559165889d854a5586365c250efae4a0a1e31ebc159130d96bcf87eda2b3c936'
controls={}
for label,expected in [('01-cpu',330),('01-cpu-r2',284),('02-pso',255),('02-pso-r2',258)]:
    d=Path('..')/label
    lines=(d/'SHA256SUMS.txt').read_text('utf-8-sig').splitlines()
    assert len(lines)==expected,(label,len(lines))
    for line in lines:
        h,p=line.split('  ',1);assert sha(d/p)==h,(label,p)
    controls[label]=len(lines)
    print('controls',label,len(lines),flush=True)
with zipfile.ZipFile(base/'controle-01.zip') as z:
    assert len(z.namelist())==b['control_files']
    assert digest(z.read('Jogar/bin/vodka.exe'))==b['exe']
    assert json.loads(z.read('Jogar/manifesto.json'))['perfis']['01']==b['profile']
    pos='Jogar/bin/shader-replace/'
    ref={p[len(pos):]:digest(z.read(p)) for p in z.namelist() if p.startswith(pos)}
    plan=digest(z.read('Jogar/resident.s3'))
shader=Path('src/target/shader-replace')
assert len(ref)==177 and {p.relative_to(shader).as_posix():sha(p) for p in shader.rglob('*') if p.is_file()}==ref
assert plan==sha('temp/offline-plan/resident.s3')==sha(entry/'bin/56af841/resident.s3')
assert sha(entry/'bin/56af841/vodka.exe')=='5dcfdff79d6b051320a5bee5bba2dc90147b099369aa7fa78711bf92ec4bd7f6'
for pf in ('','first-'):
    files={p.name.removeprefix(pf):sha(p) for p in Path('temp/offline-plan').glob(pf+'selected-*.txt')}
    assert len(files)==21 and files=={p.name:sha(p) for p in Path('../../fase32-20261212/offline-plan').glob('selected-*.txt')}
for name in ('rust-prewarm-seed32.tsv','rust-prewarm-offline-plan.tsv','replay_r2.json'):
    assert sha('evidence/'+name)==sha(entry/'evidence'/name),name
old={p.name:log(p) for p in (entry/'logs').glob('checks-*.log')}
assert len(old)==30
checks={}
for name,raw in old.items():
    new=log(Path('logs')/name)
    def tests(s):return sorted(re.findall(r'^test (\S+) \.\.\.',s,re.M))
    def count(s):return int(re.search(r'test result: ok\. (\d+) passed; 0 failed',s)[1])
    assert count(new)==count(raw)>0 and tests(raw)==tests(new) and len(tests(new))>=count(new),name
    checks[name]=count(new)
sync=log(Path('logs/checks-sync.log'))
assert 'test result: ok.' in sync and 'concurrent_rewind' in sync
for a in (0,1):
    for flag in (0,1):
        assert 'mirror=0 output=0 held=5' in log(Path(f'logs/red-{a}-{flag}.log'))
        assert 'mirror=1 output=2 held=0' in log(Path(f'logs/green-{a}-{flag}.log'))
for name in ('late','ring'):assert '1 passed' in log(Path('logs/'+name+'.log'))
if '--controls' not in sys.argv:assert 'OK' in log(Path('logs/test_analyze.log'))
if '--controls' in sys.argv:
    print('preserved',controls,sum(checks.values()),plan);sys.exit()
exe=Path('target/release/vodka.exe');image=exe.read_bytes()
assert ('sant-03a-'+head).encode() in image
for token in (b'LARP_S01_FEED',b'LARP_S01_SLOT_BITS',b'fold64',b's03a on=',b's_publish',b's_session',b's_front',b's_unmet',b's_attempt'):
    assert token not in image,token
assert str(head) in log(Path('logs/build-history.txt'))
assert 'Finished' in log(Path('logs/probe-check.log'))
assert 'Finished' in log(Path('logs/probe-test.log'))
aa=json.loads(Path('evidence/aa.json').read_text())
assert len(aa['rows'])==68
assert all(x['lost']==0 for x in aa['rows'] if x['test']!='timeline::burst09')
assert sum(1 for x in aa['rows'] if x['test']=='probe::s03a_writer' and x['on'])==11
assert all(Path(p).is_file() for p in ('evidence/sites.json','evidence/dense.json','evidence/waves.json','evidence/strata.json','evidence/history.json'))
assert json.loads(Path('evidence/sites.json').read_text())['sites_checked']==6
assert '11 tests' in log(Path('logs/test_analyze.log'))
pressure=json.loads(Path('evidence/pressure.json').read_text())
assert len(pressure['rows'])==39 and sha('target/entry-tests.exe')=='b33a8bbbc41340069169bd927258a6e07653dd631931b07716512ec6b02525c1'
stress=[r for r in aa['rows']+pressure['rows'] if r['test']=='timeline::burst09']
assert all(r['rows']+r['lost']==24*11949 for r in stress)
losses=[(r['tag'],r['lost']) for r in stress if r['lost']]
print('stress losses (reject these runs)',losses)
out=Path('bin')/head[:7];out.mkdir(exist_ok=True,parents=True)
shutil.copyfile(exe,out/'vodka.exe')
assert sha(exe)==sha(out/'vodka.exe')
assert sha(exe) in Path('CHECKPOINT.md').read_text(encoding='utf8')
report=dict(head=head,tree=tree,entry=prior,baseline=start,commits=chain,controls=controls,checks=checks,stress_reject=losses,
    inherited_passes=sum(checks.values()),sync=count(sync),shaders=len(ref),plan=plan,exe=sha(exe),input_exe=sha(entry/'bin/56af841/vodka.exe'),
    baseline_exe=b['exe'],production_tests=sha('target/production-tests.exe'),probe_tests=sha('target/probe-tests.exe'),
    replay=sha('evidence/replay_r2.json'),files=paths)
save('verified',report)
print('verified',sum(checks.values()),count(sync),sha(exe))
