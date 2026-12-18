from port import *
b=gpu/'barriers.rs'
s=show('HEAD',b)
up=show('7e112941',b)
s=s.replace('// D3D12_BARRIER_ACCESS bits.', 'const SYNC_CLEAR_UAV: u32 = 0x8000;\n// D3D12_BARRIER_ACCESS bits.\nconst ACCESS_CONSTANT_BUFFER: u32 = 0x2;')
s=s.replace('fn record(list7:',lines(up,1413,1543).replace('(`HostList::card_constants_at` /\n/// `HostList::card_srv_padded`).','(`HostList::card_constants_at`).')+'\nfn record(list7:')
s=s.replace('mod copy_source_layout_tests {','mod copy_source_layout_tests {\n'+lines(up,3370,3422))
write(b,s)
h=gpu/'host.rs'
s=show('HEAD',h)
s=s[:s.index('/// Order every shadow read')]+s[s.index('// Lists share their scratch chunks:'):]
i=s.index('        // Read as a constant buffer',s.index('    pub(crate) fn card_constants_at('))
j=s.index('            c.readable = true;',i)
s=s[:i]+'''        self.note_gpu_work();
        crate::barriers::card_copy_before(self, Some(&shadow.buffer), &buffer, was_readable);
        // SAFETY: open list, live buffers and both ranges checked above.
        unsafe { self.list.CopyBufferRegion(&buffer, at, &shadow.buffer, offset, len) };
        crate::barriers::card_copy_after(self, Some(&shadow.buffer), &buffer);
        {
'''+s[j:]
i=s.index('    #[test]\n    fn padded_reread_orders_an_intervening_gpu_write_even_on_the_same_slab()')
j=s.index('\n    }',i)+6
s=s[:i]+s[j:]
write(h,s)
d=gpu/'descriptor.rs'
s=show('HEAD',d)
up=show('4d323f03',d)
s=s.replace('/// The first `N` words of the record at `handle`',lines(up,1345,1349)+'\n/// The first `N` words of the record at `handle`')
i=s.index('    use std::sync::atomic::Ordering;',s.index('pub(crate) fn read_record<const N: usize>'))
j=s.index('/// The first `N` words at `handle`',i)
s=s[:i]+'''    read_striped(handle, || read_words::<N>(handle))
}

#[inline]
fn read_striped<const N: usize>(handle: u64, mut read: impl FnMut() -> [u32; N]) -> [u32; N] {
'''+s[i:j].replace('let words = read_words::<N>(handle);','let words = read();').replace('spins >= 32','spins >= READ_RECORD_SPINS').replace('        std::hint::spin_loop();','''        if spins == READ_RECORD_YIELD {
            std::thread::yield_now();
        } else {
            std::hint::spin_loop();
        }''')+s[j:]
a=up.index('    #[test]\n    fn read_record_spin_budget_yields')
s=s.replace('mod placed_view_tests {','mod placed_view_tests {\n'+up[a:up.index('\n    }',a)+6]+'\n')
write(d,s)
