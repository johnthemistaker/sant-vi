from pathlib import Path
import subprocess as sp
import hashlib
exe=Path('C:/Sant-VI-dev/Sant-VI-Next/bin/SantVi.exe')
assert hashlib.sha256(exe.read_bytes()).hexdigest()=='4097a4475d8688bbb9eea65c5a4136e08c83ec44d155b2861d85c16795aa50ea'
finger=sp.check_output(['../b3.exe',exe]).decode().strip()
assert finger=='12af4716be7ddcd812c6d3ce1dabb78dce2b331ddf1222a6cb32b63f61d33ceb'
p=Path('crates/larp-gpu/src/pipeline/manifest.rs')
s=p.read_text(encoding='utf-8')
s=s.replace('[None; 4]', '[None; 5]').replace('type Parents = [Option<[u8; IDENTITY]>; 4];','type Parents = [Option<[u8; IDENTITY]>; 5];')
s=s.replace('    prior.exe = parts.exe;\n    Some((prior.identity(), [Some(parent), wave1b, wave1c, release]))','''    // P30 may also reuse the installed f72e1d67 index. Check the same
    // translation, driver, sampler, replacement and environment contract.
    let dlss_quality = if release.is_some()
        && option_env!("SANT_P30_BASE") == Some("f72e1d67eeed1293cc0e14d2860df937753902bc")
    {
        prior.exe = *blake3::Hash::from_hex("FINGER").ok()?.as_bytes();
        Some(prior.identity())
    } else { None };
    prior.exe = parts.exe;
    Some((prior.identity(), [Some(parent), wave1b, wave1c, release, dlss_quality]))'''.replace('FINGER',finger))
s=s.replace('one_c, release]', 'one_c, release, dlss_quality]').replace('("7cb5b2d9", release)]','("7cb5b2d9", release), ("f72e1d67", dlss_quality)]')
s=s.replace('                                let current_header:', '''                                if option_env!("SANT_P30_BASE").is_some() {
                                    previous.exe = *blake3::Hash::from_hex("FINGER").unwrap().as_bytes();
                                    assert_eq!(Some(video_identity(&previous).unwrap().0), dlss_quality);
                                    assert_ne!(release, dlss_quality);
                                    println!("Verified f72e1d67 identity");
                                }
                                let current_header:'''.replace('FINGER',finger))
assert s.count(finger)==2
p.write_bytes(s.encode())
