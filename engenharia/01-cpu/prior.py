from trace import *
data=collections.defaultdict(dict)
for t in ['prior','timing-pins']:
 for l in Path('logs/'+t+'.log').read_text('utf8').splitlines():
  if 'BIND_RUN ' in l:
   w,j,on,ns,check=l.split('BIND_RUN ')[1].split()
   k='bind'+w
  elif 'WATCH ' in l:
   shape,n,j,on,ns,iters,check=l.split('WATCH ')[1].split()
   k='watch'+shape+'-'+n
  elif 'S32_PIN ' in l:
   mode,j,on,ns,pins,check=l.split('S32_PIN ')[1].split()
   k='pin'+mode
  else:continue
  data[k][int(j),on=='true']=(int(ns),check)
for j in range(1,11):
 for on in [0,1]:
  for l in Path(f'logs/copy-{j}-{on}.log').read_text('utf8').splitlines():
   if 'COPY_REPLAY ' not in l:continue
   arm,kind,n,ns,p99,worst,digest=l.split('COPY_REPLAY ')[1].split()
   assert (arm=='true')==bool(on) and int(n)==60356
   data['copy'+kind][j,on]=(int(ns),digest)
out={}
for k,d in sorted(data.items()):
 ids=sorted(set(j for j,_ in d))
 assert len(ids)>=10
 assert all(d[j,0][1]==d[j,1][1] for j in ids),k
 x=[d[j,0][0]/1000 for j in ids];y=[d[j,1][0]/1000 for j in ids]
 out[k]=dict(pairs=len(x),a_us=st.median(x),b_us=st.median(y),delta_us=st.median(a-b for a,b in zip(x,y)),wins=sum(a>b for a,b in zip(x,y)),digest_equal=True)
assert len(out)==27,len(out)
Path('evidence/prior.json').write_text(json.dumps(out,indent=2))
print('reviewed',len(out))

