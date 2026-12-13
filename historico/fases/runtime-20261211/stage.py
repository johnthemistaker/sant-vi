from pathlib import Path
base=Path('src/crates/larp-gpu/src')
f=base/'host/table_page.rs'
s=f.read_text(encoding='utf8')
a=s.index('pub(crate) fn enabled');b=s.index('#[inline]',a)
s=s[:a]+'''#[derive(Clone,Copy,PartialEq,Eq)]
enum Mode { Direct, Paged, Staged }

fn mode() -> Mode {
    static MODE: OnceLock<Mode> = OnceLock::new();
    *MODE.get_or_init(|| {
        let mode=match std::env::var("LARP_TABLE_PAGES").as_deref() {
            Ok("1")=>Mode::Paged,
            Ok("staged")=>Mode::Staged,
            _=>return Mode::Direct,
        };
        tracing::info!(staged=mode==Mode::Staged,"Sant-VI: list-local descriptor pages");
        mode
    })
}
pub(crate) fn enabled()->bool{mode()!=Mode::Direct}
pub(super) fn staged()->bool{mode()==Mode::Staged}

/// A CPU mirror only for the exclusive bytes reserved for descriptor
/// tables. Never used for root constants, readbacks, or copies the GPU
/// writes. Each allocation has a stable address through prepare_close.
/// Retain at most 8 KiB while idle, use at most 64 KiB per active list.
#[derive(Default)]
pub(crate) struct Writes {
    slots: Vec<Write>,
    used: usize,
}
struct Write {
    data: Box<[u32;256]>,
    destination: usize,
    bytes: usize,
}

impl Writes {
    // SAFETY: destination is a disjoint reserved subrange of this recording's
    // scratch, writable through flush. Each returned pointer is used during
    // recording only, never after close, reset, or list abandonment.
    pub(crate) unsafe fn reserve(&mut self, destination:usize, bytes:u64)->usize{
        if self.used >= 64 || bytes>1024 {return destination;}
        if self.used==self.slots.len() {
            self.slots.push(Write{data:Box::new([0;256]),destination,bytes:0});
        }
        let slot=&mut self.slots[self.used];
        self.used+=1;
        slot.destination=destination;
        slot.bytes=bytes as usize;
        slot.data.as_mut_ptr() as usize
    }

    // SAFETY: the caller owns a finished recording, before it can be sent.
    // A private page includes any padding and tail. No later allocation
    // (including GPU copies) can name that tail in this recording.
    pub(crate) unsafe fn flush(&mut self) {
        for s in &self.slots[..self.used] {
            unsafe{ std::ptr::copy_nonoverlapping(s.data.as_ptr().cast::<u8>(),s.destination as *mut u8,s.bytes); }
        }
        self.reset();
    }
    pub(crate) fn reset(&mut self) {
        self.used=0;
        self.slots.truncate(8);
    }
}

'''+s[b:]
s+='''
#[test]
fn stage_tail_reset_and_capacity(){
    let mut w=Writes::default();let mut data=vec![11u32;65*256];
    for i in 0..65 {
        let addr=unsafe{data.as_mut_ptr().add(i*256)} as usize;
        let dst=unsafe{w.reserve(addr,16)};
        assert_eq!(dst==addr,i==64);
        unsafe{(dst as *mut u32).write(i as u32+1);}
    }
    assert_eq!(data[0],11);
    unsafe{w.flush();}
    for i in 0..65 { assert_eq!(data[i*256],i as u32+1);assert_eq!(data[i*256+4],11); }
    assert_eq!(w.slots.len(),8);
    let dst=unsafe{w.reserve(data.as_mut_ptr() as usize,16)};
    unsafe{ (dst as *mut u32).write(555); }
    w.reset();
    unsafe{w.flush();}
    assert_eq!(data[0],1);
}
'''
f.write_bytes(s.encode())
f=base/'host.rs';s=f.read_text(encoding='utf8')
s=s.replace('struct Scratch {\n    chunks:', 'struct Scratch {\n    table_writes: table_page::Writes,\n    chunks:')
s=s.replace('    fn prepare_close(&self) {\n        crate::query::close(self);','''    fn prepare_close(&self) {
        if self.has_dirty(DIRTY_SCRATCH) && table_page::staged() {
            // SAFETY: all table recording has finished, the list still owns the
            // chunks, and even a deferred native close passes here before parking.
            let mut s=self.scratch.lock().unwrap_or_else(|e| e.into_inner());
            unsafe{ s.table_writes.flush(); }
        }
        crate::query::close(self);''')
s=s.replace('            (scratch.current, scratch.used) = (0, 0);','            scratch.table_writes.reset();\n            (scratch.current, scratch.used) = (0, 0);')
s=s.replace('''        Some((place, gpu + at, (data + at as usize) as *mut u8, granted))''','''        let mut address = data + at as usize;
        if paged && len<=128 && table_page::staged() {
            // SAFETY: the entire grant came from this chunk, solely for these tables.
            address=unsafe{ s.table_writes.reserve(address,granted) };
        }
        Some((place, gpu + at, address as *mut u8, granted))''')
assert s.count('table_writes')==4
f.write_bytes(s.encode())

