//! Hardware-only validation. No swap chain, title, launcher, input or NVAPI settings.
//! Inspired by Clancy 1.8.1's two-depth test. Exercise Sant's actual NGX path
//! and add a separate stationary HUD marker after the warp.
use super::*;
use windows::Win32::Foundation::{CloseHandle, WAIT_OBJECT_0};
use windows::Win32::Graphics::{Direct3D::D3D_FEATURE_LEVEL_12_0, Dxgi::*};
use windows::Win32::System::Threading::{CreateEventW, WaitForSingleObject};

fn location(
    r: &ID3D12Resource,
    layout: Option<(u32, u32, DXGI_FORMAT)>,
) -> D3D12_TEXTURE_COPY_LOCATION {
    // SAFETY: borrowed only for the copy, resources live through the fence.
    let mut x = D3D12_TEXTURE_COPY_LOCATION {
        pResource: unsafe { std::mem::transmute_copy(r) },
        ..Default::default()
    };
    if let Some((w, h, fmt)) = layout {
        x.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        x.Anonymous.PlacedFootprint = D3D12_PLACED_SUBRESOURCE_FOOTPRINT {
            Offset: 0,
            Footprint: D3D12_SUBRESOURCE_FOOTPRINT {
                Format: fmt,
                Width: w,
                Height: h,
                Depth: 1,
                RowPitch: (4 * w).next_multiple_of(256),
            },
        };
    }
    x
}
#[test]
#[ignore = "isolated real NGX + D3D12 on NVIDIA, requires pinned local DLL"]
fn hardware() {
    // SAFETY: owned D3D12 resources are retained until command completion.
    unsafe {
        let factory: IDXGIFactory6 = CreateDXGIFactory2(DXGI_CREATE_FACTORY_FLAGS(0)).unwrap();
        let adapter: IDXGIAdapter1 = factory
            .EnumAdapterByGpuPreference(0, DXGI_GPU_PREFERENCE_HIGH_PERFORMANCE)
            .unwrap();
        let desc = adapter.GetDesc1().unwrap();
        assert_eq!(desc.VendorId, 0x10de);
        println!(
            "GPU {}",
            String::from_utf16_lossy(&desc.Description).trim_end_matches(char::from(0))
        );
        let mut device: Option<ID3D12Device> = None;
        D3D12CreateDevice(&adapter, D3D_FEATURE_LEVEL_12_0, &mut device).unwrap();
        let d = device.unwrap();
        println!("NGX {:?}", crate::dlss::prepare_device(&d).unwrap());
        let cap = gate::capability().expect("no verified local library or NGX feedback");
        println!("CAP {cap:?}");
        assert_eq!(cap.check(), Phase::Requested);
        let q: ID3D12CommandQueue = d
            .CreateCommandQueue(&D3D12_COMMAND_QUEUE_DESC {
                Type: D3D12_COMMAND_LIST_TYPE_DIRECT,
                ..Default::default()
            })
            .unwrap();
        let fence: ID3D12Fence = d.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
        let event = CreateEventW(None, false, false, None).unwrap();
        let tex = |w: u32, h: u32, fmt, flags, init| {
            let mut r: Option<ID3D12Resource> = None;
            d.CreateCommittedResource(
                &D3D12_HEAP_PROPERTIES {
                    Type: D3D12_HEAP_TYPE_DEFAULT,
                    ..Default::default()
                },
                D3D12_HEAP_FLAG_NONE,
                &D3D12_RESOURCE_DESC {
                    Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE2D,
                    Width: w.into(),
                    Height: h,
                    DepthOrArraySize: 1,
                    MipLevels: 1,
                    Format: fmt,
                    SampleDesc: DXGI_SAMPLE_DESC {
                        Count: 1,
                        Quality: 0,
                    },
                    Flags: flags,
                    ..Default::default()
                },
                init,
                None,
                &mut r,
            )
            .unwrap();
            r.unwrap()
        };
        let buffer = |n: usize, read: bool| {
            let mut r: Option<ID3D12Resource> = None;
            d.CreateCommittedResource(
                &D3D12_HEAP_PROPERTIES {
                    Type: if read {
                        D3D12_HEAP_TYPE_READBACK
                    } else {
                        D3D12_HEAP_TYPE_UPLOAD
                    },
                    ..Default::default()
                },
                D3D12_HEAP_FLAG_NONE,
                &D3D12_RESOURCE_DESC {
                    Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
                    Width: n as u64,
                    Height: 1,
                    DepthOrArraySize: 1,
                    MipLevels: 1,
                    Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
                    SampleDesc: DXGI_SAMPLE_DESC {
                        Count: 1,
                        Quality: 0,
                    },
                    ..Default::default()
                },
                if read {
                    D3D12_RESOURCE_STATE_COPY_DEST
                } else {
                    D3D12_RESOURCE_STATE_GENERIC_READ
                },
                None,
                &mut r,
            )
            .unwrap();
            r.unwrap()
        };
        let fmt = DXGI_FORMAT_R8G8B8A8_UNORM;
        for (id, (w, h, yaw)) in [
            (512u32, 256u32, 1.5f64),
            (1920, 1080, -1.5),
            (1920, 1080, 0.75),
            (768, 384, -1.5),
            (512, 256, 1.5),
        ]
        .into_iter()
        .enumerate()
        {
            let allocator: ID3D12CommandAllocator = d
                .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
                .unwrap();
            let list: ID3D12GraphicsCommandList = d
                .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &allocator, None)
                .unwrap();
            let n = w as usize * h as usize;
            let upload = |width: u32, height: u32, format, depth: bool| {
                let r = tex(
                    width,
                    height,
                    format,
                    D3D12_RESOURCE_FLAG_NONE,
                    D3D12_RESOURCE_STATE_COPY_DEST,
                );
                let pitch = (width as usize).next_multiple_of(64);
                let b = buffer(4 * pitch * height as usize, false);
                let mut ptr = std::ptr::null_mut();
                b.Map(0, None, Some(&mut ptr)).unwrap();
                let data =
                    std::slice::from_raw_parts_mut(ptr.cast::<u32>(), pitch * height as usize);
                for (y, row) in data.chunks_exact_mut(pitch).enumerate() {
                    for (x, v) in row.iter_mut().enumerate() {
                        *v = if depth {
                            if y < height as usize / 2 {
                                0.05f32.to_bits()
                            } else {
                                0.5f32.to_bits()
                            }
                        } else if x.abs_diff(w as usize / 2) < 4 {
                            0xffffffff
                        } else {
                            0xff000000
                        };
                    }
                }
                b.Unmap(0, None);
                list.CopyTextureRegion(
                    &location(&r, None),
                    0,
                    0,
                    0,
                    &location(&b, Some((width, height, format))),
                    None,
                );
                list.ResourceBarrier(&[transition(
                    &r,
                    D3D12_RESOURCE_STATE_COPY_DEST,
                    D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                )]);
                (r, b)
            };
            let (scene, _up) = upload(w, h, fmt, false);
            let (dw, dh) = (w * 2 / 3, h * 2 / 3);
            let (depth, _dep) = upload(dw, dh, DXGI_FORMAT_R32_FLOAT, true);
            let output = tex(
                w,
                h,
                fmt,
                D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
                D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
            );
            let back = tex(
                w,
                h,
                fmt,
                D3D12_RESOURCE_FLAG_NONE,
                D3D12_RESOURCE_STATE_COPY_DEST,
            );
            let mut feature = NgxLatewarpState::new().expect("ABI/allocate failed");
            let mut v = super::tests::test_view([0.; 3], 0., 0.);
            v.aspect = w as f32 / h as f32;
            v.to_clip[0][0] = v.to_clip[1][1] / f64::from(v.aspect);
            let dst = orbit_view(&v, yaw.to_radians(), 0., 0.);
            assert!(
                feature.evaluate(
                    &list,
                    &scene,
                    &depth,
                    &output,
                    [w, h],
                    [dw, dh],
                    true,
                    [0., 0.],
                    &dst,
                    &v
                ),
                "evaluation failed"
            );
            list.ResourceBarrier(&[transition(
                &output,
                D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
            )]);
            list.CopyResource(&back, &output);
            let hud = buffer(256, false);
            let mut ptr = std::ptr::null_mut();
            hud.Map(0, None, Some(&mut ptr)).unwrap();
            ptr.cast::<u32>().write(0xff0000ff);
            hud.Unmap(0, None);
            list.CopyTextureRegion(
                &location(&back, None),
                68,
                24,
                0,
                &location(&hud, Some((1, 1, fmt))),
                None,
            );
            list.ResourceBarrier(&[transition(
                &back,
                D3D12_RESOURCE_STATE_COPY_DEST,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
            )]);
            let read = buffer(n * 4, true);
            list.CopyTextureRegion(
                &location(&read, Some((w, h, fmt))),
                0,
                0,
                0,
                &location(&back, None),
                None,
            );
            list.Close().unwrap();
            q.ExecuteCommandLists(&[Some(list.cast().unwrap())]);
            let value = id as u64 + 1;
            q.Signal(&fence, value).unwrap();
            fence.SetEventOnCompletion(value, event).unwrap();
            assert_eq!(WaitForSingleObject(event, 15000), WAIT_OBJECT_0);
            d.GetDeviceRemovedReason().unwrap();
            let mut ptr = std::ptr::null_mut();
            read.Map(0, None, Some(&mut ptr)).unwrap();
            let data = std::slice::from_raw_parts(ptr.cast::<u32>(), n);
            let center = |y: usize| {
                let xs: Vec<_> = (0..w as usize)
                    .filter(|&x| data[y * w as usize + x] & 0xff00 > 0x8000)
                    .collect();
                assert!(!xs.is_empty() && xs.len() <= 12);
                xs.iter().sum::<usize>() as f64 / xs.len() as f64
            };
            let far = center(h as usize / 4);
            let near = center(3 * h as usize / 4);
            let mark = data[24 * w as usize + 68];
            read.Unmap(0, None);
            println!(
                "ROT {w}x{h} yaw={yaw} x={} far={far} near={near} hud={mark:x} fence={value}",
                w / 2
            );
            assert!((far - near).abs() <= 1.);
            assert!((w as f64 / 2. - near) * yaw > 1.);
            assert_eq!(mark, 0xff0000ff);
            let loaded = loaded_module().expect("NGX did not expose the Latewarp module");
            println!("MODULE {}", loaded.display());
            assert_eq!(
                loaded.canonicalize().unwrap(),
                latewarp_dll_path().unwrap().canonicalize().unwrap()
            );
        }
        CloseHandle(event).unwrap();
    }
}
