"""Freeze an isolated pair. Refuses to replace any different file."""
from support import *
from training import f2
import subprocess as sp
src=root/'src'
def git(*args):return sp.check_output(['git','-C',src,*args])
rev=git('rev-parse','HEAD').decode().strip()
built=root/'bin'/rev[:12]
control='9d90fec28b803b53b115f2bcd6a392302dd454e8'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def info(p,r):
 check(p)
 assert p.stat().st_nlink==1
 return dict(name=p.relative_to(r).as_posix(),sha256=sha(p),bytes=p.stat().st_size)
def payload(m,arm):
 out=base/arm
 entries=[]
 for spec in m['files']:
  k=spec['name'];p=ref/'candidata'/k
  check(p)
  assert sha(p)==spec['sha256'],p
  if arm=='candidata':
   if k=='bin/vodka.exe':p=built/'vodka.exe'
   elif k=='priority.f2':k='adaptive.f2';p=root/k
  dest=out/k
  write(dest,p.read_bytes())
  assert not os.path.samefile(dest,p)
  entries.append(info(dest,out))
 if arm=='candidata':
  p=out/'priority.f2'
  write(p,(ref/'candidata/priority.f2').read_bytes())
  entries.append(info(p,out))
 return entries
def options():
 return [
 ('01 A - Controle Fase 2 30','A30',{}),
 ('02 B - Fase 2.5 30','B30',{}),
 ('03 B - Fase 2.5 40','B40',{'LARP_FRAME_RATE':'40'}),
 ('04 B - Diagnostico completo 30','B-trace',dict(LARP_F2_TRACE='1',LARP_CPU_SUBMIT_TRACE='1',LARP_TIMELINE_V2='1',LARP_TIMELINE_PATH='{run}/logs/timeline.tsv')),
 ('opcoes/05 B - Cadencia 60','B60',dict(LARP_FRAME_RATE='60')),
 ('opcoes/06 B - Aprender com sessoes fechadas 30','B-train',dict(LARP_PSO_CATALOG='{run}/logs/trained.f2')),
 ('opcoes/07 B - Texturas adaptativas 30','B-tex',dict(LARP_TEX_COMPACT='adaptive')),
 ('opcoes/08 B - Realocacao de geometria 30','B-move',dict(LARP_TILE_HEAPS='split',LARP_HEAP_SPARE='adaptive',LARP_GEOMETRY_MOVE='adaptive')),
 ('opcoes/09 B - Sem pistas de bind 30','B-nohint',dict(LARP_PSO_BIND_HINT='0')),
 ('opcoes/10 B - Encaixe por custo 30','B-pack',dict(LARP_HELD_FIT='packed')),
 ('opcoes/11 B - Scratch graduado 30','B-scratch',dict(LARP_SCRATCH_FIT='1')),
 ('opcoes/13 B - Somente indices e cadencia 30','B-cpu',dict(LARP_PSO_CATALOG='{base}/priority.f2',LARP_PSO_BIND_HINT='0',LARP_PSO_ADAPTIVE='0',LARP_PSO_EPOCH=None,LARP_PSO_OBSERVATIONS=None,LARP_HELD_FIT='0')),
 ('opcoes/12 B - Promocao diferida 30','B-thin',dict(LARP_THIN_DEMAND='1')),
 ('opcoes/14 B - Sem encaixe 30','B-first',dict(LARP_HELD_FIT='0')),
 ]
def freeze():
 assert __debug__
 assert ("VODKA-BUILD-ID:sant-f25-"+rev+";").encode() in (built/'vodka.exe').read_bytes()
 assert sha(ref/'candidata/manifest.json')=='1a53fb095d803b9eba850e5ce23fba67e67a8702e892b925bf1c362d153c4b89'
 m=load(ref/'candidata/manifest.json')
 assert not git('status','--porcelain') and m['revision']==control
 assert sha(ref/'candidata/bin/vodka.exe')=='fe5f93380032a9294e29b722a322386dfbc1aa30403638e357f5fbe50aa58f7a'
 assert sha(root/'adaptive.f2')=='f89e4f27ed9630659274629e65063ead0d303382ffda7d9f83e92c54c8ffda6b'
 support()
 m['revision']=rev;m['revisions']=dict(controle=control,candidata=rev)
 m['build']=str(built);m['controlFiles']=payload(m,'controle');m['files']=payload(m,'candidata')
 m['controle']=dict(m['candidata'])
 m['candidata'].update(
  LARP_PSO_CATALOG='{base}/adaptive.f2',LARP_PSO_EPOCH=schema,LARP_PSO_OBSERVATIONS='{run}/logs/costs.s25',
  LARP_PSO_ADAPTIVE='1',LARP_PSO_BIND_HINT='1',LARP_EVENT_CAP='1',
  LARP_SUBMIT_RANGE_INDEX='1',LARP_SUBMIT_FLIGHT_RANGES='1',LARP_THIN_DEMAND='0',
  LARP_TILE_HEAPS='off',LARP_HEAP_SPARE='off',LARP_HELD_FIT='1',LARP_SCRATCH_FIT='0',
  LARP_CPU_SUBMIT_TRACE='0',LARP_TIMELINE_V2='0')
 m['support']={k:sha(base/k) for k in ['estado.json','estado.py','consultar-perfil.py']}
 for p in sorted((base/'aprendizado').rglob('*')):
  check(p)
  if p.is_file():m['support'][p.relative_to(base).as_posix()]=sha(p)
 m['profiles']={key:dict(arm='controle' if key=='A30' else 'candidata',env=env) for name,key,env in options()}
 m['shortcuts']={name+'.cmd':key for name,key,env in options()}
 m['policy']=dict(calibration='post-R4',generation='SANTCOST1',driver='32.0.16.2140',gpu='NVIDIA GeForce RTX 5060 Ti',history='B-train only',frozenCatalog=sha(root/'adaptive.f2'),qa='offline only')
 dest=base/'candidata/manifest.json'
 write(dest,json.dumps(m,indent=2,ensure_ascii=False)+'\n')
 launcher=(f2/'partida.ps1').read_text(encoding='utf-8-sig').replace('@MANIFEST@',sha(dest)).replace('FaseDois','FaseDoisMeio').replace('sant-f2-','sant-f25-')
 assert sha(f2/'partida.ps1')=='ceb79b7b61123ee6b9f4af247f8b6268204a978b7e73d853f4b88377e91ab1b9'
 launcher=launcher.replace('$resumo=[ordered]@{',"""$placa=Get-CimInstance Win32_VideoController | Where-Object Name -eq $m.policy.gpu | Select-Object -First 1
if(!$placa){throw 'Adaptador de referência ausente.'}
if($placa.DriverVersion -ne $m.policy.driver){
 if($Perfil -eq 'B-train'){throw 'Driver diferente do histórico da calibração.'}
 if($arm -eq 'candidata'){[void]$iniciar.Environment.Remove('LARP_PSO_OBSERVATIONS');$op.Remove('LARP_PSO_OBSERVATIONS')}
 Write-Warning 'O driver mudou. Histórico desativado. Refaça o controle antes de comparar.'
}
$resumo=[ordered]@{driver=$placa.DriverVersion;""")
 launcher=launcher.replace(" $logsAB=Join-Path $privado 'logs'",""" $logsAB=Join-Path $privado 'logs'
 if($Perfil -eq 'B-train'){
  & $python -I -B "$pacote/aprendizado/learn.py" $chave
  if($LASTEXITCODE){throw 'Falha ao gerar o catálogo desta sessão.'}
  $resumo['trainedHash']=(Get-FileHash "$logsAB/trained.f2").Hash
 }""")
 write(base/'partida.ps1',launcher.replace('\n','\r\n'))
 template=next(ref.glob('02 *.cmd')).read_text(encoding='ascii')
 assert 'SANT_SOMENTE_CONFERIR' in template and '-Perfil "B30"' in template
 for name,key in m['shortcuts'].items():
  cmd=template.replace('-Perfil "B30"','-Perfil "'+key+'"')
  if name.startswith('opcoes/'):cmd=cmd.replace('%~dp0partida.ps1','%~dp0..\\partida.ps1')
  write(base/name,cmd.replace('\n','\r\n'))
 print('sealed',rev,sha(dest),len(m['files']),len(m['support']),len(m['profiles']))
if __name__=='__main__':freeze()
