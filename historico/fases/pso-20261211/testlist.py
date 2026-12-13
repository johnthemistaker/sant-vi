from compare import *
def proof():
    assert f'pid={os.getppid()}' in Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig').splitlines()
    seed=BASE/'metadata/priority-seed.txt'
    assert sha(seed)=='4c1b85d603e7af8800093f00d6de116c8d50d938863ea3995c587c857d45992a'
    folder=SSD/sys.argv[1]
    assert folder.parent==SSD and not folder.exists()
    assert EXE['B'].name=='sant-f.exe'
    row=run(EXE['B'],folder,dict(n=12,hits=12,waste=0,rounds=48,lead=150,LARP_PSO_SEED=seed))
    old=seed.read_text().splitlines()[1:]
    assert row['before']==0
    new=(folder/'cache/first-use-v1.txt').read_text().splitlines()[1:]
    assert len(old)==3117 and len(new)==3129 and new[12:]==old
    assert new[:12]==(folder/'seed.txt').read_text().splitlines()[1:]
    print('3117 private votes preserved in exact order, 12 first uses learned, no unmatched predictions, fenced readback OK')
    print(row)
if __name__=='__main__':proof()

