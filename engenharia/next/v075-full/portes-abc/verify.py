import subprocess as sp,sys,json,hashlib,os,tempfile
from cache import work,sha,app
launch=app.parents[1]/'Users/joaop/Projetos/Lancador'
build=app/'suporte/build.json'
catalog=launch/'versoes.json'
profile=app/'suporte/perfil.json'
exe=app/'bin/SantVi.exe'
ini=app/'partida/data/7952987A/settings.ini'
bindings=app/'bin/bindings.ini'
old='d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415'
oldsha='ae10b832e6111207a0014231d4685a720a5637db465aa26798e3bee6419e9ef6'
oldbind='bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975'
def read(f): return json.loads(f.read_bytes())
def save(f,obj): f.write_bytes((json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode())
def idle():
 sp.run(['pwsh','-NoProfile','-Command','if (Get-Process SantVi,vodka,game_scarlett_master -ErrorAction Ignore) {exit 1}'],check=True)
def plans(tag,head):
 commands={c:['pwsh','-NoProfile','-File','jogar-sant-vi-next.ps1','-Config',str(build),'-Console',c,'-Modo','seco'] for c in ['series-s','series-x']}
 result={}
 for name,cmd in commands.items():
  idle()
  run=sp.run(cmd,cwd=launch,env=dict(os.environ,PYTHONIOENCODING='utf-8'),capture_output=True,encoding='utf-8-sig')
  output=run.stdout+run.stderr
  (work/f'{tag}-{name}.log').write_bytes(output.encode())
  print(name,run.returncode,flush=True)
  assert run.returncode==0,output
  plan=json.loads(run.stdout[run.stdout.index('{'):])
  assert plan['build']==head
  result[name]=dict(code=0,plan=plan)
 assert all(c==v['plan']['console'] for c,v in result.items())
 save(work/f'{tag}-plans.json',result)
 return result
if __name__=='__main__':
 assert read(build)['commit']==old and sha(exe)==oldsha
 plans('pre',old)
