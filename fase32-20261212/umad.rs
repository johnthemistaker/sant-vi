
// Restrict contraction to scalar i32 in one block. Both instructions and
// UMad produce the low 32 bits, including on overflow. Do not extend the
// lifetime of either multiplicand across a long stretch of instructions.
impl Module {
    pub(super) fn s32_contract_integer_addresses(&mut self) -> usize {
        let ty = self.int(32);
        let mut uses = vec![0u8; self.insts.len()];
        for block in &self.blocks {
            for &i in block.phis.iter().chain(&block.body) {
                for_each_operand(&self.insts[i as usize].op, |v| {
                    if let V::Inst(j) = v {
                        uses[j as usize] = uses[j as usize].saturating_add(1);
                    }
                });
            }
            if let Some(Term::CondBr(V::Inst(j), _, _)) = block.term {
                uses[j as usize] = uses[j as usize].saturating_add(1);
            }
        }
        let mut merged = 0;
        let mut decl = None;
        for b in 0..self.blocks.len() {
            for pos in 1..self.blocks[b].body.len() {
                let i = self.blocks[b].body[pos] as usize;
                if self.insts[i].ty != ty { continue; }
                let Op::Bin(Bin::Add, l, r) = self.insts[i].op else {continue};
                for (product, addend) in [(l,r),(r,l)] {
                    let V::Inst(j)=product else {continue};
                    if uses[j as usize]!=1 || self.insts[j as usize].ty!=ty ||
                        !self.blocks[b].body[pos.saturating_sub(8)..pos].contains(&j){ continue; }
                    let Op::Bin(Bin::Mul,x,y)=self.insts[j as usize].op else {continue};
                    let (function,opcode)=*decl.get_or_insert_with(||{
                        let sig=self.func_ty(ty,vec![ty;4]);
                        let V::Func(f)=self.function("dx.op.tertiary.i32",sig,Some(Attr::ReadNone),false) else {unreachable!()};
                        (f,self.i32(49))
                    });
                    self.insts[i].op=Op::Call(function,vec![opcode,x,y,addend]);
                    merged+=1;
                    break;
                }
            }
        }
        if merged>0 { self.drop_dead(); }
        merged
    }
}

#[cfg(test)]
#[test]
fn s32_integer_only() {
    for (extra,swap) in [(false,false),(false,true),(true,false)] {
        let mut m=Module::default();
        let b=m.new_block();
        let ty=m.int(32);
        let out=m.global("o",ty,3);
        let x=m.load(b,out);
        let y=m.i32(0xfffffffbu32);
        let product=m.bin(b,Bin::Mul,x,y);
        let sum=if swap {m.bin(b,Bin::Add,y,product)} else {m.bin(b,Bin::Add,product,y)};
        if extra {m.store(b,out,product);}
        m.store(b,out,sum);m.terminate(b,Term::Ret);
        assert_eq!(m.s32_contract_integer_addresses(),usize::from(!extra));
        assert_eq!(m.s32_contract_integer_addresses(),0);
    }
    let mut seed=0xffff_ffffu32;
    for _ in 0..100000 {
        let x=seed;
        let y=x.rotate_left(13)^0x9305baf1;
        let z=x.swap_bytes();
        assert_eq!(x.wrapping_mul(y).wrapping_add(z),(u64::from(x)*u64::from(y)+u64::from(z))as u32);
        seed=seed.wrapping_mul(1664525).wrapping_add(1013904223);
    }
}
