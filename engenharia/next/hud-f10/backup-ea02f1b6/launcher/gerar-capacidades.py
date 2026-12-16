"""Extract Sant Launcher's runtime capabilities from the exact catalog commits."""
import concurrent.futures
import functools
import hashlib
import msvcrt
import tempfile
import json
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT.parent / 'Sant-VI' / 'codigo' / 'larp'
LOCAL_SOURCES = (LOCAL, Path('S:/Sant-VI-dev/engenharia/next/src'))
FIELDS = (
    'resolution', 'upscaler', 'upscaler_mode', 'frame_generator', 'frame_generation',
    'reflex', 'frame_warp', 'ray_reconstruction', 'frame_rate', 'motion_blur', 'texture_detail', 'texture_streaming_quality',
    'texture_distance_all', 'bvh_quality', 'rt_directional_shadows', 'rt_local_shadows',
    'rt_dynamic_shadows', 'rt_lod_light_shadows', 'lighting_quality',
    'global_illumination_quality', 'directional_shadow_quality', 'local_shadow_quality',
    'reflection_quality', 'mirror_quality', 'water_reflection_ssr',
)
ALIASES = {'texture_distance_all': 'tex_lod_scale_global'}
XEFG_SDK_SOURCES = {
    'a8474a6813fd2c3b9dbc341d08c57f1501fb9df7e4f9550bc164b2bfe41ef7f2',
    '400de7b17947e1bed634b13cc25bdff871c00f8533d8fdc2c74fb34c3cc30bb5',
    'f3e5d2953c7743d399532bcd5fe8a3217ae06651ab954d5bb9a8e3c216569b5c',
    '1d1fca20e8cf19c307f8126ba1099604d2e5a37fbcf5f6b5b0bbb694fa499926',
}


@functools.lru_cache(maxsize=None)
def local_commit(directory, commit):
    return subprocess.run(['git', '-C', directory, 'cat-file', '-e', f'{commit}^{{commit}}'],
                          capture_output=True).returncode == 0


def source(repo, commit, path):
    directories = (ROOT / 'atualizacoes' / 'fontes' / repo,) if repo else LOCAL_SOURCES
    for directory in directories:
        if directory.is_dir() and local_commit(directory, commit):
            result = subprocess.run(['git', '-C', directory, 'show', f'{commit}:{path}'],
                                    capture_output=True)
            if result.returncode == 0:
                return result.stdout.decode('utf-8')
            return None
    if not repo:
        return None
    url = f'https://raw.githubusercontent.com/{repo}/{commit}/{path}'
    for _ in range(2):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'release-inventory'})
            with urllib.request.urlopen(request, timeout=8) as response:
                return response.read(2_000_000).decode('utf-8')
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                return None
        except (OSError, UnicodeError):
            pass
    raise OSError(f'Fonte indisponível para {repo}@{commit}: {path}')


def choices(fragment, content):
    fragment = fragment.strip()
    if re.fullmatch(r'[A-Z][A-Z0-9_]*', fragment):
        declaration = re.search(rf'const {fragment}\s*:[^=]+?=\s*&\[(.*?)\];', content, re.S)
        fragment = declaration[1] if declaration else ''
    return list(dict.fromkeys(re.findall(r'\bc\("([^"]+)",', fragment)))


def parse_fields(content):
    settings = {}
    for match in re.finditer(r'(?ms)^    (?:\w+ \{\s*\n        key: "([^"]+)",)(.*?)(?=\n    \},)', content):
        key, body = match.groups()
        menu = re.search(r'(?ms)^        choices: (.*?),\s*\n        \w+:', body)
        environment = re.search(r'env: Some\("([^"]+)"\)', body)
        if menu:
            settings[key] = (choices(menu[1], content), environment[1] if environment else None)
    for match in re.finditer(r'(?ms)^    untested\("([^"]+)",.*?Kind::\w+,\s*(.*?),\s*When::\w+\)', content):
        key, menu = match.groups()
        settings[key] = (choices(menu, content), None)
    output = {}
    for key in FIELDS:
        native = key if key in settings else ALIASES.get(key)
        if native in settings and settings[native][0]:
            values, env = settings[native]
            output[key] = dict(key=native, values=values, env=env)
    return output


def frame_generators(repo, commit, crate, app, fields, files):
    """Only advertise selectors wired through the title's settings and presenter."""
    paths = (
        f'crates/{crate}-hle/src/settings.rs',
        f'crates/{crate}-gpu/src/dlssfg.rs',
        f'crates/{crate}-gpu/src/host.rs',
        f'apps/{app}/src/hooks.rs',
    )
    hle, fg, host, hooks = (source(repo, commit, path) or '' for path in paths)
    if not ('Target::FrameGenerator' in hle and 'dlssfg::ask_generator(' in hle
            and 'dlssfg::ask(' in hle and 'dlssfg::set_camera_source(' in hooks
            and 'crate::dlssfg::present(' in host):
        return {}
    for path, data in zip(paths, (hle, fg, host, hooks)):
        files[path] = hashlib.sha256(data.encode()).hexdigest()
    limits = {}
    modes = [int(mode[:-1]) for mode in fields.get('frame_generation', {}).get('values', ())
             if re.fullmatch(r'\d+x', mode)]
    if (modes and '1 => Generator::Dlss' in fg and 'fn available_dlss(' in fg
            and ('NGX_FEATURE_FRAME_GENERATION' in fg or 'streamline_frame(' in fg)):
        limits['dlss'] = max(modes)
    fsr_max = re.search(r'const FSR_MOST: u32 = (\d+);', fg)
    if (fsr_max and '2 => Generator::Fsr' in fg and 'CREATE_FRAMEGENERATION' in fg
            and 'crate::fsrfg::Context::make(' in fg):
        limits['fsr'] = 1 + int(fsr_max[1])
    if ('fsr' in limits and '4 => Generator::Ditto' in fg
            and 'fn available_ditto(' in fg and 'Generator::Fsr | Generator::Ditto' in fg):
        limits['ditto'] = limits['fsr']
    if '3 => Generator::Mvfg' in fg and 'crate::mvfg::Context::make(' in fg:
        path = f'crates/{crate}-gpu/src/mvfg.rs'
        mvfg = source(repo, commit, path) or ''
        mvfg_max = re.search(r'const MOST: u32 = (\d+);', mvfg)
        if mvfg_max:
            files[path] = hashlib.sha256(mvfg.encode()).hexdigest()
            limits['mvfg'] = 1 + int(mvfg_max[1])
    declared = fields.get('frame_generator', {}).get('values', ())
    return {key: limit for key, limit in limits.items() if key in declared}


def inspect(item):
    repo, commit = item
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        return commit, None
    prefix = 'clancy' if repo == 'ka1qux/clancy-larp' else 'larp'
    candidates = list(dict.fromkeys((prefix, 'larp', 'clancy')))
    for crate in candidates:
        settings_path = f'crates/{crate}-game/src/settings.rs'
        settings = source(repo, commit, settings_path)
        if settings:
            break
    else:
        return commit, None
    fields = parse_fields(settings)
    if 'upscaler' not in fields:
        return commit, None
    candidates = list(dict.fromkeys((prefix, 'larp', 'vodka', 'clancy')))
    for app in candidates:
        cli_path = f'apps/{app}/src/main.rs'
        cli = source(repo, commit, cli_path)
        if cli:
            break
    else:
        cli, cli_path = '', None
    files = {settings_path: hashlib.sha256(settings.encode()).hexdigest()}
    if cli_path:
        files[cli_path] = hashlib.sha256(cli.encode()).hexdigest()
    backends = {}
    candidates = [f'crates/{crate}-gpu/src/slfg.rs']
    if repo == 'skuza-oss/vodka':
        candidates.append(f'crates/{crate}-gpu/src/streamline.rs')
        candidates.append(f'crates/{crate}-gpu/src/xefg.rs')
    if not repo:
        candidates.extend((f'crates/{crate}-gpu/src/dlssfg.rs', f'crates/{crate}-gpu/src/streamline.rs'))
    if repo == 'larpcity/larp':
        candidates.append(f'apps/{app}/src/fgtools.rs')
    if not repo or repo == 'ka1qux/clancy-larp':
        candidates.append(f'crates/{crate}-gpu/src/xefg.rs' if repo else
                          f'crates/{crate}-gpu/src/dlssfg/anr.rs')
    for path in candidates:
        data = source(repo, commit, path)
        if not data:
            continue
        files[path] = hashlib.sha256(data.encode()).hexdigest()
        if path.endswith('slfg.rs'):
            variable = re.search(r'var_os\("([A-Z_]+_FG_BACKEND)"\)', data)
            if variable:
                backends['streamline'] = [variable[1] + '=streamline']
        elif path.endswith('/streamline.rs') and 'slDLSSGSetOptions' in data and 'LARP_STREAMLINE_DIR' in data:
            backends['streamline'] = ['LARP_STREAMLINE_DIR', 'sl.interposer.dll', 'sl.dlss_g.dll']
        elif path.endswith('/xefg.rs') and 'libxess_fg.dll' in data:
            env = 'CLANCY' if crate == 'clancy' else 'LARP'
            if f'{env}_XESS_FG' in data:
                backends['xefg'] = [f'{env}_XESS_FG=2..4', f'{env}_XESS_PATH', 'libxess_fg.dll', 'libxell.dll']
        elif 'LARP_ANR_PATH' in data and 'LARP_FG_BACKEND' in data:
            backends['anr'] = ['LARP_FG_BACKEND=anr', 'LARP_ANR_PATH']
        elif 'LARP_FG_PACE_UNIFORM' in data:
            backends['uniform'] = ['LARP_FG_PACE_UNIFORM=1']
        elif 'OptiScaler' in data and re.search(r'\bxefg\b', data, re.I):
            backends['optiscaler'] = ['OptiScaler externo: FGInput=dlssg, FGOutput=xefg']
    if 'xefg' in backends and files.get(f'crates/{crate}-gpu/src/xefg.rs') in XEFG_SDK_SOURCES:
        host_path = f'crates/{crate}-gpu/src/host.rs'
        host = source(repo, commit, host_path)
        if host and all(f'crate::xefg::{call}(' in host for call in
                        ('swap_chain', 'tag', 'before_present', 'after_present')):
            files[host_path] = hashlib.sha256(host.encode()).hexdigest()
            backends['xefg-sdk-3.0.2'] = backends['xefg']
    dependencies = {
        'dlss': ['nvngx_dlss.dll'], 'fsr': ['amd_fidelityfx_upscaler_dx12.dll'],
        'dittosr': ['amd_fidelityfx_dx12.dll'], 'xess': ['libxess.dll'],
    }
    limits = frame_generators(repo, commit, crate, app, fields, files)
    if not repo and local_commit(LOCAL_SOURCES[1], commit):
        # Sant-VI Next ships its own runtimes. This is a per-machine matrix:
        # Intel's SDK reports one interpolation on the installed RTX 5060 Ti.
        def gpu_module(name):
            path = f'crates/{crate}-gpu/src/{name}.rs'
            text = source(repo, commit, path) or ''
            if text:
                files[path] = hashlib.sha256(text.encode()).hexdigest()
            return text
        fw, rr, dlss, intel, host = map(gpu_module, ('framewarp', 'rr', 'dlss', 'xefg', 'host'))
        if 'inspect_caps(' in fw and 'NGX_FEATURE_LATEWARP' in fw and fields.get('frame_warp',{}).get('env') == 'LARP_FRAME_WARP':
            backends['frame_warp'] = ['dlss/nvngx_latewarp.dll', 'LARP_FRAME_WARP=on']
            if 'LARP_FRAME_WARP_WITH_FG' in fw and 'framewarp::with_fg_active()' in gpu_module('dlssfg'):
                backends['frame_warp_dlssg'] = ['LARP_FRAME_WARP_WITH_FG=1', 'LARP_FRAME_GENERATOR=dlss']
            if 'framewarp::record_with_view' in host and 'warped_tag' in intel and 'LARP_FRAME_WARP_WITH_FG' in fw:
                backends['frame_warp_xefg'] = ['LARP_FRAME_WARP_WITH_FG=1', 'LARP_FRAME_GENERATOR=xess', 'LARP_XESS_FG=2']
            if 'eval_succeeded' in rr and 'crate::rr::eval_succeeded' in dlss:
                backends['ray_reconstruction'] = ['dlss/nvngx_dlssd.dll', 'LARP_RR=on']
            if 'xefgSwapChainSetLatencyReduction' in intel and 'xellGetVersion' in intel and all(
                    f'crate::xefg::{call}(' in host for call in ('swap_chain','tag','before_present','after_present')):
                backends['xefg'] = ['LARP_XESS_FG=2', 'LARP_XESS_PATH', 'xess/libxess_fg.dll','xess/libxell.dll']
                backends['xefg-sdk-3.0.2'] = backends['xefg']
                backends['xess'] = ['xess/libxess.dll']
                limits['xess'] = 2
            if 'streamline' in backends and 'dlss' in limits:
                backends['streamline'] = ['streamline/sl.interposer.dll','streamline/sl.dlss_g.dll',
                   'streamline/sl.common.dll','streamline/sl.reflex.dll','streamline/sl.pcl.dll','streamline/nvngx_dlssg.dll']
            for key in ('upscaler','frame_generator'):
                fields[key]['values'] = [v for v in fields[key]['values'] if v in ('dlss','xess','off')]
            limits = {k:v for k,v in limits.items() if k in ('dlss','xess')}
    return commit, dict(
        revision=6, repo=repo, fields=fields, sources=files, backends=backends,
        fg_limits=limits,
        runtime_options=sorted({f'--{m[1].replace("_", "-")}' for m in re.finditer(
            r'#\[arg\((?:[^\]]*\b)long\b[^\]]*\)\]\s*(\w+)\s*:', cli)}),
        sdk={key: files for key, files in dependencies.items() if key in fields['upscaler']['values']},
    )


def try_inspect(item):
    try:
        return inspect(item)
    except (OSError, UnicodeError):
        # A consulta seguinte tenta novamente. Uma falha de rede não comprova ausência.
        return item[1], None


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def update():
    catalog = read_json(ROOT / 'versoes.json')
    tags = read_json(ROOT / 'atualizacoes' / 'consulta.json').get('tags', {})
    installed = {item['id']: dict(
        commit=item['commit'], name=item['nome'],
        boot={key: value for key, value in item.get('ambiente', {}).items()
              if '_FG_' in key or key.endswith(('_ANR_PATH', '_DLSS_PATH', '_FSR_PATH',
                                                '_STREAMLINE_DIR', '_RESOLUTION'))},
    ) for item in catalog}
    requests = {(item.get('forks', {}).get('repo'), item['commit']) for item in catalog}
    listed = {}
    for repo, refs in tags.items():
        if not re.fullmatch(r'[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+', repo):
            continue
        listed[repo] = {ref['Tag']: ref['commit'] for ref in refs}
        requests.update((repo, ref['commit']) for ref in refs)
    path = ROOT / 'capacidades-builds.json'
    previous = read_json(path).get('builds', {}) if path.exists() else {}
    pending = [pair for pair in requests if needs_inspection(previous.get(pair[1]), pair[1])]
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        for commit, result in pool.map(try_inspect, pending):
            if result or commit not in previous:
                previous[commit] = result
    matrix = dict(installed=installed, listed=listed,
                  builds={commit: previous.get(commit) for _, commit in sorted(requests, key=lambda i: i[1])})
    if not path.exists() or read_json(path) != matrix:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as output:
            staging = Path(output.name)
            json.dump(matrix, output, ensure_ascii=False, separators=(',', ':'))
            output.write('\n')
        try:
            staging.replace(path)
        finally:
            staging.unlink(missing_ok=True)
    print(sum(bool(v) for v in matrix['builds'].values()), '/', len(matrix['builds']), 'commits verificados')


def needs_inspection(build, commit):
    if not build or build.get('revision') != 6:
        return True
    checked = set(build.get('sources', {}).values()) & XEFG_SDK_SOURCES
    expected = checked or commit == '9ce1d887eb00ee79cb7f100540f69634b7e74a04'
    return bool(expected and 'xefg-sdk-3.0.2' not in build.get('backends', {}))


if __name__ == '__main__':
    with (ROOT / 'atualizacoes' / 'capacidades.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        update()
