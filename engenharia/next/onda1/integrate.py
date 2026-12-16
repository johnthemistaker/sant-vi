from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read('list/thin.rs')
replace('(next_chunk?, false)','(next_chunk?, false, false)')
save()
read('pipeline/manifest.rs')
replace('const RUNTIME_ONLY: [&str; 56] = [','const RUNTIME_ONLY: [&str; 57] = [\n    "LARP_NEXT_ZLIB_CACHE",')
save()
t=(v/'reuse.rs').read_text('utf8')
t=t.replace(section(t,'    static CACHE:', '    static ON:'),'''    static CACHE: std::sync::LazyLock<[Mutex<Shard>; SHARDS]> =
        std::sync::LazyLock::new(|| std::array::from_fn(|_| Mutex::new(Shard::default())));
''')
f=repo/'crates/larp-hle/src/modules/dstorage.rs'
s=f.read_text('utf8');eol='\r\n' if b'\r\n' in f.read_bytes() else '\n'
replace('mod store;','mod store;\nmod reuse;')
replace('None => inflate(source, out).map_err(|hr| fail(request, hr, "zlib")),','None => reuse::inflate(source, out).map_err(|hr| fail(request, hr, "zlib")),')
save()
(f.parent/'dstorage/reuse.rs').write_text(t,'utf8')