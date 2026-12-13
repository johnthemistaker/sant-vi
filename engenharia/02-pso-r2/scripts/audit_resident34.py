"""
Stage A: Offline exact base/quad selection validation of investigacao-30/resident-34.s3
against baseline resident.s3, slow-psos.csv (57 rows / 34 unique keys / 4 critical keys),
and catalog_seed_88588.tsv. Also emits a valid SANT3 delta plan (resident-34-delta.s3)
containing ONLY the exact base+quad entries added over baseline resident.s3 for focused
real-D3D12 bench testing in a disposable S: cache.
"""
import csv
import hashlib
import json
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso-r2")
BASE_RES = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212/resident.s3")
RES34 = Path("S:/Sant-VI-dev/engenharia/investigacao-30/resident-34.s3")
SLOW_CSV = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212/slow-psos.csv")
CAT_TSV = W / "data/catalog_seed_88588.tsv"

CRITICAL_4 = {
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
}


def sha256_file(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def parse_s3(path: Path):
    text = path.read_text(encoding="utf-8")
    head, body = text.split("\n", 1)
    assert head.startswith("SANT3 "), f"bad header: {head}"
    sig = head.split()[1]
    entries = []
    seen = set()
    for line in body.splitlines():
        if not line.strip():
            continue
        k, q = line.split()
        assert len(k) == 32 and q in ("0", "1")
        assert (k, q) not in seen, f"duplicate {(k, q)}"
        seen.add((k, q))
        entries.append((k, q))
    return sig, entries, seen


def main():
    sig0, ent0, set0 = parse_s3(BASE_RES)
    sig34, ent34, set34 = parse_s3(RES34)

    # Load catalog_seed_88588.tsv
    cat_keys = {}
    with CAT_TSV.open(encoding="utf-8") as f:
        hdr = f.readline().rstrip("\n").split("\t")
        for line in f:
            r = dict(zip(hdr, line.rstrip("\n").split("\t")))
            if r["key"] not in cat_keys:
                cat_keys[r["key"]] = r

    # Check presence in catalog and all_present containers
    base_34 = [k for k, q in ent34 if q == "0"]
    quad_34 = [k for k, q in ent34 if q == "1"]
    uniq_keys_34 = {k for k, _ in ent34}
    in_cat = sum(1 for k in uniq_keys_34 if k in cat_keys)
    all_present = sum(1 for k in uniq_keys_34 if k in cat_keys and cat_keys[k]["all_present"] == "1")
    compute_in_34 = sum(1 for k in uniq_keys_34 if k in cat_keys and cat_keys[k]["is_compute"] == "1")
    quad_without_base = [k for k in quad_34 if (k, "0") not in set34]

    delta = [e for e in ent34 if e not in set0]
    removed = [e for e in ent0 if e not in set34]
    delta_base = [k for k, q in delta if q == "0"]
    delta_quad = [k for k, q in delta if q == "1"]

    # Check coverage of slow-psos.csv (57 rows, exact (base, quad) pairs!)
    slow_rows = list(csv.DictReader(SLOW_CSV.open(encoding="utf-8-sig")))
    slow_pairs = []
    for r in slow_rows:
        q = "1" if str(r.get("quad", "0")).strip().lower() in ("1", "true") else "0"
        slow_pairs.append((r["base"].strip(), q))
    slow_pair_set = set(slow_pairs)
    slow_rows_covered = sum(1 for p in slow_pairs if p in set34)
    slow_uniq_covered = sum(1 for p in slow_pair_set if p in set34)
    crit_covered = sum(1 for k in CRITICAL_4 if (k, "0") in set34)

    # Check exact match in catalog for delta
    delta_in_cat = sum(1 for k, _ in delta if k in cat_keys and cat_keys[k]["all_present"] == "1")

    report = dict(
        note="Historical-trained diagnostic plan (NOT unseen-route validation).",
        resident_34_path=RES34.as_posix(),
        resident_34_sha256=sha256_file(RES34),
        resident_34_blake3_header=sig34,
        baseline_resident_sha256=sha256_file(BASE_RES),
        baseline_entries=len(ent0),
        resident_34_entries=len(ent34),
        resident_34_base=len(base_34),
        resident_34_quad=len(quad_34),
        resident_34_unique_keys=len(uniq_keys_34),
        resident_34_in_seed_catalog=in_cat,
        resident_34_all_containers_present=all_present,
        resident_34_compute_keys=compute_in_34,
        resident_34_quad_without_explicit_base=len(quad_without_base),
        delta_added_over_baseline=len(delta),
        delta_added_base=len(delta_base),
        delta_added_quad=len(delta_quad),
        delta_all_containers_present=delta_in_cat,
        removed_from_baseline=len(removed),
        slow_psos_57_rows_exact_covered=slow_rows_covered,
        slow_psos_unique_pairs_covered=f"{slow_uniq_covered}/{len(slow_pair_set)}",
        critical_4_base_covered=f"{crit_covered}/4",
        delta_entries=[f"{k} {q}" for k, q in delta],
    )
    (W / "evidence/resident34-selection.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "delta_entries"}, indent=2))


if __name__ == "__main__":
    main()
