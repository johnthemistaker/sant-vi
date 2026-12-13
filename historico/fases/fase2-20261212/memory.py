from resume import *
def replay(p):
 rows=[];textures=[];g=[]
 lines=p.read_text(encoding='utf-8-sig').splitlines()
 assert 'DRS unchanged' in lines and any('código 0 em' in s for s in lines)
 for l in lines:
  if l.startswith('MIXARM '):_,mode,i=l.split()
  if l.startswith('TEX '):
   z=dict(item.split('=',1) for item in l.split()[1:])
   z['delta']=(int(z['local0'])-int(z['local1']))/2**20
   textures.append(z)
  if l.startswith('MIX '):
   z=dict(item.split('=',1) for item in l.split()[1:])
   z.update(mode=mode,run=i);rows.append(z)
  if l.startswith('GEOM '):
   z=dict(item.split('=',1) for item in l.split()[1:])
   assert z['va_same']=='true' and int(z['verified'])==80<<20
   z.update(mode=mode,run=i);g.append(z)
 assert len(textures)==12 and len(g)==36 and len(rows)==180
 assert len({(x['mode'],x['run'],x['k']) for x in rows})==180
 out={'mix':group([x for x in rows if x['k']!='0'],['mode'],['allocation_us','elapsed_us','local','cap','shared','move_us']),
      'first':group([x for x in rows if x['k']=='0'],['mode'],['elapsed_us','local']),
      'texture':group(textures,['fmt'],['delta','copy_readback_us','shared0','shared1'])}
 return out
if __name__=='__main__':
 d=replay(next((root/'logs').glob('memmix1-*.log')))
 (root/'evidence/memory.json').write_text(json.dumps(d,indent=2))
 print(d['texture'])
 for k,r in d['mix'].items():print(k,round(r['local'][0]/2**20,2),r['cap'][0]/2**20,r['elapsed_us'][:2],r['move_us'][0])
