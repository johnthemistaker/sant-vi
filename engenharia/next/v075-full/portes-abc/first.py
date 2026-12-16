from common import *
f=g/'respriority.rs'
for a,b in [(192,198),(183,183),(174,176),(132,133),(69,76)]:
 sub(f,lines(f,a,b),'        Ok(()) => {}\n' if a==174 else '')
sub(f,'AtomicBool, AtomicU64, Ordering','AtomicBool, Ordering')
f=g/'xefg.rs'
for a,b in [(834,834),(817,817),(225,226)]:sub(f,lines(f,a,b),'')
sub(g/'hudless.rs','fn parse_off(', '#[cfg(test)]\nfn parse_off(')
sub(h/'settings/menu/view.rs','Escolha os ícones de teclado, Xbox ou PlayStation. No modo automático, o jogo exibe teclas de PC com bindings.ini.', 'Em Automático, os ícones acompanham o último dispositivo usado. Reinicie para aplicar a escolha de estilo.')
f=h/'modules/gameinput/sdl.rs'
sub(f,'/// The source: SDL', '''impl Shared {
    // Both operations take the locks in the same order. A writer racing
    // disconnect either loses its request here or sees the vacant slot.
    fn disconnect(&self, slot: usize) {
        let mut pads = lock(&self.pads);
        pads[slot] = None;
        lock(&self.rumble)[slot] = None;
    }

    fn request(&self, slot: usize, request: Motors) {
        let pads = lock(&self.pads);
        if pads[slot].is_some() {
            lock(&self.rumble)[slot] = Some(request);
        }
    }
}

/// The source: SDL''')
sub(f,'lock(&shared.rumble)[slot] = Some(request)','shared.request(slot, request)')
sub(f,'lock(&self.shared.pads)[slot] = None;', 'self.shared.disconnect(slot);')
sub(f,'    #[test]\n    fn explicit_native', '''    #[test]
    fn rapid_replacement_does_not_inherit_rumble() {
        let shared = Shared { pads: Mutex::new([None; PADS]), rumble: Mutex::new([None; PADS]) };
        let pad = Snapshot { id: 7, state: Default::default(), down: 0, changes: 0, is_playstation: true };
        lock(&shared.pads)[0] = Some(pad);
        lock(&shared.pads)[1] = Some(Snapshot { id: 8, ..pad });
        shared.request(0, Motors(11));
        shared.request(1, Motors(22));
        shared.disconnect(0);
        shared.request(0, Motors(33));
        lock(&shared.pads)[0] = Some(Snapshot { id: 9, ..pad });
        let asked = std::mem::take(&mut *lock(&shared.rumble));
        assert!(asked[0].is_none());
        assert_eq!(asked[1].unwrap().0, 22);
        shared.request(0, Motors(44));
        assert_eq!(lock(&shared.rumble)[0].unwrap().0, 44);
    }

    #[test]
    fn explicit_native''')
f=h/'settings.rs'
sub(f,'    title: Option<f64>,','''    title: Option<f64>,
    // A Low boot only provisions one local RT shadow slot.
    restart_for_pool: bool,''')
sub(f,'            title: None,\n            env: if','            title: None,\n            restart_for_pool: false,\n            env: if')
sub(f,'queued: None, title: None, env: None','queued: None, title: None, restart_for_pool: false, env: None',2)
sub(h/'settings/menu/fov.rs','                title: None,','                title: None,\n                restart_for_pool: false,')
sub(f,'        match self.def.when {','''        if self.restart_for_pool {
            return When::Start("o pool de sombras locais foi iniciado em Baixo");
        }
        match self.def.when {''')
sub(f,'        match o.written() {\n            None => {\n                if first','''        if first && o.def.key == "rt_local_shadows" {
            o.restart_for_pool = o.written().unwrap_or(was) == 0.0;
            if o.restart_for_pool {
                // A menu change queued before the first apply is already saved.
                o.queued = None;
            }
        }
        match o.written() {
            None => {
                if first''')
f=app/'heap_events.rs'
guard=lines(d/'apps/darner/src/heap_events.rs',1171,1193)
guard=guard[guard.index('/// Rebuilds'):]
guard=guard.split('/// In place')[0]
sub(f,'/// In place of ' + chr(96)+'gpupool_record48_rebuild_q', guard+'\n/// In place of '+chr(96)+'gpupool_record48_rebuild_q')
sub(f,'''    if !heapfeed::on() {
        return original(set);
    }
    let Some((t, image))''','''    let Some((t, image))''')
sub(f,'''    let writes = set != 0 && unsafe { load::<i64>(set + r.rebuild_at) } < 0;
    let result = original(set);
    if writes {''','''    let word = if set == 0 { 0 } else { unsafe { load::<u64>(set + r.rebuild_at) } };
    let writes = (word as i64) < 0;
    // The allocator returns null on exhaustion. Leave the dirty bit set
    // for a later rebuild and keep the previous index (a different mask).
    // SAFETY: the known build's pool global, as below.
    if writes && unsafe { record_pool_empty(image + r.pool) } {
        let n = RECORDS_KEPT.fetch_add(1, Ordering::Relaxed) + 1;
        if n.is_power_of_two() {
            tracing::warn!(deferred = n, "48-byte record pool exhausted, keeping previous record");
        }
        return word & r.index_mask;
    }
    let result = original(set);
    if writes && heapfeed::on() {''')
sub(f,'mod tests {\n','''mod tests {
    #[test]
    fn record_pool_exhaustion_checks_only_the_free_head() {
        let mut descriptor = [0u64; 4];
        let ptr = descriptor.as_ptr() as usize;
        let global = std::ptr::addr_of!(ptr) as usize;
        for (head, empty) in [(0, false), (0x1fffe, false), (0x1ffff, true), (0x20000, false), (u64::MAX, true)] {
            descriptor[3] = head;
            // SAFETY: both the pointer and the descriptor live through the read.
            assert_eq!(unsafe { super::record_pool_empty(global) }, empty);
        }
    }

''')

