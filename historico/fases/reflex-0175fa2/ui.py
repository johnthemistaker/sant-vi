from pathlib import Path
g=Path('S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src')
p=g/'overlay/sant/hud.rs'
s=p.read_text(encoding='utf8')
s=s.replace('    fn extra_lines(&self)', '''    fn warp_height(&self) -> i32 {
        22 * ["Frame Warp", "Aval. / Present / falhas", "Entrada / giro"]
            .iter().filter(|k| self.value(k).is_some()).count() as i32
    }
    fn extra_lines(&self)''')
s=s.replace('h as u32),','(h + data.warp_height()) as u32),',1)
s=s.replace('let base = h - 77;', 'let base = h - 77 - d.warp_height();')
i=s.index('    if let Some(age) = d.value("Idade da entrada")')
j=s.index('        c.label(origin, base + 51, 150',i)
s=s[:i]+'''    if let Some(phase) = d.value("Frame Warp") {
        c.label(origin, base + 49, 263, 14, p.fg, &format!("Reflex 2 · {phase}"));
        if let Some(counts) = d.value("Aval. / Present / falhas") {
            c.label(origin, base + 71, 263, 13, p.fg_muted, &format!("Aval./Present/falhas  {counts}"));
        }
        if let Some(turn) = d.value("Entrada / giro") {
            c.label(origin, base + 93, 263, 14, p.fg, &format!("Entrada / giro   {turn}"));
        }
    }
    let base = base + d.warp_height();
    {
'''+s[j:]
p.write_text(s,encoding='utf8')
p=g/'framewarp.rs'
s=p.read_text(encoding='utf8')
s=s.replace('/// Fast-path check: true when Reflex 2 Frame Warp is enabled.', '/// Fast-path request bit only. Availability and presentation are tracked separately.')
p.write_text(s,encoding='utf8')
