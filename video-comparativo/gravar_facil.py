"""Assistente de 1 clique para gravar uma tomada do comparativo em S:\\Sant-VI-dev\\video-comparativo.

Nao altera builds, nao abre jogos e usa diretamente capture.py e sync.py.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent
BUILDS_JSON = ROOT / "builds.json"

LOG_ROOTS = {
    "sant": Path(r"C:\Sant-VI-dev\Sant-VI-Next\logs"),
    "minixs": Path(r"C:\Sant-VI-dev\MiniXS-2.2.0-rc.8\logs"),
    "clancy": Path(r"C:\Sant-VI-dev\Clancy-1.8.4\logs"),
}

CONFLICT_PROCS = [
    ("NVIDIA Overlay.exe", "Overlay / Replay Instantaneo da NVIDIA (pode gastar VRAM nos 8 GB)"),
    ("MSIAfterburner.exe", "MSI Afterburner (polling de sensores pode causar micro-stutter)"),
    ("RTSS.exe", "RivaTuner Statistics Server (hook D3D12 / overlay)"),
]

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
SW_RESTORE = 9
STD_INPUT_HANDLE = -10
ENABLE_QUICK_EDIT_MODE = 0x0040
ENABLE_EXTENDED_FLAGS = 0x0080
CREATE_NO_WINDOW = 0x08000000


def disable_quick_edit():
    """Prevent accidental clicks in the console window from freezing the script."""
    try:
        h = kernel32.GetStdHandle(STD_INPUT_HANDLE)
        mode = wintypes.DWORD()
        if kernel32.GetConsoleMode(h, ctypes.byref(mode)):
            new_mode = (mode.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS
            kernel32.SetConsoleMode(h, new_mode)
    except Exception:
        pass


def qpc_now() -> int:
    x = ctypes.c_longlong()
    kernel32.QueryPerformanceCounter(ctypes.byref(x))
    return x.value


def wait_for_video_frames(run_folder: Path, cap_proc, min_frames: int = 30, timeout_s: float = 20.0) -> bool:
    """Wait until FFmpeg has actually encoded frames (checked via ffmpeg.log/pts.txt) before pre slate."""
    import re
    flog = run_folder / "ffmpeg.log"
    pts_file = run_folder / "pts.txt"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if cap_proc.poll() is not None:
            return False
        if flog.is_file():
            try:
                txt = flog.read_text(encoding="utf-8", errors="replace")
                nums = re.findall(r"frame=\s*(\d+)", txt)
                if nums and int(nums[-1]) >= min_frames:
                    return True
            except OSError:
                pass
        if pts_file.is_file():
            try:
                if len(pts_file.read_text(encoding="utf-8", errors="replace").splitlines()) >= min_frames:
                    return True
            except OSError:
                pass
        time.sleep(0.15)
    return False


def verify_slates_in_video(run_folder: Path):
    """Check immediately after capture if both pre and post slates fell inside capture.mkv."""
    try:
        clk = json.loads((run_folder / "clock.json").read_text(encoding="utf-8"))
        hz, q0 = clk["hz"], clk["q0"]
        pts_lines = (run_folder / "pts.txt").read_text(encoding="utf-8").splitlines()
        if not pts_lines:
            print("  [AVISO] pts.txt vazio!")
            return
        t_first = int(pts_lines[0].split()[1]) / 1000.0
        t_last = int(pts_lines[-1].split()[1]) / 1000.0
        ok = True
        for name in ("pre", "post"):
            p = run_folder / f"{name}.json"
            if not p.is_file():
                print(f"  [AVISO] Claquete '{name}' nao foi gravada!")
                ok = False
                continue
            vals = [(x - q0) / hz for x in json.loads(p.read_text(encoding="utf-8"))]
            inside = (t_first + 0.1) <= vals[0] and vals[-1] <= (t_last - 0.1)
            status = "OK (dentro do video)" if inside else "FORA DO VIDEO!"
            print(f"  Claquete {name:4s}: {vals[0]:.2f}s..{vals[-1]:.2f}s vs video {t_first:.2f}s..{t_last:.2f}s -> {status}")
            if not inside:
                ok = False
        if ok:
            print("  [OK] Sincronismo pre/post 100% capturado dentro do video!")
    except Exception as ex:
        print(f"  [aviso] Nao foi possivel verificar claquetes: {ex}")


def load_builds():
    return json.loads(BUILDS_JSON.read_text(encoding="utf-8"))["builds"]


def list_processes():
    """Return list of (image_name, pid) using CSV tasklist decoded safely."""
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True)
    out = (r.stdout or b"").decode("oem", errors="replace")
    procs = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith('"'):
            continue
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[1].isdigit():
            procs.append((parts[0], int(parts[1])))
    return procs


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def detect_running_build(builds):
    procs = list_processes()
    found = []
    for b in builds:
        names = {b["exe"].casefold()}
        if b["id"] == "sant":
            names.update(("santvi.exe", "vodka.exe"))
        for img, pid in procs:
            if img.casefold() in names:
                found.append(({**b, "exe": img}, pid))
    return found, procs


def next_run_id(build_id: str, prefix: str) -> str:
    base = ROOT / "runs" / build_id
    for idx in range(1, 100):
        cand = f"{prefix}{idx:02d}"
        if not (base / cand).exists():
            return cand
    raise RuntimeError(f"Muitas tomadas ja existem em {base}")


def focus_pid_window(pid: int):
    """Bring the main visible window of a given PID to foreground (best effort)."""
    target_hwnd = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        wpid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid:
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                target_hwnd.append(hwnd)
                return False
        return True

    user32.EnumWindows(cb, 0)
    if target_hwnd:
        hwnd = target_hwnd[0]
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)


def lift_slate_window(title: str, stop_ev: threading.Event):
    """Ensure Tkinter sync slate stays topmost above borderless fullscreen games."""
    while not stop_ev.is_set():
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            user32.SetWindowPos(
                hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
            )
            user32.SetForegroundWindow(hwnd)
            return
        time.sleep(0.05)


def run_slate(take_id: str, pos: str):
    title = f"Sincronismo \u2022 {pos}"
    stop_ev = threading.Event()
    t = threading.Thread(target=lift_slate_window, args=(title, stop_ev), daemon=True)
    t.start()
    try:
        res = subprocess.run(
            [sys.executable, "-B", str(ROOT / "sync.py"), take_id, pos],
            cwd=ROOT,
            creationflags=CREATE_NO_WINDOW,
        )
        return res.returncode == 0
    finally:
        stop_ev.set()
        t.join(timeout=1)


def copy_latest_game_logs(build_id: str, run_folder: Path):
    lroot = LOG_ROOTS.get(build_id)
    if not lroot or not lroot.is_dir():
        print(f"  [aviso] Pasta de logs automatica nao cadastrada para '{build_id}'. Copie play.log/play.err manualmente para {run_folder}.")
        return
    subdirs = sorted([p for p in lroot.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime)
    if not subdirs:
        print(f"  [aviso] Nenhuma sessao encontrada em {lroot}.")
        return
    latest = subdirs[-1]
    copied = []
    for fn in ("play.log", "play.err", "config.json"):
        src = latest / fn
        if src.is_file():
            shutil.copy2(src, run_folder / fn)
            copied.append(fn)
    print(f"  Logs copiados de {latest.name} -> {run_folder} ({', '.join(copied)})")


def wait_until_closed(exe_name: str):
    while True:
        procs = list_processes()
        if not any(img.lower() == exe_name.lower() for img, _ in procs):
            return
        print(f"\n  {exe_name} ainda esta aberto. Feche o jogo e aperte ENTER...")
        input()


def main():
    disable_quick_edit()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["video", "baseline"], default=None)
    ap.add_argument("--run", default=None)
    ap.add_argument("--seconds", type=int, default=110)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    builds = load_builds()
    print("============================================================")
    print("  GRAVADOR FACIL - VIDEO COMPARATIVO (S:\\Sant-VI-dev)")
    print("============================================================")

    if not is_admin():
        print("[AVISO] Voce nao esta rodando como Administrador.")
        print("        O PresentMon (ETW) pode falhar sem permissao de Admin.")
        print("        Se falhar, clique com botao direito em 'Gravar Tomada.cmd' -> Executar como administrador.\n")

    found, procs = detect_running_build(builds)
    if args.dry_run:
        print("[dry-run] Builds reconhecidas:", [f"{b['id']} ({b['exe']})" for b in builds])
        print("[dry-run] Jogos abertos agora:", [(b["id"], pid) for b, pid in found])
        for b in builds:
            print(
                f"  - {b['id']:7s}: proxima video={next_run_id(b['id'], 'r')} | "
                f"proxima baseline={next_run_id(b['id'], 'a')} | "
                f"logs_dir={'OK' if LOG_ROOTS.get(b['id'], Path()).is_dir() else 'N/A'}"
            )
        conflicts = [name for name, _ in CONFLICT_PROCS if any(i.lower() == name.lower() for i, _ in procs)]
        print("[dry-run] Processos de overlay/sensor ativos:", conflicts or "nenhum")
        return 0

    if len(found) == 0:
        print("\n[ERRO] Nenhum jogo da bancada esta aberto agora.")
        print("Passo 1: Abra primeiro a build pelo .cmd dela e carregue o save (seed v33).")
        print("Passo 2: Espere ~30 segundos parado na rua e rode 'Gravar Tomada.cmd' novamente.")
        return 1
    if len(found) > 1:
        print("\n[ERRO] Mais de uma build aberta ao mesmo tempo:", [(b["id"], pid) for b, pid in found])
        print("Feche as outras builds e deixe apenas UMA aberta.")
        return 1

    build, pid = found[0]
    print(f"\nBuild detectada: {build['name']} {build.get('version', '')} ({build['id']})  |  PID: {pid}")

    # Warn on conflicting overlays/sensors
    active_conflicts = []
    for pname, desc in CONFLICT_PROCS:
        if any(img.lower() == pname.lower() for img, _ in procs):
            active_conflicts.append((pname, desc))
    if active_conflicts:
        print("\n[ATENCAO] Processos em aberto que podem interferir nos 8 GB de VRAM / frametime:")
        for pname, desc in active_conflicts:
            print(f"  - {pname}: {desc}")
        ans = input("Deseja continuar mesmo assim? (s/N): ").strip().lower()
        if ans != "s":
            print("Cancelado. Desative/feche os itens acima e rode novamente.")
            return 0

    # Choose mode
    mode = args.mode
    if not mode:
        print("\nEscolha o tipo de tomada:")
        print("  [1] Gravar VIDEO + Telemetria (tomada normal para o video)")
        print("  [2] Controle SEM video (so medir FPS/VRAM - piloto A vs B)")
        choice = input("Digite 1 ou 2 (padrao 1): ").strip()
        mode = "baseline" if choice == "2" else "video"

    prefix = "a" if mode == "baseline" else "r"
    run_id = args.run or next_run_id(build["id"], prefix)
    take_id = f"{build['id']}/{run_id}"
    run_folder = ROOT / "runs" / build["id"] / run_id

    print(f"\nTomada selecionada: {take_id}  |  modo: {mode}  |  duracao: {args.seconds} s")
    print(f"Destino: {run_folder}")
    print("\nResumo do que vai acontecer agora:")
    if mode == "video":
        print("  1) A claquete INICIAL vai piscar branco/preto 4x na tela (nao mexa).")
        print("  2) O jogo volta para a frente automaticamente.")
        print("  3) Aos 25 s: 1o APITO (agudo) -> comece a ANDAR PRA FRENTE (sem correr, sem girar a camera).")
        print("  4) Aos 85 s: 2o APITO (grave) -> ande +2 s e PARE.")
        print("  5) Aos 93 s: a claquete FINAL pisca sozinha e a gravacao fecha aos 110 s.")
    else:
        print("  1) O jogo volta para a frente automaticamente (sem gravacao de video).")
        print("  2) Aos 25 s: 1o APITO (agudo) -> comece a ANDAR PRA FRENTE (sem correr, sem girar a camera).")
        print("  3) Aos 85 s: 2o APITO (grave) -> ande +2 s e PARE.")
        print("  4) A coleta termina sozinha aos 110 s.")

    input("\nQuando o personagem estiver pronto na rua (parado ~30 s), aperte ENTER para iniciar...")

    cap_cmd = [
        sys.executable, "-B", str(ROOT / "capture.py"),
        build["id"], run_id,
        "--pid", str(pid),
        "--seconds", str(args.seconds),
        "--mode", mode,
        "--record",
    ]
    print("\n[1/4] Iniciando captura + PresentMon + sensores...")
    cap = subprocess.Popen(cap_cmd, cwd=ROOT)

    try:
        # Wait for clock.json so we synchronize against capture.py's exact QPC q0
        clk_file = run_folder / "clock.json"
        deadline_clk = time.monotonic() + 15.0
        while not clk_file.is_file() and time.monotonic() < deadline_clk:
            if cap.poll() is not None:
                break
            time.sleep(0.1)
        if cap.poll() is not None or not clk_file.is_file():
            print(f"\n[ERRO] capture.py encerrou cedo (codigo {cap.returncode}). Veja pm.log/ffmpeg.log em {run_folder}.")
            return 1
        clk = json.loads(clk_file.read_text(encoding="utf-8"))
        q0, hz = clk["q0"], clk["hz"]

        if mode == "video":
            print("[2/4] Aguardando FFmpeg comecar a gravar quadros antes da claquete inicial...")
            if not wait_for_video_frames(run_folder, cap, min_frames=30, timeout_s=20.0):
                print(f"[ERRO] FFmpeg nao iniciou gravacao de quadros a tempo. Veja {run_folder}\\ffmpeg.log.")
                cap.wait()
                return 1
            time.sleep(0.3)
            print("      Exibindo claquete INICIAL (pre)...")
            if not run_slate(take_id, "pre"):
                print("[ERRO] Falha na claquete inicial.")
                cap.wait()
                return 1
        else:
            print("[2/4] Modo baseline (sem claquete de video).")

        print("[3/4] Trazendo o jogo para frente... Aguarde o 1o APITO (25 s) para andar e o 2o APITO (85 s) para parar!")
        focus_pid_window(pid)

        if mode == "video":
            # Trigger post slate at 91s from capture.py's exact q0 (6s after 85s stop beep, ~19s before 110s end)
            post_target_s = min(args.seconds - 18.0, 91.0)
            while (qpc_now() - q0) / hz < post_target_s:
                if cap.poll() is not None:
                    break
                time.sleep(0.15)
            if cap.poll() is None:
                print(f"\n[4/4] Exibindo claquete FINAL (post) aos {(qpc_now() - q0) / hz:.1f}s...")
                run_slate(take_id, "post")
        else:
            print("[4/4] Aguardando termino da coleta (110 s)...")

        rc = cap.wait()
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuario.")
        cap.wait()
        return 1

    if rc != 0:
        print(f"\n[ERRO] A gravacao terminou com codigo {rc}. Confira {run_folder}\\pm.log e ffmpeg.log.")
        return rc

    print(f"\n[OK] Tomada {take_id} gravada com sucesso em {run_folder}!")
    if mode == "video":
        verify_slates_in_video(run_folder)
    print(f"\nAgora FECHE o jogo ({build['exe']}) e aperte ENTER aqui para eu copiar os logs da sessao.")
    input()
    wait_until_closed(build["exe"])
    copy_latest_game_logs(build["id"], run_folder)
    print("\nTUDO PRONTO para esta tomada!")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        sys.exit(1)
