use windows::core::{Interface,HRESULT};
use windows::Win32::Graphics::{Dxgi::{*,Common::*},Direct3D12::*,Direct3D::D3D_FEATURE_LEVEL_11_0};
use std::ffi::c_void;
include!("ffi.rs");
const MB:u64=1048576;
fn main(){
 let block:u64=std::env::args().nth(1).unwrap().parse().unwrap();
 unsafe {
 let adapter=CreateDXGIFactory1::<IDXGIFactory4>().unwrap().EnumWarpAdapter::<IDXGIAdapter>().unwrap();
 let mut dev:Option<ID3D12Device>=None;
 D3D12CreateDevice(&adapter,D3D_FEATURE_LEVEL_11_0,&mut dev).unwrap();
 let dev=dev.unwrap();let mut heaps=std::ptr::null_mut();
 larp_d3d12ma_create(dev.as_raw(),adapter.as_raw(),block*MB,0,&mut heaps).unwrap();
 let bytes=||{let(mut all,mut live)=(0,0);larp_d3d12ma_bytes(heaps,&mut all,&mut live);(all,live)};
 let alloc=|w:u32|{
 let d=D3D12_RESOURCE_DESC{Dimension:D3D12_RESOURCE_DIMENSION_TEXTURE2D,Width:u64::from(w),Height:w,DepthOrArraySize:1,MipLevels:1,Format:DXGI_FORMAT_R8G8B8A8_UNORM,SampleDesc:DXGI_SAMPLE_DESC{Count:1,Quality:0},..Default::default()};
 let(mut ptr,mut size,mut how,mut saved)=(std::ptr::null_mut(),0,0,0);
 larp_d3d12ma_texture(heaps,dev.as_raw(),&d,D3D12_RESOURCE_STATE_COMMON.0,0,&mut ptr,&mut size,&mut how,&mut saved).unwrap();
 (ID3D12Resource::from_raw(ptr),size)};
 let dims=[64,128,256,512,768,1024,1280];
 let mut state=std::env::args().nth(2).unwrap().parse::<u32>().unwrap();
 let mut rand=||{state=state.wrapping_mul(1664525).wrapping_add(1013904223);state>>8};
 let mut live:Vec<(ID3D12Resource,u64,u32)>=Vec::new();
 let mut slack=vec![];let mut peak=0;let mut moved=0;
 for step in 0..120 {
  live.retain(|(_,_,expiry)|*expiry>step);
  for _ in 0..320 {
   let j=match rand()%100 {0..=30=>0,31..=53=>1,54..=69=>2,70..=82=>3,83..=91=>4,92..=97=>5,_=>6};
   let (res,size)=alloc(dims[j]);
   live.push((res,size,step+1+rand()%12));
  }
  if block==32 && bytes().0-bytes().1>=96*MB {
   let(mut sparse,mut count,mut free)=([0u64;64],0,0);
   larp_d3d12ma_sparse(heaps,500,sparse.as_mut_ptr(),64,&mut count,&mut free);
   if count>0 && free>0 {
    let source=sparse[step as usize%count as usize];
    let mut ids=Vec::new();let mut total=0;let mut occupied=0;
    for (i,(x,b,_)) in live.iter().enumerate(){
     let(mut h,mut taken,mut size)=(0,0,0);
     larp_d3d12ma_where(heaps,x.as_raw(),&mut h,&mut taken,&mut size);
     if h==source {ids.push(i);total+=*b;occupied=taken;}
    }
    if occupied>0 && occupied==total && total<=8*MB && ids.len()<=24 {
     ids.sort_by_key(|i|std::cmp::Reverse(live[*i].1));
     let mut replacements=Vec::new();
     let before=bytes();
     for &i in &ids {
      let(mut ptr,mut size)=(std::ptr::null_mut(),0);
      if larp_d3d12ma_relocate(heaps,dev.as_raw(),live[i].0.as_raw(),D3D12_RESOURCE_STATE_COPY_DEST.0,&mut ptr,&mut size).is_err(){break;}
      assert_eq!(size,live[i].1);
      replacements.push((i,ID3D12Resource::from_raw(ptr)));
     }
     if replacements.len()==ids.len(){
      for (i,y) in replacements {live[i].0=y;}
      println!("evacuated {step} {} {total} {}",ids.len(),before.0-bytes().0);
     }else{drop(replacements);}
     assert_eq!(bytes().1,before.1);assert!(bytes().0<=before.0);
    }
   }
  }
  let (all,taken)=bytes();assert_eq!(taken,live.iter().map(|i|i.1).sum::<u64>());
  println!("sample {step} {all} {taken}");
  peak=std::cmp::max(peak,all);slack.push(all-taken);
 }
 drop(live);assert_eq!(bytes().1,0);
 // A second phase tests complete sparse heap reservation. No GPU queues:
 // these resources contain no game data and are never displayed.
 let mut batches=std::collections::BTreeMap::<u64,Vec<_>>::new();
 for _ in 0..(block/2*4) {
  let (x,b)=alloc(512);assert_eq!(b,MB);
  let(mut h,mut taken,mut size)=(0,0,0);
  larp_d3d12ma_where(heaps,x.as_raw(),&mut h,&mut taken,&mut size);
  batches.entry(h).or_default().push(x);
 }
 let mut bins=batches.into_values().collect::<Vec<_>>();
 assert_eq!(bins.len(),4);
 for (i,b) in bins.iter_mut().enumerate(){b.truncate(if i==0{3}else{block as usize/2-3});}
 let before=bytes();let mut dest=Vec::new();
 for x in &bins[0] {
  let(mut ptr,mut size)=(std::ptr::null_mut(),0);
  if larp_d3d12ma_relocate(heaps,dev.as_raw(),x.as_raw(),D3D12_RESOURCE_STATE_COPY_DEST.0,&mut ptr,&mut size).is_ok(){
   assert_eq!(size,MB);dest.push(ID3D12Resource::from_raw(ptr));
  }else{break;}
 }
 if dest.len()==bins[0].len(){moved=dest.len();bins[0].clear();}else{dest.clear();}
 assert_eq!(bytes().1,before.1);assert!(bytes().0<=before.0);
 drop(dest);drop(bins);assert_eq!(bytes().1,0);
 slack.sort();println!("WARP block={block} peak={} medianSlack={} p95Slack={} reserved={moved} liveEnd=0",peak/MB,slack[60]/MB,slack[113]/MB);
 }
}


