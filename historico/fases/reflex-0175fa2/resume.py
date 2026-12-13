from pathlib import Path
s=Path('edit2.py').read_text(encoding='utf8')
s=s[:s.index("load('dlss.rs')")]+s[s.index("load('dlssfg.rs')"):]
s=s.replace("cut('                    if fw_src.is_some() {','                    crate::barriers::record_textures(list, &unread);')","cut('                    if fw_src.is_some() {','                }\\n            }\\n        }\\n        let extent')")
exec(s)
