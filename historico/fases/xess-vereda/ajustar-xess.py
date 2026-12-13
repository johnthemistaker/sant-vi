from pathlib import Path
import re
root=Path('S:/Sant-VI-dev/xess-vereda')
def replace_once(t,a,b):
    assert t.count(a)==1,a
    return t.replace(a,b,1)
for name in ('clancy-175','clancy-171','ciclo1','fg-nativo'):
    prefix='clancy' if name.startswith('clancy') else 'larp'
    tree=root/name
    run=tree/f'apps/{prefix}/src/run.rs'
    text=run.read_text(encoding='utf-8')
    line=f'        (dlss::DITTO, "DittoSR", {prefix}_hle::fsr::prepare(ditto)),\n'
    text=replace_once(text,line,line+f'        (dlss::XESS, "XeSS", {prefix}_hle::xess::prepare()),\n')
    run.write_text(text,encoding='utf-8',newline='\n')
    g=tree/f'crates/{prefix}-gpu/src/dlss.rs'
    text=g.read_text(encoding='utf-8')
    text=replace_once(text,'pub const DITTO: u32 = 3;','pub const DITTO: u32 = 3;\npub const XESS: u32 = 4;')
    text=text.replace('[OnceLock<String>; 3] = [const { OnceLock::new() }; 3]', '[OnceLock<String>; 4] = [const { OnceLock::new() }; 4]')
    text=text.replace('FSR | DITTO)', 'FSR | DITTO | XESS)').replace('[DLSS, FSR, DITTO]', '[DLSS, FSR, DITTO, XESS]')
    text=replace_once(text,'        _ => true,\n    }\n}\n\nfn name', '        XESS => crate::xess::ready(),\n        _ => true,\n    }\n}\n\nfn name')
    text=replace_once(text,'        DITTO => "DittoSR",','        DITTO => "DittoSR",\n        XESS => "XeSS",')
    i=text.index('taken => match upscaler_of')
    j=text.index('            _ =>',i)
    text=text[:j]+'            XESS => said.push(crate::xess::version().map_or("XeSS".to_owned(), |v| format!("XeSS {v}"))),\n'+text[j:]
    text=replace_once(text,'    fsr: Option<crate::fsr::Context>,','    fsr: Option<crate::fsr::Context>,\n    xess: Option<crate::xess::Context>,')
    text=replace_once(text,'let (fsr, code) = match upscaler','let (fsr, xess, code) = match upscaler')
    text=replace_once(text,'(Some(fsr), code)\n        }\n        _ => (None, FFX_OK),','(Some(fsr), None, code)\n        }\n        XESS => {\n            let (xess, code) = crate::xess::create(desc);\n            (None, Some(xess), code)\n        }\n        _ => (None, None, FFX_OK),')
    text=replace_once(text,'        fsr,\n','        fsr,\n        xess,\n')
    text=text.replace('ctx.fsr.is_none() && NGX', 'ctx.fsr.is_none() && ctx.xess.is_none() && NGX')
    rej=g.with_suffix('.rs.rej').read_text(encoding='utf-8').splitlines()
    i=rej.index('+    if let Some(xess) = &ctx.xess {')
    new_block='\n'.join(s[1:] for s in rej[i:] if s.startswith('+'))+'\n'
    key='        return crate::fsr::dispatch(fsr, ctx.flags, desc, title_list);\n    }\n'
    text=replace_once(text,key,key+new_block)
    g.write_text(text,encoding='utf-8',newline='\n')
    for p in (run,g):
        p.with_suffix('.rs.rej').unlink()
