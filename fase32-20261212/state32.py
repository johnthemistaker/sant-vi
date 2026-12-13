from catalog32 import *
P=Path("C:/Sant-VI-dev/manual-eab701c/partida/cache/pipelines")
pro=json.load(open(p/'source.json'))
def start(k):
 f=P/(k+'-pipelines.txt')
 assert hashlib.sha256(f.read_bytes()).hexdigest()==pro['partida/cache/pipelines/'+f.name]
 return set(f.read_text().splitlines())
draw=start('drawn');quad=start('quad')
selected={k for mode,k,q,r in [l.split()for l in (p/'selection-B.tsv').read_text().splitlines()] if mode=='refill'}
native=draw|quad|set(plan)|selected
i=8;S={};a=[]
for l in (p/'catalog-B.tsv').read_text().splitlines():
 k,ok,t=l.split();n=struct.unpack_from('<I',b,i)[0];raw=b[i+4:i+4+n];i+=4+n;S[k]=hashlib.sha256(raw[1+raw[0]*9:]).hexdigest()[:8];a.append(k)
F=collections.defaultdict(list)
for k,(_,t,hs,n) in allk.items():
 if t!='compute':F[t,hs].append(k)
known=collections.Counter((allk[k][1],S[k]) for k in native if k in allk)
full=collections.Counter((allk[k][1],S[k])for k in allk)
first=collections.Counter((allk[keys[0]][1],S[keys[0]])for keys in F.values())
if __name__=='__main__':
 for k,v in first.most_common(20):print(k,v,full[k],known[k])
 print(sum(v>=2 and known[k]==0 for k,v in full.items()),sum(v for k,v in full.items() if v<4 and not known[k]))
