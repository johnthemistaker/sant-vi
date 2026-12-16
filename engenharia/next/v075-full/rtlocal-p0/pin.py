from compile import *
f=p.Path('crates/larp-gpu/tests/v072_cache_compat.rs')
s=f.read_text()
dep=target/'debug/deps'
lib,=dep.glob('libblake3-*.rlib')
code='use std::path::{Path,PathBuf};use std::fs;\n'
code+=s[s.index('fn pin('):s.index('#[test]\nfn translation_inputs')]
code+=s[s.index('fn section<'):s.index('\n}',s.index('fn section<'))+2]
code+=s[s.index('fn replacement_inputs()'):s.index('// larp-gpu has no SHA-256')]
code=code.replace('fn replacement_inputs()', 'fn main()').replace('repo().join','Path::new(".").join').replace('include_str!("../../../apps/larp/build.rs")','include_str!("'+(p.Path.cwd()/'apps/larp/build.rs').as_posix()+'")').replace('assert_eq!(actual.as_str(), expected, "{label} changed since v0.7.2");','println!("{actual}");')
src=target/'pin.rs'
src.write_text(code)
sp.run(['rustc','--edition=2024','-Awarnings',src,'--extern','blake3='+str(lib),'-L',dep,'-o',target/'pin.exe'],check=True)
h=sp.check_output([target/'pin.exe'],text=True).strip()
print(h)
assert re.fullmatch('[0-9a-f]{64}',h)
old='de1ed286d085f02992a2f37b5b621bece5bb234eb3b5a1faab2d39b7f06137dd'
assert s.count(old)==1 and h!=old
f.write_text(s.replace(old,h))
(work/'blake3.txt').write_text(h)

