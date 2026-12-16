from pathlib import Path
import pefile, struct, sys, hashlib, json
ico=Path("app/assets/sant-launcher.ico").read_bytes()
png=Path("app/assets/sant-launcher.png").read_bytes()
count=struct.unpack_from("<H",ico,4)[0]
assert count==7
def inspect(path):
    pe=pefile.PE(str(path), fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
    assets={}
    for t in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        if t.id not in (3,14): continue
        for i in t.directory.entries:
            d=i.directory.entries[0].data.struct
            assets[t.id,i.id]=pe.get_data(d.OffsetToData, d.Size)
    group=assets[14,1]
    assert group[:6]==ico[:6] and len(assets)==count+1
    for n in range(count):
        start=6+16*n
        off=6+14*n
        size,offset=struct.unpack_from("<II",ico,start+8)
        r=struct.unpack_from("<H",group,off+12)[0]
        # rc.exe normalizes wPlanes to 1. Compare the compiled group with the backup.
        assert group[off:off+4]==ico[start:start+4] and group[off+6:off+12]==ico[start+6:start+12]
        assert assets[3,r]==ico[offset:offset+size]
    assert png in path.read_bytes()
    return assets
old=inspect(Path(sys.argv[1]))
new=inspect(Path(sys.argv[2]))
assert old==new
print(json.dumps({"icoImages":count,"identicalToBackup":True,"pngEmbedded":True,"icoSHA256":hashlib.sha256(ico).hexdigest()}))
