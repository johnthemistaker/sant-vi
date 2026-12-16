use super::*;
use crate::dxbc::{Container, FourCC, u32_at};
use crate::emit::{
    bitcode::{Attr, Cast},
    container::SigElement,
    lower::TEST_HOST_WAVE32,
    shader::Shader,
    validator::Validator,
};

struct Host(Option<bool>);
impl Host {
    fn wave32(on: bool) -> Self {
        Self(TEST_HOST_WAVE32.replace(Some(on)))
    }
}
impl Drop for Host {
    fn drop(&mut self) {
        TEST_HOST_WAVE32.set(self.0);
    }
}

fn mesh(threads: u32, x_id: bool, early: bool) -> Shader {
    mesh_program(threads, x_id, early, false)
}

fn mesh_program(threads: u32, x_id: bool, early: bool, with_cbv: bool) -> Shader {
    let mut s = Shader::new(false);
    s.threads = Some([threads, 1, 1]);
    s.mesh = Some(Mesh {
        max_vertices: threads,
        max_primitives: threads,
        topology: 2,
    });
    s.outputs.push(SigElement {
        name: "SV_Position".into(),
        index: 0,
        kind: 3,
        comp: 9,
        interp: 0,
        row: Some(0),
        col: 0,
        cols: 4,
        usage: 15,
        half: false,
    });
    s.prims.push(SigElement {
        name: "MESH_DATA".into(),
        index: 0,
        kind: 0,
        comp: 5,
        interp: 1,
        row: Some(0),
        col: 0,
        cols: 1,
        usage: 1,
        half: false,
    });
    let (e, void, int) = (s.entry, s.t.void, s.t.i32);
    let n = s.m.i32(threads);
    let z = s.m.i32(0);
    let z8 = s.m.i8(0);
    s.op(e, "setMeshOutputCounts", Attr::NoUnwind, void, 168, &[n, n]);
    let id = |s: &mut Shader, b| {
        if x_id {
            s.op(b, "threadIdInGroup.i32", Attr::ReadNone, int, 95, &[z])
        } else {
            s.op(
                b,
                "flattenedThreadIdInGroup.i32",
                Attr::ReadNone,
                int,
                96,
                &[],
            )
        }
    };
    let tid = id(&mut s, e);
    s.op(e, "emitIndices", Attr::NoUnwind, void, 169, &[tid, z, z, z]);
    let change = s.m.new_block();
    let join = s.m.new_block();
    let one = s.m.i32(1);
    let bit = s.m.bin(e, Bin::And, tid, one);
    let odd = s.m.cmp(e, pred::NE, bit, z);
    s.m.terminate(e, Term::CondBr(odd, change, join));
    let second = id(&mut s, change);
    let mask = if with_cbv {
        // A read uniform across every pass and a live group ID. They must
        // stay in the entry even though the use is behind a branch.
        let handle = s.root_cbv_handle(1);
        let row = s.op(
            e,
            "cbufferLoadLegacy.i32",
            Attr::ReadOnly,
            s.t.cbuf_ret,
            59,
            &[handle, z],
        );
        let bits = s.m.extract(e, row, 0);
        let group = s.op(e, "groupId.i32", Attr::ReadNone, int, 94, &[z]);
        s.m.bin(e, Bin::Xor, bits, group)
    } else {
        s.m.i32(0x8000_0011)
    };
    let other = s.m.bin(change, Bin::Xor, second, mask);
    s.m.terminate(change, Term::Br(join));
    let value = s.m.phi(join, int);
    s.m.set_phi(value, vec![(tid, e), (other, change)]);
    let bits = s.m.i32(0x3f80_0000);
    let pos = s.m.bin(join, Bin::Or, value, bits);
    let pos = s.m.cast(join, Cast::Bitcast, pos, s.t.f32);
    for col in 0..4 {
        let col = s.m.i8(col);
        s.op(
            join,
            "storeVertexOutput.f32",
            Attr::NoUnwind,
            void,
            171,
            &[z, z, col, pos, tid],
        );
    }
    s.op(
        join,
        "storePrimitiveOutput.i32",
        Attr::NoUnwind,
        void,
        172,
        &[z, z, z8, value, tid],
    );
    let last = if early {
        let ret = s.m.new_block();
        let last = s.m.new_block();
        s.m.terminate(join, Term::CondBr(odd, ret, last));
        s.m.terminate(ret, Term::Ret);
        last
    } else {
        join
    };
    s.op(
        last,
        "emitIndices",
        Attr::NoUnwind,
        void,
        169,
        &[tid, tid, z, one],
    );
    s.m.terminate(last, Term::Ret);
    s
}

// A minimal exact interpreter for these fixtures. Preserve every output operand
// as bits, including all columns and duplicate writes, in execution order.
// Unknown instructions and missing phi edges are hard failures.
fn trace(m: &Module, lane: u32) -> Vec<Vec<u32>> {
    let mut values = vec![None; m.insts.len()];
    let get = |v, values: &[Option<u32>]| match v {
        V::Inst(i) => values[i as usize].expect("use before definition"),
        _ => m.int_value(v).expect("integer constant") as u32,
    };
    let mut out = vec![];
    let (mut prev, mut b) = (usize::MAX, 0);
    for _ in 0..256 {
        let block = &m.blocks[b];
        let incoming: Vec<_> = block
            .phis
            .iter()
            .map(|&p| {
                let Op::Phi(edges) = &m.insts[p as usize].op else {
                    unreachable!()
                };
                let &(v, _) = edges
                    .iter()
                    .find(|(_, from)| *from == prev)
                    .expect("phi edge");
                (p, get(v, &values))
            })
            .collect();
        for (p, v) in incoming {
            values[p as usize] = Some(v);
        }
        for &i in &block.body {
            let read = |v| get(v, &values);
            let x = match &m.insts[i as usize].op {
                Op::Bin(op, a, b) => {
                    let (a, b) = (read(*a), read(*b));
                    match op {
                        Bin::Add => a.wrapping_add(b),
                        Bin::Shl => a << b,
                        Bin::And => a & b,
                        Bin::Or => a | b,
                        Bin::Xor => a ^ b,
                        _ => panic!("{op:?}"),
                    }
                }
                Op::Select(c, yes, no) => read(if read(*c) != 0 { *yes } else { *no }),
                Op::Cmp(pred::EQ, a, b) => u32::from(read(*a) == read(*b)),
                Op::Cmp(pred::NE, a, b) => u32::from(read(*a) != read(*b)),
                Op::Cmp(pred::IULT, a, b) => u32::from(read(*a) < read(*b)),
                Op::Cast(Cast::Bitcast, v) => read(*v),
                Op::Call(_, args) => match read(args[0]) {
                    95 | 96 => lane,
                    168 | 169 | 171 | 172 => {
                        out.push(args.iter().copied().map(read).collect());
                        continue;
                    }
                    code => panic!("unexpected call {code}"),
                },
                op => panic!("{op:?}"),
            };
            values[i as usize] = Some(x);
        }
        prev = b;
        b = match block.term.unwrap() {
            Term::Br(to) => to,
            Term::CondBr(c, yes, no) => {
                if get(c, &values) != 0 {
                    yes
                } else {
                    no
                }
            }
            Term::Ret => return out,
        };
    }
    panic!("lane {lane} did not return")
}

#[test]
fn all_writes_match_each_logical_lane_bit_for_bit() {
    let _host = Host::wave32(true);
    for n in [64, 96, 128] {
        for x in [false, true] {
            for early in [false, true] {
                let control = mesh(n, x, early);
                let original: Vec<_> = (0..n).map(|i| trace(&control.m, i)).collect();
                for clean in [false, true] {
                    let mut s = mesh(n, x, early);
                    if clean {
                        s.m.optimise(opt::MODULE);
                    }
                    assert!(s.try_fold_mesh_wave32());
                    assert_eq!(s.threads, Some([32, 1, 1]));
                    assert!(!s.try_fold_mesh_wave32());
                    for lane in 0..32 {
                        let mut expected = vec![vec![168, n, n]];
                        for i in (lane..n).step_by(32) {
                            let writes = &original[i as usize];
                            assert_eq!(writes[0], [168, n, n]);
                            expected.extend_from_slice(&writes[1..]);
                        }
                        assert_eq!(
                            trace(&s.m, lane),
                            expected,
                            "n={n} lane={lane} x={x} early={early} clean={clean}"
                        );
                    }
                }
            }
        }
    }
}

fn refused(mut s: Shader) {
    let before = s.m.write();
    let threads = s.threads;
    assert!(!s.try_fold_mesh_wave32());
    assert_eq!(s.threads, threads);
    assert_eq!(s.m.write(), before);
}

#[test]
fn ineligible_groups_and_calls_leave_the_program_intact() {
    let _host = Host::wave32(false);
    let fixture = || mesh(128, false, false);
    refused(fixture());
    let _wave = Host::wave32(true);
    for shape in [[32, 1, 1], [63, 1, 1], [160, 1, 1], [64, 2, 1], [64, 1, 2]] {
        let mut s = fixture();
        s.threads = Some(shape);
        refused(s);
    }
    for change in [
        (|s: &mut Shader| s.mesh = None) as fn(&mut Shader),
        |s| s.mesh.as_mut().unwrap().topology = 1,
        |s| s.lds_dwords = 4,
        |s| {
            s.m.global("lds", s.t.i32, 3);
        },
        |s| s.wave_size = Some(64),
        |s| s.ordered_views = true,
        |s| {
            let z = s.m.i32(0);
            s.op(
                0,
                "setMeshOutputCounts",
                Attr::NoUnwind,
                s.t.void,
                168,
                &[z, z],
            );
        },
        |s| {
            s.m.blocks[0].body.remove(0);
        },
        |s| {
            let zero = s.m.i32(0);
            s.op(
                0,
                "threadIdInGroup.i32",
                Attr::ReadNone,
                s.t.i32,
                95,
                &[zero],
            );
        },
        |s| {
            let tid = V::Inst(s.m.blocks[0].body[1]);
            let nonuniform = s.m.bool(false);
            s.op(
                0,
                "createHandleFromHeap",
                Attr::ReadNone,
                s.t.handle,
                218,
                &[tid, nonuniform, nonuniform],
            );
        },
        |s| {
            let id = s.m.blocks[0].body[1];
            let Op::Call(_, args) = &mut s.m.insts[0].op else {
                unreachable!()
            };
            args[1] = V::Inst(id);
            s.m.blocks[0].body.swap(0, 1);
        },
        |s| {
            let undef = s.m.undef(s.t.i32);
            let Op::Call(_, args) = &mut s.m.insts[0].op else {
                unreachable!()
            };
            args[2] = undef;
        },
    ] {
        let mut s = fixture();
        change(&mut s);
        refused(s);
    }
    for (name, code) in [
        ("waveReadLaneFirst.i32", 118),
        ("waveGetLaneIndex", 111),
        ("quadReadLaneAt.i32", 122),
        ("barrier", 80),
        ("atomicBinOp.i32", 78),
        ("discard", 82),
        ("rawBufferStore.i32", 140),
        ("allocateRayQuery", 178),
        ("threadId.i32", 93),
        ("threadIdInGroup.i32", 95),
        ("sample.f32", 60),
        ("unary.f32", 83),
        ("unknown", 999),
    ] {
        let mut s = fixture();
        let one = s.m.i32(1);
        s.op(1, name, Attr::ReadNone, s.t.i32, code, &[one]);
        refused(s);
    }
}

#[test]
fn uniform_setup_is_lifted_but_lane_dependent_handles_stay_in_the_loop() {
    let _host = Host::wave32(true);
    let mut s = mesh(128, false, false);
    let cbv = s.root_cbv_handle(1);
    let zero = s.m.i32(0);
    let row = s.op(
        0,
        "cbufferLoadLegacy.i32",
        Attr::ReadOnly,
        s.t.cbuf_ret,
        59,
        &[cbv, zero],
    );
    let index = s.m.extract(0, row, 0);
    let tid = V::Inst(s.m.blocks[0].body[1]);
    let no = s.m.bool(false);
    let yes = s.m.bool(true);
    let group = s.op(
        0,
        "createHandleFromHeap",
        Attr::ReadNone,
        s.t.handle,
        218,
        &[index, no, no],
    );
    let local = s.op(
        0,
        "createHandleFromHeap",
        Attr::ReadNone,
        s.t.handle,
        218,
        &[tid, no, yes],
    );
    assert!(s.try_fold_mesh_wave32());
    let lifted = |v| s.m.blocks[0].body.iter().any(|&i| V::Inst(i) == v);
    assert!(lifted(cbv) && lifted(row) && lifted(index) && lifted(group));
    assert!(!lifted(local));
    assert!(
        s.m.blocks
            .iter()
            .skip(1)
            .any(|b| b.body.iter().any(|&i| V::Inst(i) == local))
    );
}

fn check_psv(dxil: &[u8], threads: u32, max: u32) {
    let c = Container::parse(dxil).unwrap();
    let p = c.part(FourCC::PSV0).unwrap().data;
    assert_eq!(u32_at(p, 40).unwrap(), threads);
    assert_eq!(u32_at(p, 44).unwrap(), 1);
    assert_eq!(u32_at(p, 48).unwrap(), 1);
    assert_eq!(u32_at(p, 16).unwrap(), max | (max << 16));
    assert_eq!(p[31], 2);
}

fn cases(mut visit: impl FnMut(String, Vec<u8>)) {
    for n in [64, 96, 128] {
        for (kind, x, cbv) in [
            ("flat", false, false),
            ("x-early", true, false),
            ("cbv", false, true),
        ] {
            for wave32 in [false, true] {
                let _host = Host::wave32(wave32);
                let bytes = mesh_program(n, x, x, cbv).finish();
                let folded = wave32 && crate::emit::shader_opt() & opt::FOLD != 0;
                check_psv(&bytes, if folded { 32 } else { n }, n);
                let mode = if folded { "folded" } else { "control" };
                visit(format!("mesh-{n}-{kind}-{mode}"), bytes);
            }
        }
    }
}

#[test]
fn emitted_mesh_group_size_and_output_limits() {
    cases(|_, _| {});
}

/// Requires the Windows SDK or LARP_DXIL. Set SANT_MESH_DXIL_DIR to also
/// retain the original, unsigned containers for independent validation.
#[test]
#[ignore = "requires the official dxil.dll validator and the FOLD pass"]
fn mesh_wave32_dxil_validator() {
    assert_ne!(crate::emit::shader_opt() & opt::FOLD, 0);
    let mut validator =
        Validator::load(Validator::default_path().as_deref()).expect("load dxil.dll");
    cases(|name, mut bytes| {
        if let Some(dir) = std::env::var_os("SANT_MESH_DXIL_DIR") {
            std::fs::create_dir_all(&dir).unwrap();
            std::fs::write(
                std::path::Path::new(&dir).join(format!("{name}.dxil")),
                &bytes,
            )
            .unwrap();
        }
        validator
            .validate(&mut bytes)
            .unwrap_or_else(|e| panic!("{name}: {e}"));
    });
}

// Native pipeline case from larp/5449. Carry a real position signature so
// the mbcnt result is live all the way through the GFX10 -> DXIL pipeline.
#[test]
fn gfx10_lane_numbering_through_mesh_emission() {
    use crate::native::{HwStage, MeshIo, NativeProgram, StageIo};
    use crate::{io, ir, resource, structure};
    let sig = crate::emit::container::signature(&mesh(128, false, false).outputs, false);
    let blob = crate::emit::container::build(&[(b"OSG1", &sig)]);
    let c = Container::parse(&blob).unwrap();
    for wave64 in [false, true] {
        // v_mbcnt_lo_u32_b32 v0, -1, 0; optionally v_mbcnt_hi_u32_b32 v0, -1, v0.
        let mut words = vec![0xD765_0000u32, 193 | 128 << 9];
        if wave64 {
            words.extend([0xD766_0000, 193 | 256 << 9]);
        }
        let exp = |target: u32, en: u32| [0xF800_0000 | 1 << 11 | target << 4 | en, 0];
        words.extend(exp(12, 15));
        words.extend(exp(20, 1));
        words.push(0xBF81_0000);
        let native = NativeProgram {
            stage: HwStage::Ms,
            wave64,
            vgprs: 8,
            layout: vec![],
            used: vec![],
            io: StageIo::Ms(MeshIo {
                outputs: vec![],
                clip_cntl: 0,
                threads: 128,
                max_vertices: 128,
                max_primitives: 128,
                topology: 2,
                lds_bytes: 0,
            }),
            code: words.iter().flat_map(|w| w.to_le_bytes()).collect(),
        };
        let p = ir::build(&native.code, native.wave64, native.vgprs).unwrap();
        let st = structure::structure(&p).unwrap();
        let res = resource::track(&p, &native.layout, native.stage, Some(&st)).unwrap();
        let io = io::raise(&p, &native).unwrap();
        for wave32 in [true, false] {
            let _host = Host::wave32(wave32);
            let shader = crate::emit::emit(&c, &native, &p, &st, &io, &res).unwrap();
            // Report and verify modes insert a UAV write, which forbids folding.
            let folded = wave32
                && !crate::emit::mesh_exact().counts()
                && crate::emit::shader_opt() & opt::FOLD != 0;
            check_psv(&shader.dxil, if folded { 32 } else { 128 }, 128);
        }
    }
}
