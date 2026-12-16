from common import *
sub(g/'hags.rs','caps.Anonymous.Value }))\n','caps.Anonymous.Value }))\n}\n')
f=h/'settings.rs'
sub(f,'    /// The number this run writes, if any.', '''    fn remember_pool(&mut self, title: f64) {
        if self.def.key == "rt_local_shadows" && self.written().unwrap_or(title) == 0.0 {
            self.restart_for_pool = true;
            // A menu change queued before first apply is already saved.
            self.queued = None;
        }
    }

    /// The number this run writes, if any.''')
s=read(f)
save(f,s[:s.index('        if first && o.def.key == "rt_local_shadows"')]+'''        if first {
            o.remember_pool(was);
        }
'''+s[s.index('        match o.written() {',s.index('        if first && o.def.key == "rt_local_shadows"')):])
sub(f,'    #[test]\n    fn ray_reconstruction_changes_live','''    #[test]
    fn local_shadow_pool_uses_effective_boot_level_and_saves_a_restart() {
        let def = SETTINGS.iter().find(|s| s.key == "rt_local_shadows").unwrap();
        let path = std::env::temp_dir().join(format!("larp-local-shadow-{}.ini", std::process::id()));
        let low = parse(def, "low").unwrap();
        let medium = parse(def, "medium").unwrap();
        let mut opt = Opt { def, wanted: low, running: low, queued: Some(medium), title: Some(2.0), restart_for_pool: false, env: None };
        opt.remember_pool(2.0);
        assert!(matches!(opt.when(true), When::Start(_)));
        assert_eq!(opt.queued, None);
        let mut s = State {
            path: path.clone(), file: file::File::parse(""), opts: vec![opt],
            menu: menu::Menu::default(), manager: None, live: true, applied: true,
        };
        menu::change(&mut s, 0, medium);
        let opt = &s.opts[0];
        assert_eq!((opt.wanted, opt.running, opt.queued), (medium, low, None));
        let saved = std::fs::read_to_string(&path).unwrap();
        assert!(saved.contains("rt_local_shadows = medium"), "{saved}");
        std::fs::remove_file(path).unwrap();
        let mut reboot = Opt { def, wanted: medium, running: medium, queued: None, title: Some(0.0), restart_for_pool: false, env: None };
        reboot.remember_pool(0.0);
        assert_eq!(reboot.when(true), When::Now);
        assert_eq!(reboot.written(), Some(1.0));
    }

    #[test]
    fn ray_reconstruction_changes_live''')

