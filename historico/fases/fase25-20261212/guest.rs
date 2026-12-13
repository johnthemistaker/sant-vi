
/// Synthetic guest interfaces only, without loading a title. Keep the original
/// vtable of every front. Compare 19- and 32-list submissions and their
/// completion, including a common destination written repeatedly in order.
#[test]
#[ignore = "isolated deferred fronts on D3D12"]
fn deferred_front_order() {
    let host = host().unwrap();
    assert!(super::thin::on() && late());
    assert!(!crate::submitahead::enabled());
    let consumer = queue(DIRECT);
    let execute: extern "system" fn(This, u32, *const This) = unsafe { transmute(consumer.slot(10)) };
    for rep in 0..12u32 {
        for n in [2u32, 19, 32] {
            // No CPU reads until after relay completion. These test buffers
            // outlive the queue even in a panic or a failed assertion.
            let storage = Box::leak(vec![0u32; (n as usize)*98+1].into_boxed_slice()).as_mut_ptr();
            let begin = Instant::now();
            let mut owned = Vec::new();
            for i in 0..n {
                let mut alloc=null();
                assert_eq!(create_allocator(null(), DIRECT, &ALLOCATOR_IIDS[0], &mut alloc),S_OK);
                let allocator=GuestObject(alloc);
                let mut result=null();
                assert_eq!(new_list(DIRECT,allocator.0,null(),&LIST_IIDS[0],&mut result),S_OK);
                let front=GuestObject(result);
                let slot=if crate::device::newer(){71}else{69};
                let put: extern "system" fn(This,u64,u32,u32,u32)=unsafe{transmute(front.slot(slot))};
                let end:extern "system" fn(This)->windows::core::HRESULT=unsafe{transmute(front.slot(9))};
                for j in 0..97 {
                    let index=(i*98+j) as usize;
                    put(result,unsafe{storage.add(index)} as u64,(rep+1)*10000+index as u32,0,0);
                }
                put(result,unsafe{storage.add((n*98) as usize)} as u64, i+1,0,0);
                assert_eq!(end(result),S_OK);
                owned.push((front,allocator));
            }
            let lists:Vec<_>=owned.iter().map(|(l,_)|l.0).collect();
            let record_us=begin.elapsed().as_micros();
            let before=queue_state(host,GRAPHICS).signalled;
            execute(consumer.0,n,lists.as_ptr());
            let returned_us=begin.elapsed().as_micros();
            crate::host::settle_for_fence();
            let total_us=begin.elapsed().as_micros();
            assert!(queue_state(host,GRAPHICS).signalled>before);
            for i in 0..n {
                for j in 0..97 {
                    let index=(i*98+j) as usize;
                    assert_eq!(unsafe{*storage.add(index)},(rep+1)*10000+index as u32);
                }
            }
            assert_eq!(unsafe{*storage.add((n*98) as usize)}, n);
            println!("GUEST n={n} rep={rep} record_us={record_us} returned_us={returned_us} total_us={total_us} writes={}",n*98);
        }
    }
}
