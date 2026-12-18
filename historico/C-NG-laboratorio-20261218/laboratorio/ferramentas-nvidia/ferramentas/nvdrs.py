"""Perfis do driver NVIDIA (DRS) pela NVAPI do próprio driver, para o teste CNF.

Sem programa de terceiros: usa só C:\\Windows\\System32\\nvapi64.dll (instalada com o driver).

  python -I nvdrs.py inspecionar [--json ARQ]
      Só leitura. Versão do driver; o nome e os valores que o driver conhece para 0x001ABC0F; o valor no perfil base e
      no global; quais perfis definem a opção (com o valor); em que perfil estão larp.exe, leonida.exe,
      game_scarlett_master.exe, victory.exe etc.; e os perfis criados pelo usuário.

  python -I nvdrs.py exportar --saida ARQ.nvdrs
      Só leitura do driver: grava uma cópia do banco inteiro de perfis (NvAPI_DRS_SaveSettingsToFile) e, ao lado,
      ARQ.nvdrs.json com a inspeção e a versão do driver. Não muda nada no driver.

  python -I nvdrs.py aplicar --registro ARQ.json [--perfil NOME] [--exe larp.exe] [--valor 0x40000000]
      Precisa de administrador. Cria UM perfil novo, com só o(s) executável(is) dado(s) e só a opção 0x001ABC0F.
      Recusa se o nome do perfil já existir ou se algum executável já estiver em outro perfil (não move nada).
      Confere tudo na sessão antes de salvar; depois relê do driver e grava o registro.

  python -I nvdrs.py restaurar --registro ARQ.json
      Precisa de administrador. Apaga só o perfil que aplicar criou, depois de conferir que ele ainda é exatamente
      aquele (não predefinido, mesmos executáveis, só a opção 0x001ABC0F). Relê do driver e confirma.

  python -I nvdrs.py restaurar-banco --arquivo ARQ.nvdrs
      Último recurso, com administrador: recarrega o banco inteiro gravado por exportar. Só com o mesmo driver.
"""
import argparse
import ctypes as C
import datetime
import json
import os
import sys

SETTING = 0x001ABC0F
PROFILE_DEFAULT = 'CNF teste - shader heap 1 GiB'

IDS = {
    'Initialize': 0x0150E828,
    'Unload': 0xD22BDD7E,
    'GetErrorMessage': 0x6C2D048C,
    'SYS_GetDriverAndBranchVersion': 0x2926AAAD,
    'DRS_CreateSession': 0x0694D52E,
    'DRS_DestroySession': 0xDAD9CFF8,
    'DRS_LoadSettings': 0x375DBD6B,
    'DRS_SaveSettings': 0xFCBC7E14,
    'DRS_LoadSettingsFromFile': 0xD3EDE889,
    'DRS_SaveSettingsToFile': 0x2BE25DF8,
    'DRS_CreateProfile': 0xCC176068,
    'DRS_DeleteProfile': 0x17093206,
    'DRS_GetCurrentGlobalProfile': 0x617BFF9F,
    'DRS_GetProfileInfo': 0x61CD6FD6,
    'DRS_FindProfileByName': 0x7E4A9A0B,
    'DRS_EnumProfiles': 0xBC371EE0,
    'DRS_GetNumProfiles': 0x1DAE4FBC,
    'DRS_CreateApplication': 0x4347A9DE,
    'DRS_EnumApplications': 0x7FA2173A,
    'DRS_FindApplicationByName': 0xEEE566B2,
    'DRS_SetSetting': 0x577DD202,
    'DRS_GetSetting': 0x73BF8338,
    'DRS_EnumSettings': 0xAE3039DA,
    'DRS_EnumAvailableSettingValues': 0x2EC39F90,
    'DRS_GetSettingNameFromId': 0xD61CBE6E,
    'DRS_GetBaseProfile': 0xDA8466A0,
}

OK = 0
END_ENUMERATION = -7
SETTING_NOT_FOUND = -160
PROFILE_NOT_FOUND = -163
EXECUTABLE_NOT_FOUND = -166
LOCATIONS = {0: 'perfil', 1: 'global', 2: 'base', 3: 'padrao-do-driver'}

USTR = C.c_uint16 * 2048


class BINARY(C.Structure):
    _fields_ = [('valueLength', C.c_uint32), ('valueData', C.c_uint8 * 4096)]


class VALUE(C.Union):
    _fields_ = [('u32', C.c_uint32), ('binary', BINARY), ('wsz', USTR)]


class SETTING_V1(C.Structure):
    _fields_ = [('version', C.c_uint32), ('settingName', USTR), ('settingId', C.c_uint32),
                ('settingType', C.c_uint32), ('settingLocation', C.c_uint32), ('isCurrentPredefined', C.c_uint32),
                ('isPredefinedValid', C.c_uint32), ('predefined', VALUE), ('current', VALUE)]


class SETTING_VALUES(C.Structure):
    _fields_ = [('version', C.c_uint32), ('numSettingValues', C.c_uint32), ('settingType', C.c_uint32),
                ('default', VALUE), ('values', VALUE * 100)]


class PROFILE_V1(C.Structure):
    _fields_ = [('version', C.c_uint32), ('profileName', USTR), ('gpuSupport', C.c_uint32),
                ('isPredefined', C.c_uint32), ('numOfApps', C.c_uint32), ('numOfSettings', C.c_uint32)]


class APP_V4(C.Structure):
    _fields_ = [('version', C.c_uint32), ('isPredefined', C.c_uint32), ('appName', USTR),
                ('userFriendlyName', USTR), ('launcher', USTR), ('fileInFolder', USTR), ('flags', C.c_uint32),
                ('commandLine', USTR)]


def ver(struct, n):
    return C.sizeof(struct) | (n << 16)


def ustr(text):
    u = USTR()
    data = text.encode('utf-16-le')
    if len(data) >= C.sizeof(u):
        raise ValueError('texto longo demais')
    C.memmove(u, data, len(data))
    return u


def text(u):
    return C.wstring_at(C.addressof(u))


class NvApi:
    def __init__(self):
        path = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'nvapi64.dll')
        self.dll = C.WinDLL(path)
        qi = self.dll.nvapi_QueryInterface
        qi.restype = C.c_void_p
        qi.argtypes = [C.c_uint32]
        self.qi = qi
        self.fns = {}
        self.call('Initialize')

    def fn(self, name):
        # Sem argtypes: cada argumento já vai como objeto ctypes (handle c_void_p, c_uint32, byref, vetor).
        if name not in self.fns:
            ptr = self.qi(IDS[name])
            if not ptr:
                raise RuntimeError(f'nvapi64.dll não tem NvAPI_{name}')
            self.fns[name] = C.CFUNCTYPE(C.c_int)(ptr)
        return self.fns[name]

    def raw(self, name, *args):
        for a in args:
            if isinstance(a, int):
                raise TypeError(f'NvAPI_{name}: inteiro Python solto (use c_uint32/c_int)')
        return self.fn(name)(*args)

    def call(self, name, *args, ok=(OK,)):
        st = self.raw(name, *args)
        if st not in ok:
            raise RuntimeError(f'NvAPI_{name}: {st} ({self.message(st)})')
        return st

    def message(self, st):
        buf = C.create_string_buffer(64)
        try:
            self.fn('GetErrorMessage')(C.c_int(st), buf)
        except Exception:
            return '?'
        return buf.value.decode('ascii', 'replace')

    def driver(self):
        v = C.c_uint32()
        branch = C.create_string_buffer(64)
        self.call('SYS_GetDriverAndBranchVersion', C.byref(v), branch)
        return f'{v.value // 100}.{v.value % 100:02d}', branch.value.decode('ascii', 'replace')


class Session:
    def __init__(self, nv):
        self.nv = nv
        self.h = C.c_void_p()
        nv.call('DRS_CreateSession', C.byref(self.h))
        nv.call('DRS_LoadSettings', self.h)

    def close(self):
        if self.h:
            self.nv.raw('DRS_DestroySession', self.h)
            self.h = C.c_void_p()

    def profile_info(self, hp):
        p = PROFILE_V1(version=ver(PROFILE_V1, 1))
        self.nv.call('DRS_GetProfileInfo', self.h, hp, C.byref(p))
        return {'nome': text(p.profileName), 'predefinido': bool(p.isPredefined), 'apps': p.numOfApps,
                'opcoes': p.numOfSettings}

    def apps(self, hp, count):
        if not count:
            return []
        arr = (APP_V4 * count)()
        for a in arr:
            a.version = ver(APP_V4, 4)
        n = C.c_uint32(count)
        self.nv.call('DRS_EnumApplications', self.h, hp, C.c_uint32(0), C.byref(n), arr)
        out = []
        for a in arr[:n.value]:
            item = {'exe': text(a.appName), 'predefinido': bool(a.isPredefined)}
            if text(a.userFriendlyName):
                item['nome'] = text(a.userFriendlyName)
            if a.flags & 2 and text(a.commandLine):
                item['linha_de_comando'] = text(a.commandLine)
            if text(a.fileInFolder):
                item['arquivo_na_pasta'] = text(a.fileInFolder)
            out.append(item)
        return out

    def setting(self, hp, sid=SETTING):
        s = SETTING_V1(version=ver(SETTING_V1, 1))
        st = self.nv.call('DRS_GetSetting', self.h, hp, C.c_uint32(sid), C.byref(s), ok=(OK, SETTING_NOT_FOUND))
        if st == SETTING_NOT_FOUND:
            return None
        r = {'tipo': s.settingType, 'onde': LOCATIONS.get(s.settingLocation, s.settingLocation),
             'nome': text(s.settingName)}
        if s.settingType == 0:
            r['valor'] = f'0x{s.current.u32:08X}'
            if s.isPredefinedValid:
                r['predefinido'] = f'0x{s.predefined.u32:08X}'
        return r

    def profiles(self):
        n = C.c_uint32()
        self.nv.call('DRS_GetNumProfiles', self.h, C.byref(n))
        for i in range(n.value + 8):
            hp = C.c_void_p()
            st = self.nv.call('DRS_EnumProfiles', self.h, C.c_uint32(i), C.byref(hp), ok=(OK, END_ENUMERATION))
            if st == END_ENUMERATION:
                return
            yield hp

    def count(self):
        n = C.c_uint32()
        self.nv.call('DRS_GetNumProfiles', self.h, C.byref(n))
        return n.value

    def find_profile(self, name):
        hp = C.c_void_p()
        st = self.nv.call('DRS_FindProfileByName', self.h, ustr(name), C.byref(hp), ok=(OK, PROFILE_NOT_FOUND))
        return None if st == PROFILE_NOT_FOUND else hp

    def find_app(self, exe):
        hp = C.c_void_p()
        a = APP_V4(version=ver(APP_V4, 4))
        st = self.nv.call('DRS_FindApplicationByName', self.h, ustr(exe), C.byref(hp), C.byref(a),
                          ok=(OK, EXECUTABLE_NOT_FOUND))
        if st == EXECUTABLE_NOT_FOUND:
            return None
        info = self.profile_info(hp)
        return {'perfil': info['nome'], 'perfil_predefinido': info['predefinido'], 'exe_no_perfil': text(a.appName),
                'app_predefinido': bool(a.isPredefined), 'opcao_0x001ABC0F': self.setting(hp), 'handle': hp}

    def base(self):
        hp = C.c_void_p()
        self.nv.call('DRS_GetBaseProfile', self.h, C.byref(hp))
        return hp

    def global_profile(self):
        hp = C.c_void_p()
        self.nv.call('DRS_GetCurrentGlobalProfile', self.h, C.byref(hp))
        return hp


TARGETS = ['larp.exe', 'game_scarlett_master.exe', 'victory.exe', 'leonida.exe', 'leonida_sm.exe', 'darner.exe']
NEEDLES = ['scarlett', 'victory', 'larp', 'leonida', 'darner', 'gta', 'grand theft', 'rockstar']


def inspect(nv, s):
    drv, branch = nv.driver()
    out = {'quando': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'driver': drv,
           'ramo': branch, 'opcao': f'0x{SETTING:08X}'}
    name = USTR()
    st = nv.raw('DRS_GetSettingNameFromId', C.c_uint32(SETTING), C.byref(name))
    out['nome_no_driver'] = text(name) if st == OK else f'(sem nome: {st} {nv.message(st)})'
    vals = SETTING_VALUES(version=ver(SETTING_VALUES, 1))
    n = C.c_uint32(100)
    st = nv.raw('DRS_EnumAvailableSettingValues', C.c_uint32(SETTING), C.byref(n), C.byref(vals))
    if st == OK:
        out['valores_conhecidos'] = {'padrao': f'0x{vals.default.u32:08X}', 'tipo': vals.settingType,
                                     'lista': [f'0x{vals.values[i].u32:08X}' for i in range(n.value)]}
    else:
        out['valores_conhecidos'] = f'(o driver não lista: {st} {nv.message(st)})'
    out['perfil_base'] = s.setting(s.base())
    g = s.global_profile()
    out['perfil_global'] = {'nome': s.profile_info(g)['nome'], 'opcao': s.setting(g)}
    total = 0
    carrying, hist, user_profiles, matches = [], {}, [], []
    for hp in s.profiles():
        total += 1
        info = s.profile_info(hp)
        st_ = s.setting(hp)
        apps = None
        if st_ and st_['onde'] == 'perfil':
            apps = s.apps(hp, info['apps'])
            carrying.append({'perfil': info['nome'], 'predefinido': info['predefinido'], 'valor': st_.get('valor'),
                             'apps': [a['exe'] for a in apps][:6]})
            hist[st_.get('valor')] = hist.get(st_.get('valor'), 0) + 1
        if not info['predefinido']:
            apps = apps if apps is not None else s.apps(hp, info['apps'])
            user_profiles.append({'perfil': info['nome'], 'apps': [a['exe'] for a in apps], 'opcoes': info['opcoes']})
        low = info['nome'].lower()
        hit = any(k in low for k in NEEDLES)
        if info['apps'] and not hit:
            apps = apps if apps is not None else s.apps(hp, info['apps'])
            hit = any(any(k in a['exe'].lower() for k in NEEDLES) for a in apps)
        if hit:
            apps = apps if apps is not None else s.apps(hp, info['apps'])
            matches.append({'perfil': info['nome'], 'predefinido': info['predefinido'], 'apps': apps})
    out['perfis_no_banco'] = total
    out['perfis_que_definem_a_opcao'] = {'quantos': len(carrying), 'por_valor': hist,
                                         'lista': sorted(carrying, key=lambda c: c['perfil'].lower())}
    out['executaveis'] = {}
    for exe in TARGETS:
        f = s.find_app(exe)
        if f:
            f.pop('handle')
        out['executaveis'][exe] = f or 'em nenhum perfil (usa o global)'
    out['perfis_do_usuario'] = user_profiles
    out['perfis_com_nomes_parecidos'] = matches
    return out


def is_admin():
    try:
        return bool(C.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def write_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def cmd_inspect(args):
    nv = NvApi()
    s = Session(nv)
    try:
        data = inspect(nv, s)
    finally:
        s.close()
    text_out = json.dumps(data, ensure_ascii=False, indent=2)
    print(text_out)
    if args.json:
        write_json(args.json, data)


def cmd_export(args):
    target = os.path.abspath(args.saida)
    if os.path.exists(target):
        sys.exit(f'já existe: {target} (não sobrescrevo)')
    nv = NvApi()
    s = Session(nv)
    try:
        data = inspect(nv, s)
        nv.call('DRS_SaveSettingsToFile', s.h, ustr(target))
    finally:
        s.close()
    data['arquivo'] = target
    data['tamanho'] = os.path.getsize(target)
    write_json(target + '.json', data)
    print(f'banco de perfis exportado: {target} ({data["tamanho"]} bytes); inspeção em {target}.json')


def verify_ours(s, hp, exes, value):
    info = s.profile_info(hp)
    apps = sorted(a['exe'].lower() for a in s.apps(hp, info['apps']))
    st = s.setting(hp)
    problems = []
    if info['predefinido']:
        problems.append('o perfil é predefinido pelo driver')
    if apps != sorted(e.lower() for e in exes):
        problems.append(f'executáveis {apps}, esperados {sorted(exes)}')
    if info['opcoes'] != 1:
        problems.append(f'{info["opcoes"]} opções no perfil, esperada 1')
    if not st or st['onde'] != 'perfil' or st.get('valor') != f'0x{value:08X}':
        problems.append(f'opção 0x{SETTING:08X} = {st}, esperada 0x{value:08X} no próprio perfil')
    return info, problems


def cmd_apply(args):
    if not is_admin():
        sys.exit('aplicar precisa de um terminal de administrador (o banco de perfis do driver é do sistema).')
    reg = os.path.abspath(args.registro)
    if os.path.exists(reg):
        sys.exit(f'já existe um registro em {reg}: restaure antes ou use outro arquivo')
    value = int(args.valor, 0)
    exes = args.exe or ['larp.exe']
    if any(e.lower() in ('leonida.exe', 'leonida_sm.exe') for e in exes):
        sys.exit('leonida.exe é a Sant-VI: este teste não muda o perfil dela.')
    nv = NvApi()
    drv, _ = nv.driver()
    s = Session(nv)
    try:
        before_count = s.count()
        before_base = s.setting(s.base())
        g = s.global_profile()
        before_global = (s.profile_info(g)['nome'], s.setting(g))
        if s.find_profile(args.perfil):
            sys.exit(f'já existe um perfil chamado "{args.perfil}": nada foi feito')
        for exe in exes:
            f = s.find_app(exe)
            if f:
                sys.exit(f'{exe} já está no perfil "{f["perfil"]}": nada foi feito (este script não move executáveis)')
        p = PROFILE_V1(version=ver(PROFILE_V1, 1), profileName=ustr(args.perfil))
        hp = C.c_void_p()
        nv.call('DRS_CreateProfile', s.h, C.byref(p), C.byref(hp))
        for exe in exes:
            a = APP_V4(version=ver(APP_V4, 4), appName=ustr(exe), userFriendlyName=ustr('CNF (larp) - teste'))
            nv.call('DRS_CreateApplication', s.h, hp, C.byref(a))
        st = SETTING_V1(version=ver(SETTING_V1, 1), settingId=SETTING, settingType=0)
        st.current.u32 = value
        nv.call('DRS_SetSetting', s.h, hp, C.byref(st))
        info, problems = verify_ours(s, hp, exes, value)
        if s.count() != before_count + 1:
            problems.append(f'perfis: {s.count()} na sessão, esperados {before_count + 1}')
        if s.setting(s.base()) != before_base:
            problems.append('o perfil base mudou na sessão')
        g = s.global_profile()
        if (s.profile_info(g)['nome'], s.setting(g)) != before_global:
            problems.append('o perfil global mudou na sessão')
        for exe in exes:
            f = s.find_app(exe)
            if not f or f['perfil'] != args.perfil:
                problems.append(f'{exe} não ficou no perfil novo ({f and f["perfil"]})')
        if problems:
            sys.exit('conferência falhou, NADA foi salvo no driver: ' + '; '.join(problems))
        nv.call('DRS_SaveSettings', s.h)
    finally:
        s.close()
    s = Session(nv)
    try:
        hp = s.find_profile(args.perfil)
        if not hp:
            sys.exit('salvo, mas o perfil não aparece ao reler: confira com inspecionar')
        info, problems = verify_ours(s, hp, exes, value)
        after = {exe: (s.find_app(exe) or {}).get('perfil') for exe in exes}
    finally:
        s.close()
    record = {'acao': 'aplicado', 'quando': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
              'driver': drv, 'perfil': args.perfil, 'executaveis': exes, 'opcao': f'0x{SETTING:08X}',
              'valor': f'0x{value:08X}', 'perfis_antes': before_count, 'perfil_base_antes': before_base,
              'perfil_global_antes': before_global, 'relido': {'perfil': info, 'executaveis': after},
              'problemas_ao_reler': problems}
    write_json(reg, record)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    if problems:
        sys.exit('ATENÇÃO: o perfil foi salvo, mas a releitura achou: ' + '; '.join(problems))
    print(f'perfil "{args.perfil}" criado com {", ".join(exes)} e 0x{SETTING:08X}=0x{value:08X}. Registro: {reg}')


def cmd_restore(args):
    if not is_admin():
        sys.exit('restaurar precisa de um terminal de administrador.')
    reg = os.path.abspath(args.registro)
    with open(reg, encoding='utf-8') as f:
        record = json.load(f)
    if record.get('acao') != 'aplicado':
        sys.exit(f'o registro diz "{record.get("acao")}": nada a restaurar')
    name, exes, value = record['perfil'], record['executaveis'], int(record['valor'], 16)
    nv = NvApi()
    s = Session(nv)
    try:
        hp = s.find_profile(name)
        if not hp:
            sys.exit(f'o perfil "{name}" não existe mais: nada a apagar')
        before_count = s.count()
        info, problems = verify_ours(s, hp, exes, value)
        if problems and not args.forcar:
            sys.exit('o perfil não é mais exatamente o que aplicar criou, NADA foi apagado: ' + '; '.join(problems) +
                     ' (confira com inspecionar; --forcar apaga mesmo assim)')
        nv.call('DRS_DeleteProfile', s.h, hp)
        if s.find_profile(name) or s.count() != before_count - 1:
            sys.exit('a sessão não confirma a remoção, NADA foi salvo')
        nv.call('DRS_SaveSettings', s.h)
    finally:
        s.close()
    s = Session(nv)
    try:
        gone = s.find_profile(name) is None
        after = {exe: (s.find_app(exe) or {}).get('perfil') for exe in exes}
    finally:
        s.close()
    record.update({'acao': 'restaurado', 'restaurado_em': datetime.datetime.now().astimezone().isoformat(
        timespec='seconds'), 'perfil_removido': gone, 'executaveis_depois': after})
    write_json(reg, record)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    if not gone:
        sys.exit('ATENÇÃO: o perfil ainda aparece ao reler')
    print(f'perfil "{name}" removido; os executáveis voltaram a usar o perfil que o driver escolher: {after}')


def cmd_restore_db(args):
    if not is_admin():
        sys.exit('restaurar-banco precisa de um terminal de administrador.')
    path = os.path.abspath(args.arquivo)
    with open(path + '.json', encoding='utf-8') as f:
        meta = json.load(f)
    nv = NvApi()
    drv, _ = nv.driver()
    if drv != meta.get('driver'):
        sys.exit(f'o banco foi exportado com o driver {meta.get("driver")} e o atual é {drv}: não recarrego')
    s = Session(nv)
    try:
        nv.call('DRS_LoadSettingsFromFile', s.h, ustr(path))
        nv.call('DRS_SaveSettings', s.h)
    finally:
        s.close()
    print(f'banco de perfis recarregado de {path}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('inspecionar')
    a.add_argument('--json')
    a.set_defaults(fn=cmd_inspect)
    a = sub.add_parser('exportar')
    a.add_argument('--saida', required=True)
    a.set_defaults(fn=cmd_export)
    a = sub.add_parser('aplicar')
    a.add_argument('--registro', required=True)
    a.add_argument('--perfil', default=PROFILE_DEFAULT)
    a.add_argument('--exe', action='append')
    a.add_argument('--valor', default='0x40000000')
    a.set_defaults(fn=cmd_apply)
    a = sub.add_parser('restaurar')
    a.add_argument('--registro', required=True)
    a.add_argument('--forcar', action='store_true')
    a.set_defaults(fn=cmd_restore)
    a = sub.add_parser('restaurar-banco')
    a.add_argument('--arquivo', required=True)
    a.set_defaults(fn=cmd_restore_db)
    args = p.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
