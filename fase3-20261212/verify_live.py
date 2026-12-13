"""Corroborate resident PSOs in the actual release trace and check replay profile by bytes."""
from verify_seed import *
from matrix import capture
import re
processcheck()
proof={}
proof['build']=read(lab/'evidence/audit.json')['head']
n='s3-rua'
p=ssd/'sessoes'/n
seed_ok(p)
r=capture(n)
logs=p/'logs'
text=(logs/'play.err').read_text(encoding='utf8',errors='replace').splitlines()
menu=next(x for x in text if 'the title gets its input' in x)
info=next(x for x in text if 'resident work issued' in x)
check('missing=0 ' in info and 'preload_ram_skipped=0' in menu,'resident')
proof.update(menu=menu,info=info,trace=r)
proof['workshop']={}
for key in ['1575f599e53edab13662f564a1b939dd','13f7e292f1720c3f0b461b959a72216f']:
 rows=[x for x in text if 'S3 create key='+key in x]
 proof['workshop'][key]=rows
 check(len(rows)==1 and rows[0]<menu and 'ahead=true' in rows[0] and 'ready=true' in rows[0] and 'rejected=0' in rows[0],rows)
proof['runtime']=[x for x in text if any(k in x for k in ('DLSS: feature made','indexed FP32 positions enabled','top block','list-local descriptor pages staged','heap(s) of tiles','driver profile writes unavailable'))]
check(not r['refused'] and not r['sample']['drops'],'rejected or dropped')
check(r['clock']=={'33333':5},'clock')
put(lab/'evidence/runtime-proof.json',proof)
guard()
print('Confirmed',n,r['clock'],r['alias'],r['menu'],proof['workshop'])
