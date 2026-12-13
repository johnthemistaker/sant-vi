from pathlib import Path
import subprocess,re
root=Path(__file__).resolve().parent
repo=root/'src'
a=(root/'ports/direct.patch').read_text(encoding='utf8')
# The base carries the selective #5470 retirement in front of insert_entry.
a=a.replace(' fn insert_entry<S>(\n     map: &mut BTreeMap<(u64, usize), Entry<S>>,\n     key: (u64, usize),',' // Selective port of Clancy 6edd7e2 / LarpCity db1f46b, GPL-3.0-or-later.\n fn retire_outside() -> bool {\n     static ON:std::sync::OnceLock<bool>=std::sync::OnceLock::new();')
patch=root/'ports/direct-ready.patch'
patch.write_bytes(a.encode())
for check in [True,False]:
 subprocess.run(['git','apply',*(['--check'] if check else []),'--ignore-space-change','-C1',str(patch)],cwd=repo,check=True)
def added(name,number):
 t=(root/'ports'/name).read_text(encoding='utf8').split('@@ -'+number+',',1)[1].split('\n@@ ',1)[0].split('\ndiff --git ',1)[0]
 return '\n'.join(line[1:] for line in t.splitlines() if line.startswith('+'))+'\n'
host=repo/'crates/larp-gpu/src/host.rs'
s=host.read_text(encoding='utf8')
def insert(where,lines):
 global s
 assert s.count(where)==1,where
 s=s.replace(where,lines+where)
insert('    /// A buffer as ['+chr(96)+'Host::uav_buffer'+chr(96)+']'+"'s of "+chr(96)+'size'+chr(96)+' bytes placed',added('direct1.patch','15304'))
insert('        // Taken buffers\' and buffer objects\' bytes\n',added('direct1.patch','10360'))
insert('        // Signal after the copy uploads so the fence can complete during',added('direct1.patch','10371')+added('direct2.patch','10387'))
insert('        copy_line(frames);',added('direct1.patch','14122'))
insert('impl Host {\n    /// Whether the host runs mesh shaders',added('direct2.patch','6606'))
insert('            self.card_sent(queue);\n            lists.clear();',added('direct2.patch','10481'))
insert('        crate::cardzones::layers_unread();',added('direct2.patch','10660'))
host.write_bytes(s.replace('\n','\r\n').encode())


