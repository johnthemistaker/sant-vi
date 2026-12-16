"""Wave C: back up dacc6c05 and install the Wave C SantVi.exe, profile and catalogs atomically.

Never starts the game. Shaders and shader-replace are untouched (Wave C changes no shader).
Every file replaced is checked against what was read right before the swap; on any failure the
files already replaced are put back.
"""
from pathlib import Path
import copy, hashlib, json, os, subprocess, sys, tempfile

WORK = Path('S:/Sant-VI-dev/engenharia/next/v075-full')
SRC = WORK.parent / 'src'
ROOT = Path('C:/Sant-VI-dev/Sant-VI-Next')
LAUNCHER = Path('C:/Users/joaop/Projetos/Lancador')
BUILT = Path('C:/Sant-VI-dev/Next-build/target/release/SantVi.exe')
OLD = 'dacc6c0547bde89cf63e8272e2cabfffef78cfa2'
OLD_EXE = '079d34bf4339f8bf5a1e168ee7e0bff18a8554e2fc19887d6e81cd116953e01f'
BACKUP = WORK / 'backup-dacc6c05'
SETTINGS = Path('C:/Users/joaop/Projetos/Sant-VI/forks/sant-vi-next/data/7952987A/settings.ini')
VIDEO = {'RESOLUTION', 'UPSCALER', 'UPSCALER_SCALE', 'FRAME_RATE', 'FRAME_GENERATION', 'FRAME_GENERATOR', 'XESS_FG',
         'RR', 'REFLEX', 'FRAME_WARP', 'FRAME_WARP_WITH_FG', 'NEXT_INI'}
PATHS = ['LARP_XESS_PATH', 'LARP_GAME_DIR', 'LARP_DATA_DIR', 'LARP_SHADER_REPLACE', 'LARP_DLSS_PATH',
         'LARP_STREAMLINE_DIR', 'LARP_S3_PLAN']


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def dump(x):
    return (json.dumps(x, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def idle():
    subprocess.run(['pwsh', '-NoProfile', '-Command',
                    'if (Get-Process vodka,SantVi,game_scarlett_master -ErrorAction Ignore) {exit 1}'], check=True)


def atomic(p, b):
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        n = f.name
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    os.replace(n, p)


def dry(args):
    p = subprocess.run(['pwsh', '-NoProfile', '-File', *args], cwd=LAUNCHER, capture_output=True, text=True,
                       encoding='utf-8-sig')
    assert p.returncode == 0, (args, p.stdout, p.stderr)
    return json.loads(p.stdout[p.stdout.index('{'):])


idle()
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SRC, text=True).strip()
assert head != OLD
assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=SRC, text=True).strip()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD~1'], cwd=SRC, text=True).strip() == OLD
assert ('VODKA-BUILD-ID:sant-next-' + head + ';').encode() in BUILT.read_bytes()
settings_before = sha(SETTINGS)

# What is installed must be dacc6c05, exactly.
old_files = {
    ROOT / 'bin/SantVi.exe': 'bin/SantVi.exe',
    ROOT / 'suporte/build.json': 'suporte/build.json',
    ROOT / 'suporte/perfil.json': 'suporte/perfil.json',
    LAUNCHER / 'versoes.json': 'launcher/versoes.json',
    LAUNCHER / 'capacidades-builds.json': 'launcher/capacidades-builds.json',
}
meta = read(ROOT / 'suporte/build.json')
assert meta['commit'] == OLD and sha(ROOT / 'bin/SantVi.exe') == OLD_EXE == meta['files']['bin/SantVi.exe']
assert sha(ROOT / 'suporte/perfil.json') == meta['files']['suporte/perfil.json']
rows = read(LAUNCHER / 'versoes.json')
entry, = [x for x in rows if x['id'] == 'sant-vi-next']
assert entry['commit'] == OLD and entry['sha256'].lower() == OLD_EXE
caps = read(LAUNCHER / 'capacidades-builds.json')
assert caps['installed']['sant-vi-next']['commit'] == OLD and OLD in caps['builds']

# Backup of dacc6c05 with its index (and the settings' hash, read only).
if BACKUP.exists():
    index = {}
    for line in (BACKUP / 'index.sha256').read_text(encoding='utf-8').splitlines():
        h, n = line.split(' *./', 1)
        assert sha(BACKUP / n) == h, n
        index[n] = h
else:
    BACKUP.mkdir()
    index = {}
    for p, n in old_files.items():
        dst = BACKUP / n
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(p.read_bytes())
        index[n] = sha(dst)
        assert index[n] == sha(p), n
    (BACKUP / 'settings.ini.sha256').write_text(settings_before + '\n', encoding='ascii')
    (BACKUP / 'index.sha256').write_text(''.join(f'{h} *./{n}\n' for n, h in index.items()), encoding='utf-8')
for p, n in old_files.items():
    assert sha(p) == index[n], str(p)

# The new files.
profile = (SRC / 'scripts/next/perfil.json').read_bytes()
opts = json.loads(profile)
new_meta = copy.deepcopy(meta)
new_meta['files']['bin/SantVi.exe'] = sha(BUILT)
new_meta['files']['suporte/perfil.json'] = hashlib.sha256(profile).hexdigest()
new_meta['commit'] = head
new_meta['shaderCacheCommit'] = head
new_meta['epoch'] = hashlib.sha256(json.dumps(new_meta['files'], sort_keys=True).encode()).hexdigest()
shaders = {k: v for k, v in meta['files'].items() if k.startswith('bin/shader-replace/')}
assert len(shaders) == 196 and shaders == {k: v for k, v in new_meta['files'].items() if k.startswith('bin/shader-replace/')}

new_rows = copy.deepcopy(rows)
new_entry, = [x for x in new_rows if x['id'] == 'sant-vi-next']
env = {k: v for k, v in opts.items() if not (k.startswith('LARP_') and k[5:] in VIDEO)}
env.update({k: entry['ambiente'][k] for k in PATHS})
env['LARP_S3_COST_EPOCH'] = new_meta['epoch']
new_entry.update(commit=head, sha256=sha(BUILT).upper(), ambiente=env, data='2026-12-15',
                 base='Sant-VI Next · VODKA v0.7.5 + Clancy v1.9.1 + HUD-less/Reflex 2 + Onda C')

new_caps = copy.deepcopy(caps)
build = copy.deepcopy(caps['builds'][OLD])
for name in build.get('sources', {}):
    if (SRC / name).is_file():
        build['sources'][name] = sha(SRC / name)
new_caps['builds'][head] = build
new_caps['installed']['sant-vi-next']['commit'] = head

updates = {
    ROOT / 'bin/SantVi.exe': BUILT.read_bytes(),
    ROOT / 'suporte/perfil.json': profile,
    ROOT / 'suporte/build.json': dump(new_meta),
    LAUNCHER / 'capacidades-builds.json': dump(new_caps),
    LAUNCHER / 'versoes.json': dump(new_rows),
}
originals = {p: p.read_bytes() for p in updates}
touched = []
try:
    idle()
    for p, n in old_files.items():
        assert sha(p) == index[n], str(p)
    for p, b in updates.items():
        idle()
        assert p.read_bytes() == originals[p], f'{p} changed while installing'
        atomic(p, b)
        touched.append(p)
        assert p.read_bytes() == b
    for n, h in new_meta['files'].items():
        if n != 'bin/bindings.ini':
            assert sha(ROOT / n) == h, n
    plans = {}
    for name, cmd in [('launcher', ['jogar-versao.ps1', '-Versao', 'sant-vi-next', '-Seco']),
                      ('direct', ['jogar-sant-vi-next.ps1', '-Config', str(ROOT / 'suporte/build.json'), '-Modo', 'seco'])]:
        plans[name] = dry(cmd)
        assert plans[name]['build'] == head
        (WORK / f'C-{name}-dry.json').write_bytes(dump(plans[name]))
    settings_after = sha(SETTINGS)
    assert settings_after == settings_before
    receipt = {
        'commit': head, 'previous': OLD, 'sha256': sha(BUILT), 'previous_sha256': OLD_EXE,
        'perfil_sha256': new_meta['files']['suporte/perfil.json'], 'epoch': new_meta['epoch'],
        'shader_files_unchanged': 196, 'dry_runs': {k: 'ok' for k in plans},
        'settings_sha256': settings_after, 'backup': str(BACKUP), 'backup_index': index,
    }
    (WORK / 'C-installed.json').write_bytes(dump(receipt))
    print(json.dumps(receipt, ensure_ascii=False))
except BaseException:
    for p in reversed(touched):
        if p.read_bytes() == updates[p]:
            atomic(p, originals[p])
        else:
            print('ROLLBACK CONFLICT', p, file=sys.stderr)
    raise
