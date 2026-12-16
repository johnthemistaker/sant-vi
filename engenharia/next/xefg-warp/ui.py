from pathlib import Path
import os
root=Path('C:/Users/joaop/Projetos/Lancador')
stage=Path(__file__).parent/'vereda'
pending={}
def edit(rel,*changes):
 p=root/rel;raw=p.read_bytes()
 s=raw.decode('utf8').replace('\r\n','\n')
 for a,t in changes:
  assert s.count(a)==1,(rel,a,s.count(a))
  s=s.replace(a,t)
 pending[rel]=s.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode()
edit('app/src/core/next.rs',('''        if fg && get(values, "frame_generator") != "dlss" {
            return Err("Para usar Frame Warp, escolha DLSS-G ou desligue o XeFG.");
        }
''',''),
('    compatibility(values).map_err(str::to_owned)?;', '''    compatibility(values).map_err(str::to_owned)?;
    if get(values, "frame_warp") == "on" && get(values, "frame_generator") == "xess"
        && get(values, "frame_generation") != "off"
        && !build.is_some_and(|caps| caps.backends.contains_key("frame_warp_xefg")) {
        return Err("Esta versão da Next ainda não combina Frame Warp com XeFG.".into());
    }'''),
('''        assert!(check(&build, &values).unwrap_err().contains("XeFG"));
        values.insert("frame_generator".into(), "dlss".into());''','''        assert!(check(&build, &values).unwrap_err().contains("DLSS"));
        values.insert("frame_generator".into(), "dlss".into());'''),
('''        values.insert("frame_warp".into(), "off".into());
        check(&build, &values).unwrap();
        for file''','''        values.insert("frame_generator".into(), "xess".into());
        values.insert("frame_generation".into(), "2x".into());
        values.insert("ray_reconstruction".into(), "on".into());
        values.insert("reflex".into(), "boost".into());
        assert!(check(&build, &values).unwrap_err().contains("XeFG"));
        build.backends.insert("frame_warp_xefg".into(), vec!["LARP_FRAME_WARP_WITH_FG=1".into()]);
        check(&build, &values).unwrap();
        for bad in ["3x", "4x"] {
            values.insert("frame_generation".into(), bad.into());
            assert!(check(&build, &values).is_err());
        }
        values.insert("frame_generation".into(), "2x".into());
        values.insert("frame_warp".into(), "off".into());
        check(&build, &values).unwrap();
        for file'''))
edit('app/src/ui/mod.rs',('''                    if self.frame_multiplier() != "off" && self.frame_generator_choice() != "dlss" {
                        self.set_notice(Err("Para usar Frame Warp, escolha DLSS-G ou desligue o XeFG.".into()));
                        return;
                    }
''',''),('''            if (key == "reflex" && value == "off")
                || (key == "frame_generation" && value != "off" && self.frame_generator_choice() != "dlss")
                || (key == "frame_generator" && value != "dlss" && self.frame_multiplier() != "off")
            {''','''            if key == "reflex" && value == "off" {'''))
edit('app/src/ui/screens/settings.rs',('''            assert_eq!(app.ini_draft_value("frame_warp"), "off");
            assert_eq!(app.frame_multiplier(), "2x");''','''            assert_eq!(app.ini_draft_value("frame_warp"), "on");
            assert_eq!(app.frame_multiplier(), "2x");
            app.set_ini_draft("frame_warp", "off".into());
            app.set_ini_draft("frame_warp", "on".into());
            assert_eq!(app.ini_draft_value("frame_warp"), "on");
            assert_eq!(app.ini_draft_value("ray_reconstruction"), "on");'''))
edit('app/src/core/settings_schema.rs',('Compatível com DLSS-G 2× a 4× em modo experimental. XeFG não aceita Frame Warp. Confira as avaliações NGX no F9.','Experimental com DLSS-G 2× a 4× ou XeFG 2×. Com XeFG, o XeLL controla a latência e o Reflex 2 corrige a câmera. Confira a atividade no F9.'))
edit('video-next.ps1',("""        if ($intel) { throw 'Para usar Frame Warp, escolha DLSS-G ou desligue o XeFG.' }
        if ($fg) {
            $envVideo.LARP_FRAME_GENERATOR = 'dlss'""","""        if ($fg) {
            if (!$intel) { $envVideo.LARP_FRAME_GENERATOR = 'dlss' }"""))
edit('gerar-capacidades.py',("""            if 'eval_succeeded' in rr and 'crate::rr::eval_succeeded' in dlss:""","""            if 'framewarp::record_with_view' in host and 'warped_tag' in intel and 'LARP_FRAME_WARP_WITH_FG' in fw:
                backends['frame_warp_xefg'] = ['LARP_FRAME_WARP_WITH_FG=1', 'LARP_FRAME_GENERATOR=xess', 'LARP_XESS_FG=2']
            if 'eval_succeeded' in rr and 'crate::rr::eval_succeeded' in dlss:"""))
for rel,b in pending.items():
 p=stage/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
print('OK',len(pending))
