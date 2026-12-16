from common import *
f=g/'descriptor/host.rs'
sub(f,'''        assert_eq!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));
        crate::resource::release_paging_test_texture(resource);''','''        assert_eq!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));

        // An unchanged record remade while paging must keep its existing
        // backing, without advertising it as the completed new publication.
        let again = crate::residency::delay_for_test(&host().unwrap().device, &copy.texture);
        host_heap.remake(0, handle, By::Drain);
        assert_eq!(host_heap.made_ready[0].load(Ordering::Acquire), 0);
        assert_eq!(host_heap.made.lock(0).get(), REMADE_AWAY);
        assert_eq!(*host_heap.kept[0].lock().unwrap(), Some(copy.texture.clone()));
        unsafe { again.Signal(1) }.unwrap();
        retry_paging_slots();
        assert_eq!(host_heap.made_ready[0].load(Ordering::Acquire), u64::from(record[2]) << 32 | u64::from(record[1]));
        assert_eq!(PAGING_COUNT.load(Ordering::Acquire), 0);
        crate::resource::release_paging_test_texture(resource);''')
f=g/'residency.rs'
sub(f,'use std::sync::{Mutex, OnceLock};','use std::sync::{Mutex, OnceLock};\nuse std::time::{Duration, Instant};')
sub(f,'use windows::core::Interface;\nuse std::time::{Duration, Instant};','use windows::core::Interface;')
sub(f,'// Bounded waits and independent publication fences adapted from LMB #120.\n// Reuse','// Reuse')
sub(f,'static PAGING_BACKOFF:', '// Bounded waits and independent publication fences adapted from LMB #120.\nstatic PAGING_BACKOFF:')

