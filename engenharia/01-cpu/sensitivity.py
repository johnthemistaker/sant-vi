"""Second harness. Put the whole publish step outside the record loop, as in the real mirror path."""
from pathlib import Path
src=Path('temp/driver.rs').read_text()
lo=src.index('     let mut g=if $live')
hi=src.index('\n    }',lo)
old=src[lo:hi]
src=src[:lo]+'''     $publish(&$made,&$reg,idx,k);'''+src[hi:]
src=src.replace('$live:expr,$reg:expr',' $live:expr,$reg:expr,$publish:ident').replace('false,incumbent)','false,incumbent,issue_old)').replace('true,final_reg)','true,final_reg,issue_new)').replace('true,bits)','true,bits,issue_new)')
for tag,module,flag in [('old','made64','false'),('new','fold','true')]:
 body=old.replace('$reg','registry').replace('$made','m').replace('$live',flag)
 src+=f'\n#[inline(never)] fn issue_{tag}(m:&{module}::Made,registry:&Registry,idx:usize,k:usize){{\n{body}\n}}\n'
src=src.replace('    if a==64 && ratio!=32{continue}', '    if a!=10{continue}')
Path('temp/alternate.rs').write_text(src)

