import json
import re
import statistics
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso-r2")
CRIT4 = {
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
}

CREATE_RE = re.compile(
    r"S3 create\s+key=([0-9a-f]+)\s+base=([0-9a-f]+)\s+quad=(true|false)\s+compute=(true|false)\s+"
    r"ahead=(true|false)\s+us=(\d+)\s+cached_us=(\d+)\s+cold_us=(\d+)\s+rejected=(\d+)\s+ready=(true|false)"
)
ISSUED_RE = re.compile(
    r"resident work issued before menu release\s+listed=(\d+)\s+matched=(\d+)\s+missing=(\d+)\s+compute=(\d+)\s+graphics=(\d+)\s+quad=(\d+)\s+ms=(\d+)"
)
MANIFEST_RE = re.compile(r"pipeline warm manifest: loaded.*entries=(\d+)\s+mode=(\w+)\s+ms=(\d+)")
DONE_RE = re.compile(r"BENCH34 DONE wait_ms=(\d+) save_ms=(\d+) total_ms=(\d+)")


def parse_log(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    creates = []
    for m in CREATE_RE.finditer(text):
        creates.append(
            dict(
                key=m.group(1),
                base=m.group(2),
                quad=m.group(3) == "true",
                compute=m.group(4) == "true",
                ahead=m.group(5) == "true",
                us=int(m.group(6)),
                cached_us=int(m.group(7)),
                cold_us=int(m.group(8)),
                rejected=int(m.group(9)),
                ready=m.group(10) == "true",
            )
        )
    im = ISSUED_RE.search(text)
    issued = (
        dict(
            listed=int(im.group(1)),
            matched=int(im.group(2)),
            missing=int(im.group(3)),
            compute=int(im.group(4)),
            graphics=int(im.group(5)),
            quad=int(im.group(6)),
            dispatch_ms=int(im.group(7)),
        )
        if im
        else None
    )
    dm = DONE_RE.search(text)
    done = dict(wait_ms=int(dm.group(1)), save_ms=int(dm.group(2)), total_ms=int(dm.group(3))) if dm else None

    us_ms = [c["us"] / 1000.0 for c in creates]
    cold_ms = [c["cold_us"] / 1000.0 for c in creates if c["cold_us"] > 0]
    cached_ms = [c["cached_us"] / 1000.0 for c in creates if c["cached_us"] > 0]
    crit_details = {
        c["base"][:8]: dict(
            base=c["base"],
            quad=c["quad"],
            ms=round(c["us"] / 1000.0, 2),
            cold_ms=round(c["cold_us"] / 1000.0, 2),
            cached_ms=round(c["cached_us"] / 1000.0, 2),
            rejected=c["rejected"],
            ready=c["ready"],
        )
        for c in creates
        if c["base"] in CRIT4 and not c["quad"]
    }
    mm = MANIFEST_RE.search(text)
    manifest_loaded = dict(entries=int(mm.group(1)), mode=mm.group(2), ms=int(mm.group(3))) if mm else None
    return dict(
        issued=issued,
        manifest_loaded=manifest_loaded,
        done=done,
        s3_create_logged_ge20ms=len(creates),
        ready_true=sum(1 for c in creates if c["ready"]),
        ready_false=sum(1 for c in creates if not c["ready"]),
        rejected_total=sum(c["rejected"] for c in creates),
        with_cold_compile=len(cold_ms),
        with_cached_blob=len(cached_ms),
        us_ms_median=round(statistics.median(us_ms), 2) if us_ms else 0.0,
        us_ms_max=round(max(us_ms), 2) if us_ms else 0.0,
        cold_ms_sum=round(sum(cold_ms), 1),
        cached_ms_sum=round(sum(cached_ms), 1),
        critical_4_logged=crit_details,
    )


def main():
    meta = json.loads((W / "evidence/bench34-run-meta.json").read_text(encoding="utf-8-sig"))
    p1 = parse_log(W / "logs/bench34-delta-pass1-cold.log")
    p2 = parse_log(W / "logs/bench34-delta-pass2-warm.log")
    out = dict(
        note=(
            "Historical-trained diagnostic D3D12 bench (exact 34 base+quad delta recipes from "
            "investigacao-30/resident-34.s3 over baseline resident.s3) executed through the real "
            "larp-gpu D3D12CreateDevice/HostPipeline/shader_replace/blobs route in a disposable "
            "cache on S:. Not unseen-route validation."
        ),
        meta=meta,
        pass1_cold_disposable=p1,
        pass2_warm_disposable=p2,
    )
    (W / "evidence/bench34-summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
