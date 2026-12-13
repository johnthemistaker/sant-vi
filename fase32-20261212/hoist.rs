
// Issue a scalar read-only load earlier inside the same basic block.
// Leave all consumers in place. No load crosses another read, a call,
// synchronization, control flow, side effect or its operand definitions.
impl Module {
    pub(crate) fn s32_issue_scalar_srv(&mut self) -> usize {
        let mut changes=0;
        for b in 0..self.blocks.len() {
            let mut earliest=0usize;
            for pos in 0..self.blocks[b].body.len() {
                let i=self.blocks[b].body[pos];
                let Some((_,args,_))=self.raw_srv_load(i) else {
                    if !matches!(self.insts[i as usize].op,
                        Op::Bin(..)|Op::Cast(..)|Op::Cmp(..)|Op::Select(..)|Op::Extract(..)){
                        earliest=pos+1;
                    }
                    continue;
                };
                let mut at=pos;
                if args.get(4).is_some_and(|&mask| self.int_value(mask)==Some(1)){
                    while at>earliest.max(pos.saturating_sub(12)) {
                        let prev=self.blocks[b].body[at-1];
                        if args.contains(&V::Inst(prev)){break;}
                        at-=1;
                    }
                    if pos-at>=3 {
                        self.blocks[b].body[at..=pos].rotate_right(1);
                        changes+=1;
                    }
                }
                // Conservatively protect the old position too. No crossing
                // of consecutive reads even after the first moved.
                earliest=pos+1;
            }
        }
        changes
    }
}
