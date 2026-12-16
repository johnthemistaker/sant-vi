from pathlib import Path
gpu=Path('crates/larp-gpu/src')
changes={}
def edit(name,*pairs):
 path=gpu/name
 s=path.read_text(encoding='utf-8')
 for x,y in pairs:
  assert s.count(x)==1,(name,x[:70],s.count(x))
  s=s.replace(x,y)
 changes[path]=s
fw=(gpu/'framewarp.rs').read_text()
start=fw.index('pub(crate) fn record_warp(')
end=fw.index('    if !active() {',start)
sig=fw[start:end]
edit('framewarp.rs',('fn blocked() ->', '''fn fg_compatible(intel: bool, intel_paused: bool, generated: u32, dlss: bool, combine: bool) -> bool {
    if intel {
        return combine && !intel_paused && generated == 0;
    }
    generated == 0 || (combine && dlss)
}

fn blocked() ->'''),
('''    if crate::xefg::presents()
        || (crate::dlssfg::generated_each() != 0
            && !(WITH_FG.load(Ordering::Relaxed)
                && crate::dlssfg::running() == Some(crate::dlssfg::Generator::Dlss)))
''','''    if !fg_compatible(
        crate::xefg::presents(), crate::xefg::paused(), crate::dlssfg::generated_each(),
        crate::dlssfg::running() == Some(crate::dlssfg::Generator::Dlss),
        WITH_FG.load(Ordering::Relaxed),
    )
'''),
(sig,sig+'''    record_with_view(host, list, hudless_tex, hudless_state, out_size, color_fmt, inputs, fg_active)
        .map(|(output, _)| output)
}

/// The same prediction must drive the color and the view tagged for interpolation.
#[allow(clippy::too_many_arguments)]
'''+sig.replace('fn record_warp(', 'fn record_with_view(').replace('Option<ID3D12Resource>', 'Option<(ID3D12Resource, View)>')),
("    // Only Streamline's HUDless tag path can coordinate warp with DLSS FG.","    // Both FG paths must use the warped HUD-less texture for tags and presentation."),
('let target_view = orbit_view(&inputs.view, dyaw, dpitch, pred.radius);','''// XeFG consumes motion/depth from the real frame. Avoid inventing
    // extra parallax from an estimated third-person pivot.
    let radius = if crate::xefg::presents() { 0.0 } else { pred.radius };
    let target_view = orbit_view(&inputs.view, dyaw, dpitch, radius);'''),
('    Some(output)\n}\n\n#[cfg(test)]','''    Some((output, target_view))
}

#[test]
fn xefg_warp_requires_opt_in_and_a_single_healthy_generator() {
    assert!(fg_compatible(true, false, 0, false, true));
    assert!(!fg_compatible(true, false, 0, false, false));
    assert!(!fg_compatible(true, true, 0, false, true));
    assert!(!fg_compatible(true, false, 1, true, true));
    assert!(fg_compatible(false, false, 0, false, false));
    assert!(fg_compatible(false, false, 1, true, true));
    assert!(!fg_compatible(false, false, 1, false, true));
}

#[cfg(test)]'''))
edit('dlssfg.rs',('pub(crate) struct XefgInputs {','''pub(crate) struct XefgInputs {
    pub(crate) warp: Option<crate::framewarp::WarpFrameInputs>,'''),
('''    let camera = i
        .camera
        .as_ref()
        .and_then(|c| View::of(c, &i))
        .map(|v| (single(&v.from_world), single(&v.to_clip)));
    Some(XefgInputs {''','''    let view = i.camera.as_ref().and_then(|c| View::of(c, &i));
    let camera = view.map(|v| (single(&v.from_world), single(&v.to_clip)));
    let warp = view.filter(|_| !i.reset && crate::framewarp::with_fg_active()).map(|view| {
        crate::framewarp::WarpFrameInputs {
            depth: i.copies.depth.clone(),
            depth_size: i.render,
            depth_inverted: i.depth_inverted,
            reset: i.reset,
            view,
            consumed: i.consumed,
        }
    });
    Some(XefgInputs {
        warp,'''),
('fn single(m: &M4)', 'pub(crate) fn single(m: &M4)'))
edit('host.rs',('''            let direct_warped = if sl_warped.is_none() && !xefg && crate::framewarp::active() {''','''            // Consume SUBMITTED once. Both SDKs need this exact frame's inputs.
            let mut intel = if xefg { crate::dlssfg::take_for_xefg() } else { None };
            let direct_warped = if xefg {
                intel.as_mut().and_then(|input| {
                    let fw = input.warp.take()?;
                    let result = crate::framewarp::record_with_view(
                        self, list, texture, D3D12_RESOURCE_STATE_COPY_SOURCE, size, format, &fw, true,
                    );
                    // NGX can have recorded reads even if tagging subsequently fails.
                    copy.hold(Box::new(fw.depth));
                    let (output, camera) = result?;
                    input.camera = Some((crate::dlssfg::single(&camera.from_world),
                                         crate::dlssfg::single(&camera.to_clip)));
                    Some(output)
                })
            } else if sl_warped.is_none() && crate::framewarp::active() {'''),
('crate::xefg::tag(list, texture, D3D12_RESOURCE_STATE_COPY_SOURCE, [width, height])','crate::xefg::tag(list, copy_src, D3D12_RESOURCE_STATE_COPY_SOURCE, [width, height], intel, direct_warped.is_some())'))
edit('xefg.rs',('    enabled: bool,\n    latency_ok:', '    enabled: bool,\n    warped_tag: bool,\n    latency_ok:'),
('enabled: false, latency_ok: false,','enabled: false, warped_tag: false, latency_ok: false,'),
('''    size: [u32; 2],
) -> Option<[ID3D12Resource; 2]> {''','''    size: [u32; 2],
    input: Option<crate::dlssfg::XefgInputs>,
    warped: bool,
) -> Option<[ID3D12Resource; 2]> {'''),
('    let id = r.id;\n    sleep(api, r);','    r.warped_tag = false;\n    let id = r.id;\n    sleep(api, r);'),
('        let _ = crate::dlssfg::take_for_xefg();\n',''),
('    let Some(input) = crate::dlssfg::take_for_xefg() else {','    let Some(input) = input else {'),
('''    Some([input.depth, input.vectors])
}''','''    r.warped_tag = warped;
    Some([input.depth, input.vectors])
}'''),
('    r.meter.presented(shown);','''    if std::mem::take(&mut r.warped_tag) && shown > 1 {
        static WARP_PRESENTS: AtomicU64 = AtomicU64::new(0);
        let combined = WARP_PRESENTS.fetch_add(1, Relaxed) + 1;
        if combined.is_power_of_two() {
            tracing::info!(combined, shown, id=r.id, "XeFG + Reflex 2: warped frame tagged and interpolation confirmed");
        }
    }
    r.meter.presented(shown);'''))
for p,s in changes.items():p.write_bytes(s.encode())

