from replay import *
from collections import Counter
out={}
verified=json.load(open(w/'evidence/vsh1-04.json'))
for k in (w/'programs.txt').read_text().split():
 d=w/'profile-dxil'/(k+'.dxil')
 stages=d.with_suffix('.dxil.txt').read_text(encoding='utf-8-sig')
 raw=d.read_bytes()
 assert raw[:4]==b'DXBC' and k in verified
 with zipfile.ZipFile(s/'arquivo-bancada/s3-replay08.zip') as f:
  ref=f.read(verified[k][0][0])[12:12+len(raw)]
  assert raw[:4]+raw[20:]==ref[:4]+ref[20:]
 body=stages.split('define void @main() {')[1].split('\n}')[0]
 blocks=re.split(r'\n; <label>:[^\n]*',body)
 ops=Counter(re.findall(r'call .*?@dx\.op\.(\w+)',body))
 loads=('rawBufferLoad','bufferLoad','textureLoad','sample','sampleLevel','sampleBias','sampleGrad','sampleCmp','sampleCmpLevelZero','textureGather','cbufferLoadLegacy')
 peak=chain=defs=count=0
 for block in blocks:
  last={};start={};depth={}
  for i,l in enumerate(block.splitlines()):
   l=l.strip().split(';')[0]
   if not l:continue
   count+=1
   m=re.match(r'%(\d+) = (.+)',l)
   deps=re.findall(r'%(\d+)\b',m[2] if m else l)
   for a1 in deps:
    if a1 in start:last[a1]=i
   if not m:continue
   dest=m[1];start[dest]=i;defs+=1
   op=re.search(r'@dx\.op\.(\w+)',l)
   depth[dest]=max((depth.get(z,0)for z in deps),default=0)+int(bool(op and op[1] in loads))
   chain=max(chain,depth[dest])
  changes=Counter()
  for x in last:changes[start[x]]+=1;changes[last[x]+1]-=1
  live=0
  for j in sorted(changes):live+=changes[j];peak=max(peak,live)
 z=dict(size=len(raw),program_sha=hashlib.sha256(raw).hexdigest(),archive_sha=hashlib.sha256(ref).hexdigest(),full_match=ref==raw,body_equal=True,stage='mesh' if 'Mesh Shader' in stages else 'pixel',threads=re.findall(r'NumThreads=(.+)',stages),depth_output=re.findall(r'DepthOutput=(.+)',stages),instructions=count,blocks=len(blocks),ssa=defs,intrablock_live_peak=peak,intrablock_data_dependent_loads=chain,load_sites=sum(ops[x] for x in loads),heap=ops['createHandleFromHeap'],barriers=sum(v for x,v in ops.items()if 'barrier'in x.lower()),ops=ops)
 out[k]=z;print(k,*[z[n]for n in ['size','full_match','instructions','blocks','ssa','intrablock_live_peak','intrablock_data_dependent_loads','load_sites','heap','barriers']],{x:v for x,v in ops.items()if x.startswith(('wave','sample','store','emit','discard','atomic','setMesh'))})
(w/'evidence/dxil.json').write_text(json.dumps(out,indent=2))
