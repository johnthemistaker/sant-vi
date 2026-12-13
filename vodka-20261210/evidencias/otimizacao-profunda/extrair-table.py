import pathlib,re,sys
root=pathlib.Path(sys.argv[1])/'crates/larp-gpu/src'
out=pathlib.Path(sys.argv[2])
t=(root/'tablefill.rs').read_text(encoding='utf-8')
draw=(root/'draw.rs').read_text(encoding='utf-8')
constants=re.findall(r'^pub\(crate\) const (?:SRV|UAV|CBV|CLASS_SHIFT|INDEX):[^;]+;',t,re.M)
assert len(constants)==5
entries=t[t.index('pub(crate) fn entries('):t.index('\n#[cfg(test)]',t.index('pub(crate) fn entries('))]
if 'pub(crate) fn shape(' in t:
    begin=t.index('pub(crate) fn shape(')
    end=t.index('\n}',begin)+2
    pred=t[begin:end]
    entries=entries.replace(pred,'')
else:
    mask=re.search(r'const SHAPE: u32 = ([^;]+);',draw)[1].replace('tablefill::','')
    expr=re.search(r'&& (built\.entries\.iter\(\)\.zip\(&built\.before\)\.all\([^\n]+);',draw)[1]
    pred='fn shape(entries: &[u32], before: &[u32]) -> bool {\n    const SHAPE: u32 = '+mask+';\n    '+expr.replace('built.entries','entries').replace('&built.before','before')+'\n}'
out.joinpath('table_extraida.rs').write_text('\n'.join(constants)+'\n'+entries+'\n'+pred+'\n',encoding='utf8')

