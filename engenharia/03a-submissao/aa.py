"""Fresh processes and unique files only. No driver/device initialization."""
from pathlib import Path
import subprocess,hashlib,tempfile,os,json,re,statistics
from history import stats,root
def sample(binary,test,on,tag):
    path=root/'temp'/('aa-'+tag+'.tsv')
    if path.exists():raise RuntimeError(path)
    env=dict(os.environ,LARP_TIMELINE_V2='1')
    env.pop('LARP_TIMELINE_PATH',None)
    if on:env['LARP_TIMELINE_PATH']=str(path)
    result=subprocess.run([str(root/'target'/binary),'--test-threads=1','--ignored','--exact',test,'--nocapture'],
        capture_output=True,env=env,cwd=root/'src',timeout=45)
    log=(result.stdout+result.stderr).decode('utf8',errors='replace')
    assert result.returncode==0 and '1 passed' in log,log
    count=size=lost=0;digest=None
    if on:
        content=path.read_bytes()
        size=len(content);count=content.count(b'\n')-1
        digest=hashlib.sha256(content).hexdigest()
        lost=int(content.rstrip().rsplit(b'\t',1)[-1])
        if test.endswith('writer'):
            assert count==777*240+1 and b'\ns_end\t' in content and lost==0,(count,lost)
            assert content.count(b'\ns_front\t')==240*256
        path.unlink()
    else:assert not path.exists()
    row=dict(tag=tag,binary=binary,test=test,on=on,rows=count,bytes=size,sha=digest,lost=lost,log=log)
    if test.endswith('writer'):
        m=re.search(r's03a on=(true|false) wave_ns=(\d+) (\d+) (\d+) total_us=(\d+)',log)
        assert m and (m[1]=='true')==on
        row.update(zip(['p50_ns','p95_ns','p99_ns','wall_us'],map(int,m.groups()[1:])))
    if test.endswith('burst09'):
        m=re.search(r'BURST rows=(\d+) lost=(\d+) wall_us=(\d+) worker_median_us=(\d+) worker_p99_us=(\d+)',log)
        assert m and int(m[1])+int(m[2])==24*11949 and int(m[1])==count
        row.update(zip(['rows','lost','wall_us','worker_us','worker_p99_us'],map(int,m.groups())))
    return row
def main():
    allrows=[];report={}
    prod='production-tests.exe';probe='probe-tests.exe'
    for name in [prod,probe]:
        allrows.append(sample(name,'timeline::synthetic_timeline',True,'sanity-'+name))
    for k in ['aa','ab','burst']:
        pairs=[]
        for i in range(11):
            order=[0,1] if i%2==0 else [1,0]
            trials={}
            for j in order:
                tag=f'{k}-{i}-{j}'
                if k=='burst':
                    r=sample([prod,probe][j],'timeline::burst09',True,tag)
                else:
                    r=sample(probe,'probe::s03a_writer',k=='ab' and j==1,tag)
                allrows.append(r);trials[j]=r
            if i:pairs.append(trials)
        metrics=['wall_us','lost','worker_us','worker_p99_us'] if k=='burst' else ['p50_ns','p95_ns','p99_ns']
        report[k]={key:{'a':stats(t[0][key] for t in pairs),'b':stats(t[1][key] for t in pairs),
                      'paired_delta':stats(t[1][key]-t[0][key] for t in pairs)} for key in metrics}
        print(k,report[k],flush=True)
        (root/'evidence/aa.json').write_text(json.dumps(dict(rows=allrows,summary=report),indent=2))
if __name__=='__main__':main()
