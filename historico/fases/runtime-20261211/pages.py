from pathlib import Path
p=Path('src/crates/larp-gpu/src')
f=p/'host.rs'
s=f.read_text()
s=s.replace('self.scratch_at(len, false, 256).map(|(_, gpu, data)|','self.scratch_at(len, false, 256, false).map(|(_, gpu, data, _)|')
s=s.replace('let (place, gpu, data) = self.scratch_at(len, true, 256)?;', 'let (place, gpu, data, _) = self.scratch_at(len, true, 256, false)?;')
s=s.replace('pub(crate) fn scratch_words(&self, words: usize)', 'pub(crate) fn scratch_words(&self, words: usize, paged: bool)')
s=s.replace('let (place, gpu, data) = self.scratch_at(words as u64 * 4, true, 16)?;', 'let (place, _, data, granted) = self.scratch_at(words as u64 * 4, true, 16, paged)?;')
s=s.replace('Some((buffer, offset, gpu, data))\n    }\n\n    /// [\x60Self::scratch\x60]; with','Some((buffer, offset, granted, data))\n    }\n\n    /// [\x60Self::scratch\x60]; with')
s=s.replace('fn scratch_at(&self, len: u64, place: bool, align: u64)', 'fn scratch_at(&self, len: u64, place: bool, align: u64, paged: bool)')
s=s.replace('u64)>, u64, *mut u8)> {\n        // SAFETY: a buffer the list holds','u64)>, u64, *mut u8, u64)> {\n        // SAFETY: a buffer the list holds')
s=s.replace('return Some((place, gpu, data));','return Some((place, gpu, data, len));')
s=s.replace('''        s.used = at + len;
        let place = place.then(|| (lent(&s.chunks[s.current].0.buffer), at));
        Some((place, gpu + at, (data + at as usize) as *mut u8))''','''        // Reserve only after choosing a chunk that fits the actual request. Never
        // advance to a larger chunk just to satisfy the speculative tail.
        let granted = table_page::grant(len, s.chunks[s.current].1 - at, paged);
        s.used = at + granted;
        let place = place.then(|| (lent(&s.chunks[s.current].0.buffer), at));
        Some((place, gpu + at, (data + at as usize) as *mut u8, granted))''')
assert '(buffer, offset, granted, data)' in s
s+='\npub(crate) mod table_page;\n'
f.write_bytes(s.encode())
f=p/'draw.rs';s=f.read_text()
s=s.replace('    last_list_view: (usize, usize, u32),','    last_list_view: (usize, usize, u32),\n    table_page: crate::host::table_page::Page,')
s=s.replace('    pub(crate) fn tables_done(&mut self) {','    pub(crate) fn tables_done(&mut self) {\n        self.table_page = Default::default();')
s=s.replace('            last_list_view,\n','            last_list_view,\n            table_page,\n')
s=s.replace('        *last_list_view = (0, 0, 0);','        *last_list_view = (0, 0, 0);\n        *table_page = Default::default();')
s=s.replace('        self.part += 1;', '        self.part += 1;\n        self.table_page = Default::default();')
s=s.replace('''        let Some((buffer, offset, _, to)) = list.scratch_words(n) else {''','''        let paged = crate::host::table_page::enabled();
        let id = list.id();
        if paged && let Some(place) = self.table_page.take(id, heap_key, n) {
            return Some(place);
        }
        let Some((buffer, offset, granted, to)) = list.scratch_words(n, paged) else {''')
s=s.replace('''        Some((chunk, offset, to.cast()))
    }''','''        // Publish the unused tail only after a view exists. The page stores
        // no COM borrow. The HostList owns the mapping up to its next id.
        if paged {
            self.table_page.remember(id, heap_key, chunk, offset, to as usize, n, granted);
        }
        Some((chunk, offset, to.cast()))
    }''')
assert s.count('table_page')>=8
f.write_bytes(s.encode())

