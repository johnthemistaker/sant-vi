//! Adapted from larp/5449 (5a5ba445, 4e4d2072). A group of N independent
//! threads runs as 32 threads, each executing the original CFG N/32 times.
//! The bijection (pass, lane) -> pass * 32 + lane preserves every logical
//! thread, its output indices and the order of its writes (including culls).
//! No assumption about hardware wave formation or reconvergence is needed.

use super::{Bin, Module, Op, Term, Ty, V, for_each_operand, map_operands, opt, pred, successors};
use crate::emit::shader::Mesh;

#[cfg(test)]
mod tests;

impl Module {
    /// Inspect the entire reachable program before changing any table. Mesh
    /// shaders in this emitter have no writable memory other than outputs
    /// once stores, atomics, LDS and stateful calls have been ruled out.
    pub(crate) fn fold_mesh_wave32(&mut self, passes: u32, i32t: Ty, mesh: Mesh) -> bool {
        if !(2..=4).contains(&passes)
            || self.blocks.is_empty()
            || !self.blocks[0].phis.is_empty()
            || self
                .globals
                .iter()
                .any(|g| g.init.is_none() || g.space != 0)
        {
            return false;
        }
        let reached = self.reached();
        let effects = self.effects();
        let mut counts = None;
        let mut lane = None;
        let mut uniform_indices = Vec::new();
        let mut tids = vec![false; self.insts.len()];
        let mut returns = false;
        for (b, block) in self.blocks.iter().enumerate().filter(|(b, _)| reached[*b]) {
            if block.term.is_none() || successors(block.term).contains(&0) {
                return false;
            }
            returns |= matches!(block.term, Some(Term::Ret));
            for &i in &block.body {
                let op = &self.insts[i as usize].op;
                let (f, args) = match op {
                    Op::Call(f, args) => (*f as usize, args),
                    Op::Store(..) | Op::AtomicRmw(..) | Op::CmpXchg(..) => return false,
                    _ => continue,
                };
                let Some(name) = self.funcs[f].name.strip_prefix("dx.op.") else {
                    return false;
                };
                let Some(code) = args.first().and_then(|&v| self.int_value(v)) else {
                    return false;
                };
                match (code, name.split('.').next().unwrap()) {
                    (168, "setMeshOutputCounts") => {
                        if b != 0 || counts.is_some() || args.len() != 3 {
                            return false;
                        }
                        for (&arg, max) in args[1..]
                            .iter()
                            .zip([mesh.max_vertices, mesh.max_primitives])
                        {
                            if !self
                                .int_value(arg)
                                .is_some_and(|n| (0..=i64::from(max)).contains(&n))
                            {
                                return false;
                            }
                        }
                        counts = Some(i);
                    }
                    (169, "emitIndices")
                    | (171, "storeVertexOutput")
                    | (172, "storePrimitiveOutput") => {}
                    (95, "threadIdInGroup") | (96, "flattenedThreadIdInGroup") => {
                        if (code == 95 && (args.len() != 2 || self.int_value(args[1]) != Some(0)))
                            || (code == 96 && args.len() != 1)
                        {
                            return false;
                        }
                        // Reuse this declaration. Mixing both forms would leave
                        // an unused declaration, invalid in a DXIL module.
                        if lane.get_or_insert((i, f)).1 != f {
                            return false;
                        }
                        tids[i as usize] = true;
                    }
                    (217, "createHandleFromBinding") | (218, "createHandleFromHeap") => {
                        if args.len() != 4 || effects[f] != opt::Effect::Pure {
                            return false;
                        }
                        match self.int_value(args[3]) {
                            Some(0) => uniform_indices.push(args[if code == 217 { 2 } else { 1 }]),
                            Some(-1) => {}
                            _ => return false,
                        }
                    }
                    // Only lane-local math, group ID, handles, reads and
                    // explicit LOD/gradient samples. In particular, implicit
                    // derivatives and waveReadLaneFirst can observe other
                    // threads even when the shader has just one return.
                    (
                        6..=56,
                        "unary" | "unaryBits" | "isSpecialFloat" | "binary" | "binaryWithTwoOuts"
                        | "tertiary" | "quaternary" | "dot2" | "dot3" | "dot4",
                    )
                    | (59, "cbufferLoadLegacy")
                    | (62, "sampleLevel")
                    | (63, "sampleGrad")
                    | (65, "sampleCmpLevelZero")
                    | (66, "textureLoad")
                    | (68, "bufferLoad")
                    | (72, "getDimensions")
                    | (94, "groupId")
                    | (101, "makeDouble")
                    | (102, "splitDouble")
                    | (130, "legacyF32ToF16")
                    | (131, "legacyF16ToF32")
                    | (139, "rawBufferLoad")
                    | (216, "annotateHandle")
                        if matches!(effects[f], opt::Effect::Reads | opt::Effect::Pure) => {}
                    _ => return false,
                }
            }
        }
        let (Some(counts), Some((lane, _)), true) = (counts, lane, returns) else {
            return false;
        };

        // An index marked uniform may rely on the old wave layout. Prove
        // it is group-uniform: no dependence on thread ID, including via
        // control flow. Refuse phis conservatively even for uniform joins.
        if !uniform_indices.is_empty() {
            let mut seen = vec![false; self.insts.len()];
            while let Some(v) = uniform_indices.pop() {
                let V::Inst(i) = v else { continue };
                if std::mem::replace(&mut seen[i as usize], true) {
                    continue;
                }
                let op = &self.insts[i as usize].op;
                if tids[i as usize] || matches!(op, Op::Phi(_)) {
                    return false;
                }
                for_each_operand(op, |v| uniform_indices.push(v));
            }
        }

        // Split block zero. Keep one real thread ID and the constant counts
        // outside the loop. Lift only pure entry instructions whose inputs
        // have already been lifted. In particular, never lift a logical ID.
        let entry = self.new_block();
        let header = self.new_block();
        let latch = self.new_block();
        let exit = self.new_block();
        let old = std::mem::take(&mut self.blocks[0]);
        self.blocks[entry].term = old.term;
        self.blocks[0].body.extend([counts, lane]);
        let mut invariant = vec![false; self.insts.len()];
        for i in old.body {
            if i == counts || tids[i as usize] {
                continue;
            }
            let op = &self.insts[i as usize].op;
            let mut lift = match op {
                Op::Call(f, _) => effects[*f as usize] == opt::Effect::Pure,
                Op::Bin(..)
                | Op::Cast(..)
                | Op::Cmp(..)
                | Op::Select(..)
                | Op::Extract(..)
                | Op::Gep(..) => true,
                _ => false,
            };
            for_each_operand(op, |v| {
                if let V::Inst(dep) = v {
                    lift &= invariant[dep as usize];
                }
            });
            invariant[i as usize] = lift;
            self.blocks[if lift { 0 } else { entry }].body.push(i);
        }

        self.terminate(0, Term::Br(header));
        let iter = self.phi(header, i32t);
        let five = self.i32(5);
        let base = self.bin(header, Bin::Shl, iter, five);
        let flat = self.bin(header, Bin::Add, V::Inst(lane), base);
        self.terminate(header, Term::Br(entry));
        let one = self.i32(1);
        let next = self.bin(latch, Bin::Add, iter, one);
        let limit = self.i32(passes);
        let again = self.cmp(latch, pred::IULT, next, limit);
        self.terminate(latch, Term::CondBr(again, header, exit));
        self.terminate(exit, Term::Ret);
        let zero = self.i32(0);
        self.set_phi(iter, vec![(zero, 0), (next, latch)]);

        // Only rewrite the original CFG. The new header reads the physical
        // lane and its phi still has block zero as its first predecessor.
        let replace = |v: &mut V| {
            if let V::Inst(id) = *v
                && tids[id as usize]
            {
                *v = flat;
            }
        };
        for b in 1..=entry {
            if b != entry && !reached[b] {
                continue;
            }
            let block = &mut self.blocks[b];
            block.body.retain(|&i| !tids[i as usize]);
            for &i in block.phis.iter().chain(&block.body) {
                let op = &mut self.insts[i as usize].op;
                if let Op::Phi(incoming) = op {
                    for (_, from) in incoming {
                        if *from == 0 {
                            *from = entry;
                        }
                    }
                }
                map_operands(op, replace);
            }
            match &mut block.term {
                Some(Term::Ret) => block.term = Some(Term::Br(latch)),
                Some(Term::CondBr(c, ..)) => replace(c),
                _ => {}
            }
        }
        true
    }
}
