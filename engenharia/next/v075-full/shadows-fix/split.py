from pathlib import Path
import hashlib
f=Path('apps/larp/src/subrender.rs')
s=f.read_text()
patch=Path(__file__).with_name('3186.diff').read_text().splitlines(keepends=True)
adds=[x[1:] for x in patch if x.startswith('+') and not x.startswith('+++')]
assert len(adds)==73
s=s.replace('const P11_TARGET_CHECKS: [ByteCheck; 4] = [\n',adds[0].replace('; 6]', '; 7]')+''.join(adds[1:16]))
s=s.replace('        bind_gi_cbv();\n    }\n    base + 0x0125_90B2','        bind_gi_cbv();\n'+''.join(adds[16:19])+'    }\n    base + 0x0125_90B2')
s=s.replace('/// Replicates `0x4addf0`',''.join(adds[19:])+'/// Replicates `0x4addf0`')
blob=hashlib.sha1(f'blob {len(s.encode())}\0'.encode()+s.encode()).hexdigest()
print(blob)
assert blob=='10865759f20dfbfa457e7a0f2021b75a604833a5'
s=s.replace('''        let mut range = [0u8; 8];
        range[..4].copy_from_slice(&*((view + 0x12) as *const [u8; 4]));
        range[4..6].copy_from_slice(&*((view + 0x16) as *const [u8; 2]));''','''        // The native tracker receives an aligned stack slot with a zero tail.
        let mut range = 0u64;
        std::ptr::copy_nonoverlapping((view + 0x12) as *const u8, (&raw mut range).cast::<u8>(), 6);''').replace('track(gctx, 1, tex, range.as_ptr(), 0x105);','track(gctx, 1, tex, (&raw const range).cast(), 0x105);')
i=s.index('/// Replaces `0x43c42ac')
s=s[:i]+'''/// Once A/A2 has left the queue, Full still makes C wait for B. Keep B
/// at the head or give a hoistable B the priority C would have received.
/// The caller has already given the first producer (A/A2) precedence.
#[inline]
fn full_b_predecessor(sync: ThreeWaySync, head: usize, best: usize, b: usize, c: usize, b_pick: Option<usize>) -> Option<usize> {
    if sync != ThreeWaySync::Full || (head != c && best != c) {
        return None;
    }
    if head == b { Some(0) } else { b_pick }
}

'''+s[i:]
s=s.replace('        let mut best_is_consumer = false;', '        let mut b_pick = None;\n        let mut best_phase = 0;')
s=s.replace('''                    prod_pick = Some((j, w));
                }''','''                    prod_pick = Some((j, w));
                } else if favor_producer && sync_mode == ThreeWaySync::Full && phase == b {
                    b_pick = Some(j);
                }''')
s=s.replace('best_is_consumer = favor_producer && is_consumer(phase);','best_phase = phase;')
s=s.replace('        let mut prioritize_producer = false;', '''        let best_is_consumer = favor_producer && is_consumer(best_phase);
        let mut prioritize_producer = false;''')
s=s.replace('''        }
        let should_hoist = best_j > 0''','''        } else if favor_producer
            && let Some(j) = full_b_predecessor(sync_mode, if head_ready { head_phase } else { 0 }, best_phase, b, c, b_pick)
        {
            if j == 0 {
                return res;
            }
            // As for A/A2, inherit a waiting consumer's weight against unrelated work.
            best_j = j;
            prioritize_producer = head_ready && head_phase == c;
        }
        let should_hoist = best_j > 0''')
i=s.index('    #[test]\n    fn read_light_a2_dil')
s=s[:i]+'''    #[test]
    fn dynamic_pop_full_keeps_b_before_c_after_a2_was_popped() {
        let (b, c, other) = (22, 27, 93);
        // C wins the weight comparison, but cannot pass a ready B at the head.
        assert_eq!(full_b_predecessor(ThreeWaySync::Full, b, c, b, c, None), Some(0));
        assert_eq!(full_b_predecessor(ThreeWaySync::Full, other, c, b, c, Some(2)), Some(2));
        assert_eq!(full_b_predecessor(ThreeWaySync::Full, c, other, b, c, Some(3)), Some(3));
        assert_eq!(full_b_predecessor(ThreeWaySync::Full, other, c, b, c, None), None);
        assert_eq!(full_b_predecessor(ThreeWaySync::Full, b, other, b, c, None), None);
        assert_eq!(full_b_predecessor(ThreeWaySync::Past46, b, c, b, c, None), None);
    }

'''+s[i:]
assert s.count('full_b_predecessor(')==8
f.write_bytes(s.encode())
