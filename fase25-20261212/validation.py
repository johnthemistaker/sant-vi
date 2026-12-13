from training import *
import learn
def parsecat(p):
 h,ss=p.read_bytes().split(b'\n',1)
 assert h==b'SANTCAT1 '+digest(ss).encode()
 return {identity(l.split()[2],int(l.split()[3])) for l in ss.decode().splitlines()}
def main():
 prior3=set()
 for l in prior.read_text(encoding='utf8').splitlines():
  if re.match(r'\| (A|B30|B40) · \d+ \|',l):
   arm,frame,kind,ms,blob,k=map(str.strip,l.split('|')[1:-1])
   if re.fullmatch('[0-9a-f]{32}',k):prior3.add(identity(k,kind.endswith('quad')))
 ctrl=parsecat(ab/'candidata/priority.f2')
 prior3=prior3-ctrl
 model=parsecat(root/'adaptive.f2')
 obs=json.loads((root/'evidence/observations09.json').read_text())
 route=[p for p in obs if 2518<=p['start_frame']<=7755]
 res={}
 for tag,sel in [('F2',ctrl),('prior_inferred_only',prior3),('holdout_union',ctrl|prior3),('fit09',model)]:
  res[tag]={'recipes':len(sel)}
  for cutoff in [0,100,500,1000]:
   hits=[p for p in route if p['elapsed_us']>=cutoff*1000]
   got=[p for p in hits if p['key'] in sel]
   res[tag][cutoff]=[len(got),len(hits),len(set(p['key'] for p in got))]
 print(res)
 dump('holdout.json',res)
 times=[]
 for log in sorted((root/'logs').glob('clock25*')):
  for l in log.read_text(errors='replace').splitlines():
   if l.startswith('Order '):num,mode=map(int,re.findall(r'\d+',l))
   elif l.startswith('BURST '):
    row=dict((k,int(v)) for k,v in re.findall(r'(\w+)=(\d+)',l)); assert row['rows']+row['lost']==286776
    times.append(dict(rep=num,mode=mode,**row))
 assert len(times)==16
 for mode in (0,1):
  print(mode,{k:statistics.median(r[k] for r in times if r['mode']==mode) for k in row})
 dump('clock25.json',times)
 index=table()
 sel=json.loads((root/'evidence/selection.json').read_text())
 other=next(k for k in index if k not in model and index[k][0]=='G')
 ver=learn.epoch()
 test=root/'evidence/trial.s25'
 body=(f"{other} 1 3248 1 5150000 0 6500 1100 0\n"+f"{sel[0]['base']} 0 3230 1 0 0 0 51 1\n").encode()
 test.write_bytes(f'SANTCOST1 {ver} {digest(body)}\n'.encode()+body)
 data=learn.records(test,ver)
 fitted=learn.feedback(sel,index,[data])
 assert any(x['base']==other and x['quad'] and x['priority']>5000 for x in fitted)
 assert next(x['priority'] for x in fitted if x['key']==sel[0]['key'])==sel[0]['priority']
 for variant in ['wrong','corrupt','duplicate']:
  tampered=root/'evidence'/f'{variant}.s25'
  ss=body if variant=='wrong' else body*2
  h=digest(body) if variant=='corrupt' else digest(ss)
  tampered.write_bytes(f'SANTCOST1 {ver} {h}\n'.encode()+ss)
  try:learn.records(tampered,'00'*32 if variant=='wrong' else ver)
  except ValueError:continue
  raise AssertionError(variant)
 writecat(index,fitted,root/'evidence/trained-test.f2')
 print('journal merge OK',len(fitted),ver)
if __name__=='__main__':main()

