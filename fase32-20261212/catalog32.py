from pathlib import Path
import csv,json,struct,collections,hashlib
p=Path('../fase31-20261212/manual-1519'); d=Path('../analises/20261212-1558-97d2813')
rows=list(csv.DictReader(open(d/'pso-52.csv',encoding='utf-8-sig')))
b=(p/'offline-plan/created-pipelines.bin').read_bytes();i=8;allk={}
for j,l in enumerate((p/'catalog-B.tsv').read_text().splitlines()):
 k,ok,t=l.split();n=struct.unpack_from('<I',b,i)[0];a=b[i+4:i+4+n];i+=4+n
 hs=tuple(f'{struct.unpack_from("<Q",a,2+9*j)[0]:016x}'for j in range(a[0]));allk[k]=(j,t,hs,len(a))
assert i==len(b) and len(allk)==88578
plan=[l.split()[0] for l in (d/'resident.s3').read_text().splitlines()[1:]]
stages=collections.Counter(h for j,t,hs,n in allk.values()for h in hs);families=collections.Counter(hs for _,_,hs,_ in allk.values())
seen=set(h for k in plan if k in allk for h in allk[k][2])
if __name__=='__main__':
 for r in rows:
  j,t,hs,n=allk[r['base']]
  print(r['session'],r['key'][:6],int(r['us'])//1000,j,str(hs[0][:5])+':'+str(stages[hs[0]])+' '+str(hs[-1][:5])+':'+str(stages[hs[-1]]),families[hs],''.join(str(int(h in seen)) for h in hs),n)
