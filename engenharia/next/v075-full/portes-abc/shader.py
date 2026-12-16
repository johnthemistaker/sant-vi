from common import *
f=Path('shaders/replace/4e816e1ef600ddcf.compute.hlsl')
s=read(f)
s=s.replace('groupshared uint _65[2];','''groupshared uint _65[2];
// Fullres tile: nearest distance, sum, squared sum and quantized class per Wave32.
// The existing group barrier before the tile decision joins both halves.
groupshared uint4 tile_halves[2];''')
s=s.replace('float _6215 = WaveActiveMin','float nearest_half = WaveActiveMin')
s=s.replace(lines(f,1764,1777),'')
s=s.replace(lines(f,1786,1800),'''    bool _6305 = _204 >= 32u;
    uint _6315 = uint(mad(_6294, _6301, 0.5f));
    float _6330 = _6294 * _6294;
    float _6332 = (_6294 == 0.0f) ? 0.0f : _6330;
    uint _6333 = asuint(_6332);
    float sum_half = WaveActiveSum(_6294);
    float square_half = WaveActiveSum(_6332);
    // The quantizer yields 0..255. A mixed half cannot be uniform with its peer.
    bool uniform_half = WaveActiveAllEqual(_6315);
    if (WaveIsFirstLane()) {
        tile_halves[_6305 ? 1u : 0u] = uint4(asuint(nearest_half), asuint(sum_half),
            asuint(square_half), uniform_half ? _6315 : 0xffffffffu);
    }
''')
s=s.replace(lines(f,1807,1807),'''    uint4 half0 = tile_halves[0], half1 = tile_halves[1];
    float _6215 = min(asfloat(half0.x), asfloat(half1.x));
    float _6329 = asfloat(half0.y) + asfloat(half1.y);
    float _6334 = asfloat(half0.z) + asfloat(half1.z);
'''+lines(f,1764,1777)+lines(f,1807,1807))
s=s.replace(lines(f,1813,1813),'    bool _6384 = half0.w == 0xffffffffu || half0.w != half1.w;\n')
s=s.replace('asuint(float((countbits(_6306) + countbits(_6307)) & 255u))','asuint(64.0f)')
assert s.count('GroupMemoryBarrierWithGroupSync')==read(f).count('GroupMemoryBarrierWithGroupSync') and '_6306' not in s
save(f,s)
f=Path('shaders/replace/6871d6e4b3ac9a10.compute.hlsl')
s=read(f)
s=s.replace('struct Sums {','''// W1: inspect the exponent directly so fast math cannot fold the NaN/Inf check.
bool3 valid_water(float3 v) { return (asuint(v) & 0x7fffffffu) < 0x7f800000u; }
bool valid_depth(float v) { return (asuint(v) & 0x7fffffffu) < 0x7f800000u; }

struct Sums {''')
s=s.replace(lines(f,398,398),'''    // Exclude a bad sample from all six sums and their common denominator.
    act = act && all(valid_water(s)) && all(valid_water(t));
'''+lines(f,398,398))
s=s.replace(lines(f,1983,1991),lines(d/f,1984,1994).replace('isfinite(', 'valid_water('))
s=s.replace(lines(f,2601,2604),lines(d/f,2607,2616).replace('isfinite(D)','valid_depth(D)').replace('isfinite(K.z21)','valid_depth(K.z21)').replace('isfinite(', 'valid_water('))
s=s.replace('f16_bits(K.z21) <<','f16_bits(valid_depth(K.z21) ? K.z21 : 65504.0f) <<').replace('f16_bits(K.dist) <<','f16_bits(valid_depth(K.dist) ? K.dist : 0.0f) <<')
save(f,s)

