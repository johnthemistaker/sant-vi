    #[test]
    #[ignore="CPU: recorded chunk counts and synthetic COM reuse distances"]
    fn s32_pin_replay() {
        use super::{Front,Plain,held};
        use std::sync::atomic::{AtomicUsize,Ordering};
        #[repr(C)]
        struct Probe { object:Object, retired:*const AtomicUsize }
        impl Drop for Probe {
            fn drop(&mut self) {
                // SAFETY: retired outlives every Probe in the fixture.
                unsafe { (*self.retired).fetch_add(1,Ordering::SeqCst); }
            }
        }
        extern "system" fn release(this:This)->u32 {object::release_boxed::<Probe>(this)}
        static VTABLE: Table<8> = {
            let mut f=object::missing_table::<{object::PIPELINE},8>();
            f[2]=release as *const ();Table(f)
        };
        let data=std::fs::read_to_string(std::env::var_os("S32_CHUNKS").unwrap()).unwrap();
        let widths:Vec<usize>=data.lines().map(|row|row.parse().unwrap()).collect();
        assert!(widths.len()==8192 && widths.iter().all(|&n|n<=2048));
        let retired=AtomicUsize::new(0);
        let ptrs: Vec<This>=(0..128).map(|_|{
            let p:This=Box::into_raw(Box::new(Probe{object:Object::new(&VTABLE),retired:&retired})).cast_const().cast();
            object::add_ref(p);p
        }).collect();
        for mode in [1,4,16,128] {
            for rep in 0..10 {
                for on in [rep%2==0,rep%2!=0] {
                    let mut front=Front::default();
                    let mut pins=0;
                    let mut calls=0;
                    let t=std::time::Instant::now();
                    for batch in widths.chunks(6) {
                        front.begin(0,std::ptr::null());
                        front.pin_cache=on;
                        let rec=front.recording.as_ref().unwrap().clone();
                        held(&rec.inner).scheduled=true;
                        for &width in batch {
                            for i in 0..width.div_ceil(6) {
                                front.retain(ptrs[(rep*5+i%mode)%ptrs.len()]);
                                calls+=1;
                            }
                            front.put(Plain::TOPOLOGY as u64,&[4]);
                            front.hand_over();
                        }
                        pins+=held(&rec.inner).refs.len();
                        front.leave();
                    }
                    let ns=t.elapsed().as_nanos();
                    assert_eq!(retired.load(Ordering::SeqCst),0);
                    println!("S32_PIN {mode} {rep} {on} {ns} {pins} {calls}");
                }
            }
        }
        for p in ptrs {assert_eq!(release(p),0);}
        assert_eq!(retired.load(Ordering::SeqCst),128);
    }

