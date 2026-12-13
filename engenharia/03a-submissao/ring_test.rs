//! Compile the actual app observer against a mocked loader. Never map a title.
extern crate self as larp_gpu;
extern crate self as larp_loader;
extern crate self as tracing;
use std::sync::{Mutex,atomic::{AtomicU64,Ordering}};
#[macro_export] macro_rules! warn { ($($t:tt)*) => {{}} }
pub mod callhook {
    pub struct Regs {pub ret:u64}
    pub type Before=unsafe extern "C" fn(*mut Regs);
    pub fn is_call_to(_: &[u8],_:usize,_:usize)->bool {true}
    pub unsafe fn redirect_call(site:usize,_:usize,cb:Before)->Result<(),()>{
        super::HOOKS.lock().unwrap().push((site,cb));Ok(())
    }
}
static HOOKS:Mutex<Vec<(usize,callhook::Before)>>=Mutex::new(Vec::new());
static EVENTS:Mutex<Vec<(&str,[u64;6])>>=Mutex::new(Vec::new());
pub mod probe {
    use super::*;
    pub fn id()->u64 {static ID:AtomicU64=AtomicU64::new(1); ID.fetch_add(1,Ordering::Relaxed)}
    pub fn now()->u64{1}
    pub fn on()->bool{true}
    pub fn parent()->u64{7}
    pub fn take(_:u64){}
    pub fn event(k:&'static str,_:u64,fields:[u64;6]){EVENTS.lock().unwrap().push((k,fields));}
}
#[path="src/apps/larp/src/submission.rs"] mod submission;
#[test]
fn wrap_generation_and_bad_cursor(){
    let mut image=vec![0u64;0x7600000/8];
    let base=image.as_mut_ptr() as usize;
    submission::install("wrong",base);
    assert!(HOOKS.lock().unwrap().is_empty());
    submission::install("b99f876b74d4a77f03af5f878223b27bd647b5c35a79d5decd9f716504239e93",base);
    let hooks=HOOKS.lock().unwrap();
    assert_eq!(hooks.len(),6);
    let fire=|rva| unsafe {(hooks.iter().find(|h|h.0==base+rva).unwrap().1)(std::ptr::null_mut())};
    for n in 0..288u64 {
        let slot=(n%96) as usize;
        let offset=(0x75df2a8+72*slot)/8;
        image[offset]=101;
        image[offset+2]=777;
        image[offset+3]=(n<<32)|256;
        image[offset+4]=32;
        image[offset+6]=444;
        image[offset+8]=500+n;
        image[0x75e0dc0/8]=slot as u64;
        image[0x75e0dc8/8]=1;
        fire(0x1f64fe);
        image[0x75e0dc0/8]|=(slot as u64)<<32;
        image[0x75e0dc8/8]=0;
        fire(0x2482021);
        let mut events=EVENTS.lock().unwrap();
        let from=events.len().saturating_sub(4);
        let rows=events.split_off(from);
        assert_eq!(rows[0],("s_post",[n+1,slot as u64,1,101,7,32]));
        assert_eq!(rows[1],("s_range",[n+1,n,256,444,500+n,777]));
        assert_eq!(rows[2],("s_take",[n+1,slot as u64,0,101,7,32]));
        assert_eq!(rows[3],("s_read",rows[1].1));
    }
    image[0x75e0dc0/8]=96;
    fire(0x1f64fe);
    assert_eq!(EVENTS.lock().unwrap().last().unwrap().0,"s_invalid");
}
