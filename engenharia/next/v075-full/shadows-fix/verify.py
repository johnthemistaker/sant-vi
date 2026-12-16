import subprocess as sp,sys,json,hashlib,os,tempfile
from cache import work,sha,app
launch=app.parents[1]/'Users/joaop/Projetos/Lancador'
build=app/'suporte/build.json'
catalog=launch/'versoes.json'
profile=app/'suporte/perfil.json'
exe=app/'bin/SantVi.exe'
ini=app/'partida/data/7952987A/settings.ini'
bindings=app/'bin/bindings.ini'
old='130a87718083f1a615871d0cd813f4a846a5d854'
oldsha='8a137a5f639e5df81dc4ee7500744ce8fb58cbd4cce0580dccbe0db1c351f5c6'
oldbind='bb6e346bcdd32b26c94e896bba97373e4617ade726fc5eda788b0b1d49562975'
def read(f): return json.loads(f.read_bytes())
def save(f,obj): f.write_bytes((json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode())
def idle():
 sp.run(['pwsh','-NoProfile','-Command','if (Get-Process SantVi,vodka,game_scarlett_master -ErrorAction Ignore) {exit 1}'],check=True)
def plans(tag,head):
 commands={'launcher':['pwsh','-NoProfile','-File','jogar-versao.ps1','-Versao','sant-vi-next','-Seco'],
 'direct':['pwsh','-NoProfile','-File','jogar-sant-vi-next.ps1','-Config',str(build),'-Modo','seco'],
 'python':[sys.executable,'-B',str(app/'suporte/iniciar.py'),'--dry-run']}
 result={}
 for name,cmd in commands.items():
  idle()
  run=sp.run(cmd,cwd=launch,env=dict(os.environ,PYTHONIOENCODING='utf-8'),capture_output=True,encoding='utf-8-sig')
  output=run.stdout+run.stderr
  (work/f'{tag}-{name}.log').write_bytes(output.encode())
  print(name,run.returncode,flush=True)
  if name=='python' and run.returncode:
   assert 'bindings.ini' in output and sha(bindings)==oldbind,output
   result[name]=dict(code=run.returncode,reason=output.strip())
   continue
  assert run.returncode==0,output
  plan=json.loads(run.stdout[run.stdout.index('{'):])
  assert plan['build']==head
  result[name]=dict(code=0,plan=plan)
 assert result['launcher']==result['direct']
 save(work/f'{tag}-plans.json',result)
 return result
if __name__=='__main__':
 assert read(build)['commit']==old and sha(exe)==oldsha
 plans('pre',old)
