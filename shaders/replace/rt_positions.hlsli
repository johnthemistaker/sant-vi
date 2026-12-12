// Sant-VI. Both layouts are relocatable. The high bit of G distinguishes
// the indexed header from the original prefix sums. All offsets are bytes.
// An odd return value tags a packed triangle, never an actual byte address.
uint rt_triangle(uint copy, uint geometry, uint primitive)
{
    if (copy == RT_NONE) return RT_NONE;
    uint header = rt_pool.Load(copy);
    uint geometries = header & 0x7fffffffu;
    if (geometry >= geometries) return RT_NONE;
    if (header >> 31u) {
        uint2 data = rt_pool.Load2(copy + 4u + 8u * geometry);
        if (primitive >= data.y) return RT_NONE;
        return (copy + data.x + 8u * primitive) | 1u;
    }
    uint2 first = rt_pool.Load2(copy + 4u + 4u * geometry);
    if (primitive >= first.y - first.x) return RT_NONE;
    return copy + 4u * (geometries + 2u) + 36u * (first.x + primitive);
}

// Called only at the original loads, inside the valid-hit branch. Three
// 16-bit vertex indices and the distance to the vertex array in units of
// 8 bytes. No normals, positions, or transform operands are quantized.
uint3 rt_vertices(uint token)
{
    if ((token & 1u) == 0u) return token + uint3(0u, 12u, 24u);
    uint at = token & ~1u;
    uint2 packed = rt_pool.Load2(at);
    uint base = at + 8u * (packed.y >> 16u);
    return base + 12u * uint3(packed.x & 65535u, packed.x >> 16u, packed.y & 65535u);
}
