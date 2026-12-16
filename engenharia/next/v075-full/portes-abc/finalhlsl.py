from common import *
f=Path('shaders/replace/6871d6e4b3ac9a10.compute.hlsl')
sub(f,'        v200[uint3(fx, fy, uint(z))]', '''        v1e0[uint3(fx, fy, uint(z))] = float4(aS, 0.0f);
        v200[uint3(fx, fy, uint(z))]''')

