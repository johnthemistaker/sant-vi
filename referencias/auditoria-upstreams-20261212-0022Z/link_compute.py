"""CPU serialization of describing data only. No D3D device, adapter, PSO or shader compilation."""
from pathlib import Path
import sys, os, ctypes as ct
sys.path.insert(0, str(Path(__file__).parent))
from check_cache import *
from io import BytesIO
from collections import defaultdict,Counter
U=ct.c_uint32;Ptr=ct.c_void_p
class Params(ct.Structure):_fields_=[('kind',U),('pad',U),('args',U*4),('visibility',U),('pad2',U)]
class Versioned(ct.Structure):_fields_=[('ver',U),('pad',U),('n',U),('params',Ptr),('num_samplers',U),('samplers',Ptr),('flags',U)]
assert ct.sizeof(Versioned)==48 and ct.sizeof(Params)==32
lib=ct.WinDLL(os.path.join(os.environ['SystemRoot'],'System32','d3d12.dll'))
serialize=lib.D3D12SerializeVersionedRootSignature
serialize.restype=ct.c_long
serialize.argtypes=[ct.POINTER(Versioned),ct.POINTER(Ptr),Ptr]
sam=text('sant/crates/larp-gpu/src/pipeline/samplers.rs').split('const TITLE:')[1].split('= [')[1].split('];')[0]
title=[tuple(int(t.strip(),0) for t in m.split(',')) for m in re.findall(r'\[([0-9xa-fA-F,\s]+)\]',sam)]
assert len(title)==27
def decode(data):
 f=BytesIO(data)
 def read(n):
    b=f.read(n);assert len(b)==n;return b
 def w():return struct.unpack('<I',read(4))[0]
 def raw():return read(w())
 assert read(4)==b'VSH1' and w()==7
 code=raw();assert code[:4]==b'DXBC'
 user=[struct.unpack('<4I',read(16)) for _ in range(w())]
 nd=((max((u[0] for u in user),default=-1)+4)//4)*4
 read(16*w())
 ss=tuple(struct.unpack('<10I',read(40)) for _ in range(w()))
 arr=tuple(raw() for _ in range(3))
 return (nd,ss,arr),code
@lru_cache(None)
def root(fields,stores):
 nd,ss,arr=fields
 if any(t not in title for t in ss):return None
 places=b'sampler places'+word(1)+b''.join(word(title.index(t)) for t in ss) if ss else b''
 sm=(U*(13*len(ss)))(*(v for n,t in enumerate(ss) for v in (*t,n,0,0)))
 p=[];ranges=[]
 def add(kind,a,b,c):
    t=Params();t.kind=kind;t.args[:]=a,b,c,0;p.append(t)
 if nd:add(1,0,0,nd)
 for kind,slots in enumerate(arr,2):
    for slot in slots:
        if (kind==4 and slot not in range(248,255)) or (kind==3 and slot==252):
            v=(U*6)(int(kind==4),1,slot,1,2 if kind==4 else 4,0)
            ranges.append(v);ptr=ct.addressof(v)
            add(0,1,0,ptr&0xffffffff);p[-1].args[3]=ptr>>32
        else:
            static=kind==2 or (kind==3 and slot not in (253,254,255) and (248<=slot<252 or not stores))
            add(kind,slot,1,4 if static else 2)
 params=(Params*len(p))(*p)
 desc=Versioned(2,0,len(p),ct.addressof(params) if p else None,len(ss),ct.addressof(sm) if ss else None,0xc00)
 out=Ptr()
 if serialize(ct.byref(desc),ct.byref(out),None)!=0:return None
 vt=ct.cast(out,ct.POINTER(ct.POINTER(Ptr))).contents
 def call(idx,ret):return ct.WINFUNCTYPE(ret,Ptr)(vt[idx])(out)
 try:
    n=call(4,ct.c_size_t);assert 0<n<1048576
    return ct.string_at(call(3,Ptr),n)+places
 finally:call(2,U)
def hostkey(r,dxil):
 return hash3(b''.join(u64(len(item))+item for item in [b'compute',r,dxil,b''])).hexdigest()[:32]
def run():
 mix=json.loads(text('by-crlf.json'))['sant']
 ids=json.loads(text('compute-ids.json'))
 guide=text(A/'GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md')
 targets=re.findall(r'\x60([0-9a-f]{32})\x60',guide)
 mainshaders={sh for sh,v in ids.items() if v['inHist'] and v['inHist']<=2701}
 known=list(csv.DictReader((S.parent/'pso-20261211/evidence/compute-join.csv').open()))
 expected={(item['shader'],item['blob']) for item in known}
 blobs={p.parent.name+p.name for p in B.glob('??/'+'?'*30)}
 old=set(json.loads(text(A/'inventario-cache.json'))['old'])
 names=defaultdict(list);rows=[]
 for sh in ids.keys()&mix.keys():
    k=mix[sh];fields,code=decode((V/k[:2]/k[2:]).read_bytes())
    tries={hostkey(r,code) for stores in (True,False) if (r:=root(fields,stores))}
    for name in tries&blobs:
        row=dict(shader=sh,blob=name,dxil_bytes=len(code),**ids[sh])
        names[name].append(row);rows.append(row)
 print('keys',len(ids),'transl',len(ids.keys()&mix.keys()),'signatures',root.cache_info(),'mapped',len(rows),'unique blobs',len(names),'expected ref',len(expected),'ref reproduced',sum((r['shader'],r['blob']) in expected for r in rows),'old mismatches',sum(r['blob'] in old and (r['shader'],r['blob']) not in expected for r in rows))
 print('long candidates')
 for k in targets:
    if k in names:print(k,[(m['shader'],m['inHist'],m['seed']) for m in names[k]])
 print('current asks',len(mainshaders),'linked',len({r['shader'] for r in rows}&mainshaders))
 save('compute-links.json',dict(sorted(names.items())))
if __name__=='__main__':run()

