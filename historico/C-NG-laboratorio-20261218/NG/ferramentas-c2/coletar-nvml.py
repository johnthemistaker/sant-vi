"""Coleta NVML por PID, somente com a DLL instalada pelo driver."""
import argparse
from contextlib import contextmanager
import csv
import ctypes as C
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time

U32 = C.c_uint
U64 = C.c_ulonglong
DEVICE = C.c_void_p


class Utilization(C.Structure):
    _fields_ = [("gpu", U32), ("memory", U32)]


class Memory(C.Structure):
    _fields_ = [("total", U64), ("free", U64), ("used", U64)]


def bind(dll, name, result, *arguments):
    method = getattr(dll, name)
    method.restype = result
    method.argtypes = arguments
    return method


@contextmanager
def target_process(kernel, pid):
    open_process = bind(kernel, "OpenProcess", C.c_void_p, U32, C.c_int, U32)
    wait = bind(kernel, "WaitForSingleObject", U32, C.c_void_p, U32)
    close = bind(kernel, "CloseHandle", C.c_int, C.c_void_p)
    handle = open_process(0x00100000, 0, pid)  # SYNCHRONIZE
    if not handle:
        raise C.WinError(C.get_last_error())

    def exited(timeout_ms):
        result = wait(handle, timeout_ms)
        if result not in (0, 258):
            raise C.WinError(C.get_last_error())
        return result == 0

    try:
        yield exited
    finally:
        close(handle)


def resolve_gpu(dll, selector):
    device = DEVICE()
    if selector:
        if re.fullmatch(r"GPU-[0-9a-f-]+", selector, re.IGNORECASE):
            method = "nvmlDeviceGetHandleByUUID"
        elif re.fullmatch(r"(?:[0-9a-f]{4}(?:[0-9a-f]{4})?:)?[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]", selector, re.IGNORECASE):
            method = "nvmlDeviceGetHandleByPciBusId_v2"
        else:
            raise ValueError("Use UUID GPU-… ou endereço PCI [domínio:]barramento:dispositivo.função.")
        if bind(dll, method, C.c_int, C.c_char_p, C.POINTER(DEVICE))(selector.encode("ascii"), C.byref(device)):
            raise ValueError(f"NVML não resolveu a GPU {selector}.")
    else:
        count = U32()
        if bind(dll, "nvmlDeviceGetCount_v2", C.c_int, C.POINTER(U32))(C.byref(count)) or count.value != 1:
            raise ValueError("Informe --gpu por UUID ou PCI quando a seleção não for unívoca.")
        if bind(dll, "nvmlDeviceGetHandleByIndex_v2", C.c_int, U32, C.POINTER(DEVICE))(0, C.byref(device)):
            raise RuntimeError("NVML não abriu a GPU única.")
    return device


# name, API symbol(s), output type and optional enum selector.
QUERIES = (
    ("util", ("nvmlDeviceGetUtilizationRates",), Utilization, ()),
    ("vram", ("nvmlDeviceGetMemoryInfo",), Memory, ()),
    ("graphics_mhz", ("nvmlDeviceGetClockInfo",), U32, (0,)),
    ("sm_mhz", ("nvmlDeviceGetClockInfo",), U32, (1,)),
    ("memory_mhz", ("nvmlDeviceGetClockInfo",), U32, (2,)),
    ("power_mw", ("nvmlDeviceGetPowerUsage",), U32, ()),
    ("temperature_c", ("nvmlDeviceGetTemperature",), U32, (0,)),
    ("pstate", ("nvmlDeviceGetPerformanceState",), U32, ()),
    ("clock_reasons_hex", ("nvmlDeviceGetCurrentClocksEventReasons", "nvmlDeviceGetCurrentClocksThrottleReasons"), U64, ()),
    ("pcie_tx_kb_s", ("nvmlDeviceGetPcieThroughput",), U32, (0,)),
    ("pcie_rx_kb_s", ("nvmlDeviceGetPcieThroughput",), U32, (1,)),
    ("pcie_gen", ("nvmlDeviceGetCurrPcieLinkGeneration",), U32, ()),
    ("pcie_width", ("nvmlDeviceGetCurrPcieLinkWidth",), U32, ()),
)

COLUMNS = (
    "utc", "qpc", "pid", "gpu_uuid", "gpu_pct", "memory_util_pct", "vram_used_bytes", "vram_total_bytes",
    *(q[0] for q in QUERIES[2:]), "terminal", "errors",
)


def make_queries(dll):
    for name, symbols, typ, args in QUERIES:
        api = next((sym for sym in symbols if hasattr(dll, sym)), None)
        call = bind(dll, api, C.c_int, DEVICE, *([U32] * len(args)), C.POINTER(typ)) if api else None
        yield name, call, typ(), args


def sample(device, queries):
    values = {}
    problems = []
    for name, call, output, args in queries:
        status = call(device, *args, C.byref(output)) if call else "missing_api"
        if status != 0:
            problems.append(f"{name}={status}")
        elif isinstance(output, Utilization):
            values.update(gpu_pct=output.gpu, memory_util_pct=output.memory)
        elif isinstance(output, Memory):
            values.update(vram_used_bytes=output.used, vram_total_bytes=output.total)
        elif name == "clock_reasons_hex":
            values[name] = f"0x{output.value:016x}"
        else:
            values[name] = output.value
    values["errors"] = ";".join(problems)
    return values


def stamp(qpc):
    tick = C.c_longlong()
    if not qpc(C.byref(tick)):
        raise RuntimeError("QueryPerformanceCounter falhou.")
    return {"qpc": tick.value, "utc": datetime.now(timezone.utc).isoformat()}


def collect(args, kernel, dll, device):
    get_uuid = bind(dll, "nvmlDeviceGetUUID", C.c_int, DEVICE, C.POINTER(C.c_char), U32)
    uuid = C.create_string_buffer(96)
    if get_uuid(device, uuid, len(uuid)):
        raise RuntimeError("NVML não identificou o UUID da GPU.")
    gpu_uuid = uuid.value.decode("ascii")
    driver = C.create_string_buffer(96)
    get_driver = bind(dll, "nvmlSystemGetDriverVersion", C.c_int, C.POINTER(C.c_char), U32)
    driver_version = driver.value.decode("ascii") if get_driver(driver, len(driver)) == 0 else None
    qpc = bind(kernel, "QueryPerformanceCounter", C.c_int, C.POINTER(C.c_longlong))
    queries = list(make_queries(dll))
    with target_process(kernel, args.pid) as exited, args.csv.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        count = usable = 0
        poll_ns = max_poll_ns = 0
        start, cpu_start = time.perf_counter(), time.process_time()
        deadline = start
        while True:
            terminal = "pid_exit" if exited(0) else "stop_file" if args.stop_file.exists() else ""
            if terminal or time.perf_counter() >= deadline:
                row = stamp(qpc)
                before = time.perf_counter_ns()
                values = sample(device, queries)
                writer.writerow(dict(row, pid=args.pid, gpu_uuid=gpu_uuid, terminal=terminal, **values))
                stream.flush()
                elapsed_ns = time.perf_counter_ns() - before
                poll_ns += elapsed_ns
                max_poll_ns = max(max_poll_ns, elapsed_ns)
                count += 1
                usable += int("gpu_pct" in values and "vram_used_bytes" in values)
                if terminal:
                    os.fsync(stream.fileno())
                    break
                deadline = max(deadline + args.interval, time.perf_counter())
            timeout_ms = max(1, min(100, round((deadline - time.perf_counter()) * 1000)))
            exited(timeout_ms)
        wall, cpu = time.perf_counter() - start, time.process_time() - cpu_start
    return dict(rows=count, usable=usable, terminal=terminal, last_qpc=row["qpc"], gpu_uuid=gpu_uuid,
                driver_version=driver_version,
                wall_s=wall, cpu_s=cpu, cpu_pct_one_core=100 * cpu / wall,
                poll_mean_ms=poll_ns / count / 1e6, poll_max_ms=max_poll_ns / 1e6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--gpu", help="UUID ou endereço PCI. Autodetecta somente GPU NVIDIA única.")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--status", type=Path, required=True)
    args = parser.parse_args()
    if not 0.1 <= args.interval <= 60 or not 0 < args.pid < 2**32:
        parser.error("PID inválido ou intervalo fora de 0,1 a 60 segundos.")
    kernel = C.WinDLL("kernel32.dll", use_last_error=True)
    system = C.create_unicode_buffer(32768)
    length = bind(kernel, "GetSystemDirectoryW", U32, C.c_wchar_p, U32)(system, len(system))
    if not 0 < length < len(system):
        raise C.WinError(C.get_last_error())
    dll = C.CDLL(str(Path(system.value) / "nvml.dll"))
    result = bind(dll, "nvmlInit_v2", C.c_int)()
    if result:
        raise RuntimeError(f"nvmlInit_v2 retornou {result}.")
    try:
        report = collect(args, kernel, dll, resolve_gpu(dll, args.gpu))
    finally:
        if bind(dll, "nvmlShutdown", C.c_int)():
            raise RuntimeError("nvmlShutdown falhou.")
    with args.status.open("x", encoding="utf-8") as status:
        json.dump(report, status, indent=2)
    return 0 if report["usable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
