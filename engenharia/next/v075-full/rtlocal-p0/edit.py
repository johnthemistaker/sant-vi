from pathlib import Path
import re
root=Path('shaders/replace')
f=root/'trace_shadow_rays.hlsli'
s=f.read_text()
key='// One Wave32 group publishes'
assert s.count(key)==1
f.write_text(s.replace(key,'''// All lanes participate. Flip only bits that vary within a tile, so each
// step combines disjoint sets of pixels without sharing scratch storage.
void shadow_rays_tile_reduce_step(inout uint4 ranges, inout uint2 sums, uint delta)
{
    uint peer = WaveGetLaneIndex() ^ delta;
    uint4 b = WaveReadLaneAt(ranges, peer);
    uint2 m = WaveReadLaneAt(sums, peer);
    ranges = uint4(min(ranges.x, b.x), max(ranges.y, b.y),
                   min(ranges.z, b.z), max(ranges.w, b.w));
    sums += m;
}

'''+key))
for prefix,start,store,opening in [('002e',4267,4303,4306),('dbdb',8224,8262,8265),('0e64',5581,5625,5628),('96cc',7111,7155,7160)]:
 f=next(root.glob(prefix+'*.hlsl'))
 lines=['']+f.read_text().splitlines(True)
 indent=lines[start][:-len(lines[start].lstrip())]
 assert '+ 512u' in lines[store] and lines[opening].strip()=='{' and 'if (0u ==' in lines[opening-1]
 lines[opening]+='    '+lines[store]
 lines[store]=''
 if prefix in ('002e','dbdb'):
  a,b,c,d,v,k=(17485,17487,17483,17480,17513,17539) if prefix=='002e' else (33228,33229,33231,33227,33258,33284)
  assert lines[start].strip()==f'uint _{v};' and lines[start+17].strip()=='}'
  block=f'''// Vote on both pixels together. Short-circuiting a wave op drops mismatching lanes.
uint refV = WaveReadLaneFirst(_{a});
uint refC = WaveReadLaneFirst(_{c});
uint _{v} = WaveActiveAllTrue((_{a} == refV) && (_{b} == refV)) ? 0xffffffffu : 0u;
uint _{k} = WaveActiveAllTrue((_{c} == refC) && (_{d} == refC)) ? 0xffffffffu : 0u;'''
  length=18
 else:
  q=prefix=='0e64'
  lds='_91' if q else '_92'
  assert lines[54].strip()==f'groupshared uint {lds}[640];'
  for i in ([54,5566,5571,5572] if q else [54,7088,7101,7102]): lines[i]=''
  block='''// Bit 3 selects the tile. Bit 4 connects its two interleaved rows.
uint4 ranges = uint4(min(_19178, _19167), max(_19182, _19167),
                     min(_19203, _19164), max(_19207, _19164));
uint2 sums = uint2(uint((_19187 == 0.0f) ? 0.0f : _19188),
                   uint((_19194 == 0.0f) ? 0.0f : _19195));''' if q else '''// Bits 3 and 4 select the tile, leaving eight contiguous lanes.
uint4 ranges = uint4(min(_22221, _22187), max(_22229, _22187),
                     min(_22256, _22179), max(_22245, _22179));
uint2 sums = uint2(uint((_22246 == 0.0f) ? 0.0f : _22247),
                   uint((_22257 == 0.0f) ? 0.0f : _22258));'''
  for delta in ([1,2,4,16] if q else [1,2,4]):
   block+=f'\nshadow_rays_tile_reduce_step(ranges, sums, {delta}u);'
  block+=('''
uint _19228 = ranges.x, _19229 = ranges.y;
uint _19242 = ranges.z, _19243 = ranges.w;
uint _19240 = sums.x;''' if q else '''
uint _22285 = ranges.x, _22286 = ranges.y;
uint _22297 = ranges.z, _22298 = ranges.w;
uint _22295 = sums.x;''')
  lines[start+32]=re.sub(lds+r'\[\w+\]','sums.y',lines[start+32])
  length=28
 lines[start:start+length]=[indent+l+'\n' for l in block.splitlines()]
 out=''.join(lines)
 if length==28: assert not re.search(r'\b'+lds+r'\b',out)
 f.write_text(out)

