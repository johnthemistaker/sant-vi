//! Isolated D3D12 regression for the presenter shared by ordinary and XeFG frames.
use super::transition_present_buffer;
use windows::Win32::Graphics::{
    Direct3D::D3D_FEATURE_LEVEL_11_0,
    Direct3D12::*,
    Dxgi::{Common::*, CreateDXGIFactory1, IDXGIAdapter, IDXGIFactory4},
};
use windows::core::Interface;

#[test]
#[ignore = "creates a D3D12 device; run separately, WARP by default"]
fn planes_then_overlay_close() {
    // SAFETY: all D3D objects stay live until Close. No queue, swap chain or game is started.
    unsafe {
        let mut layer: Option<ID3D12Debug> = None;
        let debug = D3D12GetDebugInterface(&mut layer).is_ok() && layer.is_some();
        if let Some(layer) = &layer {
            layer.EnableDebugLayer();
        }
        let factory = CreateDXGIFactory1::<IDXGIFactory4>().unwrap();
        let adapter = if std::env::var("SANT_TEST_NVIDIA").as_deref() == Ok("1") {
            (0..16)
                .filter_map(|i| factory.EnumAdapters1(i).ok())
                .find(|a| a.GetDesc1().is_ok_and(|d| d.VendorId == 0x10de))
                .expect("NVIDIA adapter")
                .cast::<IDXGIAdapter>()
                .unwrap()
        } else {
            factory.EnumWarpAdapter::<IDXGIAdapter>().unwrap()
        };
        let name = String::from_utf16_lossy(&adapter.GetDesc().unwrap().Description);
        println!("Adapter {} debug={debug}", name.trim_end_matches('\0'));
        let mut device: Option<ID3D12Device> = None;
        D3D12CreateDevice(&adapter, D3D_FEATURE_LEVEL_11_0, &mut device).unwrap();
        let device = device.unwrap();
        let messages = debug.then(|| device.cast::<ID3D12InfoQueue>().unwrap());
        let heap = D3D12_HEAP_PROPERTIES {
            Type: D3D12_HEAP_TYPE_DEFAULT,
            ..Default::default()
        };
        let desc = D3D12_RESOURCE_DESC {
            Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE2D,
            Width: 64,
            Height: 64,
            DepthOrArraySize: 1,
            MipLevels: 1,
            Format: DXGI_FORMAT_R8G8B8A8_UNORM,
            SampleDesc: DXGI_SAMPLE_DESC {
                Count: 1,
                Quality: 0,
            },
            Flags: D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET,
            ..Default::default()
        };
        let mut resource: Option<ID3D12Resource> = None;
        device
            .CreateCommittedResource(
                &heap,
                D3D12_HEAP_FLAG_NONE,
                &desc,
                D3D12_RESOURCE_STATE_COPY_DEST,
                None,
                &mut resource,
            )
            .unwrap();
        let back = resource.unwrap();
        let rt = D3D12_RESOURCE_STATE_RENDER_TARGET;
        let src = D3D12_RESOURCE_STATE_COPY_SOURCE;
        let present = D3D12_RESOURCE_STATE_PRESENT;
        for (path, states, expected) in [
            (
                "planes + overlay",
                vec![rt, rt, present],
                vec![true, false, true],
            ),
            (
                "planes + capture + overlay",
                vec![rt, src, rt, present],
                vec![true; 4],
            ),
            ("overlay alone", vec![rt, present], vec![true; 2]),
            ("copy only", vec![present], vec![true]),
        ] {
            let alloc: ID3D12CommandAllocator = device
                .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
                .unwrap();
            let list: ID3D12GraphicsCommandList = device
                .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &alloc, None)
                .unwrap();
            let mut state = D3D12_RESOURCE_STATE_COPY_DEST;
            let emitted: Vec<_> = states
                .into_iter()
                .map(|next| transition_present_buffer(&list, &back, &mut state, next))
                .collect();
            let closed = list.Close();
            println!("{path}: emitted={emitted:?} Close={closed:?}");
            assert_eq!(state, present);
            assert_eq!(emitted, expected);
            closed.unwrap();
        }
        if let Some(q) = messages {
            for i in 0..q.GetNumStoredMessages() {
                let mut size = 0;
                q.GetMessage(i, None, &mut size).unwrap();
                let mut buf = vec![0u64; size.div_ceil(8)];
                let message = buf.as_mut_ptr().cast::<D3D12_MESSAGE>();
                q.GetMessage(i, Some(message), &mut size).unwrap();
                assert!(
                    (*message).Severity.0 > D3D12_MESSAGE_SEVERITY_ERROR.0,
                    "D3D12 error {:?}",
                    (*message).ID
                );
            }
        }
    }
}
