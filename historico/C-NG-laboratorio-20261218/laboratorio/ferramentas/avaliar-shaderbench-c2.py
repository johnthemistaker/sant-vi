"""Valida a paridade de um replay de seis alvos a partir do stdout e do meta do shaderbench."""
import argparse
import json
import re
from pathlib import Path


HEADER = re.compile(r"^\s*version\s+ms a draw\s+against first\s+iqr\s+output against (\S+)\s*$")
ROW = re.compile(r"^\s*(\S+)\s+(\d+\.\d+)\s+(?:-|[+-]\d+\.\d+ %)\s+(\d+\.\d+)%\s+(.+?)\s*$")
TARGET = re.compile(r"target (\d+): (\d+) pixels:")
COVERAGE = re.compile(r": (\d+) pixels in (\d+) quads \((\d+) whole\).*?: (\d+) pixels a draw;")


def assess(stdout, metadata, expected_reference, expected_candidate):
    target_lines = [line.split() for line in metadata.splitlines() if line.startswith("targets ")]
    if len(target_lines) != 1 or len(target_lines[0]) != 8 or target_lines[0][1] != "6":
        raise ValueError("metadados precisam declarar seis formatos de alvo")
    formats = [int(value) for value in target_lines[0][2:]]
    if any(value <= 0 for value in formats):
        raise ValueError("formato inválido em metadados")
    coverage = COVERAGE.findall(stdout)
    if len(coverage) != 1:
        raise ValueError("cobertura do replay ausente ou ambígua")
    pixels, quads, whole_quads, shaded_per_draw = map(int, coverage[0])
    if not min(pixels, whole_quads, shaded_per_draw) or whole_quads > quads:
        raise ValueError("cobertura insuficiente para o teste")
    lines = stdout.splitlines()
    headers = [(i, match[1]) for i, line in enumerate(lines) if (match := HEADER.fullmatch(line))]
    if len(headers) != 1 or headers[0][1] != expected_reference:
        raise ValueError("tabela ou versão de referência inesperada")
    rows = [ROW.fullmatch(line) for line in lines[headers[0][0] + 1:] if line.strip()]
    if len(rows) != 2 or any(row is None for row in rows):
        raise ValueError("esperava uma tabela completa com dois braços")
    base, candidate = rows
    if base[1] != expected_reference or base[4] != "-" or candidate[1] != expected_candidate:
        raise ValueError("braços do replay divergentes")
    differences = [(int(target), int(count)) for target, count in TARGET.findall(candidate[4])]
    mismatches = dict(differences)
    identical = candidate[4] == "the same"
    if not identical and (not differences or len(mismatches) != len(differences)
                          or any(i >= 6 or not 0 < n <= shaded_per_draw for i, n in differences)):
        raise ValueError("saída sem paridade explícita ou diferenças válidas")
    return {
        "identical_in_replay": identical,
        "captured_pixels": pixels,
        "whole_quads": whole_quads,
        "shaded_pixels_per_draw": shaded_per_draw,
        "reference": expected_reference,
        "candidate": expected_candidate,
        "reference_ms_per_draw": float(base[2]),
        "candidate_ms_per_draw": float(candidate[2]),
        "targets": [{"slot": i, "dxgi_format": fmt, "different_pixels": mismatches.get(i, 0)}
                    for i, fmt in enumerate(formats)],
        "shaderbench_result": candidate[4],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stdout", type=Path)
    parser.add_argument("meta", type=Path)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--candidate", required=True)
    args = parser.parse_args()
    try:
        result = assess(args.stdout.read_text("utf-8-sig"), args.meta.read_text("utf-8-sig"),
                        args.reference, args.candidate)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["identical_in_replay"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
