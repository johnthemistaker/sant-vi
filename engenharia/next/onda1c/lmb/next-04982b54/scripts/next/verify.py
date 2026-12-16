"""Offline invariants for the Next package. No D3D12 device or game process."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
GPU = HERE.parents[1] / "crates/larp-gpu/src"


class Next(unittest.TestCase):
    def test_copy_queue_contract(self):
        host = (GPU / "host.rs").read_text("utf8")
        body = host.split("pub(crate) fn copy_send<", 1)[1].split("fn signal_copies(", 1)[0]
        self.assertEqual(host.count("residency::execute_buffer_copies("), 1)
        self.assertEqual(re.findall(r"\blist\.(\w+)\(", body), ["CopyBufferRegion", "Close"])
        order = ["self.copy_list()", "list.CopyBufferRegion(", "list.Close()?",
                 "residency::execute_buffer_copies(", "keep_copy(number,", "COPIES_UNSIGNALLED.store(true"]
        self.assertEqual(sorted(order, key=body.index), order)
        wait = host.split("fn behind_copies(", 1)[1].split("fn pieces_send(", 1)[0]
        self.assertLess(wait.index("self.signal_copies();"), wait.index(".Wait(&self.copy_fence, value)"))
        self.assertRegex(host, r"self\.behind_copies\(queue\);\s*self\.send_groups\(")
        self.assertEqual(sum(p.read_text("utf8").count("residency::enqueue(") for p in GPU.rglob("*.rs")), 1)
        res = (GPU / "resource.rs").read_text("utf8")
        self.assertRegex(res, r"!pooled\.get\(\)\s*&& let Ok\(Some\(t\)\) = &made\s*&& !crate::residency::enqueue")
        self.assertIn("d.flags & (TARGET | DEPTH | UNORDERED) == 0", res)

    def test_profile(self):
        profile = json.loads((HERE / "perfil.json").read_text("utf8"))
        for k, v in {"FRAME_GENERATION": "off", "RR": "off", "CARD_TIMES": "0",
                     "S32_FRONTIER": "0", "THIN_THREADS": "4", "UPSCALER": "dlss",
                     "DLSS_PRESET": "K", "RT_INDEXED": "1", "ALIAS_TILED": "1",
                     "SUBMIT_AHEAD": "0", "RESOLUTION": "1920x1080", "NVPROFILE_READONLY": "1"}.items():
            self.assertEqual(profile["LARP_" + k], v)
        self.assertEqual([round(int(n)*float(profile["LARP_UPSCALER_SCALE"]))
                          for n in profile["LARP_RESOLUTION"].split("x")], [1280, 720])

    @unittest.skipUnless(os.environ.get("NEXT_DRY_ROOT"), "installed package required")
    def test_launcher(self):
        root = Path(os.environ["NEXT_DRY_ROOT"])
        cmd = root / "Jogar Sant-VI Next.cmd"
        args = [os.environ["COMSPEC"], "/d", "/c", "call", str(cmd), "--dry-run"]
        cache = root / "partida/cache"
        env = dict(os.environ, LARP_DEFER_LISTS="auto", LARP_CARD_TIMES="1",
                   LARP_S32_FRONTIER="640", LARP_DATA_DIR="bad", LARP_FRAME_GENERATION="2x",
                   LARP_W32_BARRIER_OPT="1", LARP_FLOW="1", LARP_SELECTIVE_SKIPS="1")
        out = subprocess.check_output(args, cwd=HERE, env=env, timeout=40)
        plan = json.loads(out)
        self.assertTrue(plan["cold"])
        self.assertFalse(any(cache.iterdir()))
        self.assertFalse(any((root / "logs").iterdir()))
        self.assertEqual(plan["play"][1], "run")
        self.assertEqual(plan["play"][3:], ["--execute", "--console", "series-x", "--stream-budget", "2800"])
        self.assertEqual(plan["warm"][1], "prepare-shaders")
        self.assertEqual(plan["options"]["LARP_CACHE_DIR"], str(cache))
        self.assertEqual(plan["options"]["LARP_DATA_DIR"], str(root / "partida/data"))
        for k, v in json.loads((HERE / "perfil.json").read_text("utf8")).items():
            self.assertEqual(plan["options"][k], v)
        for k in ("LARP_FLOW", "LARP_W32_BARRIER_OPT", "LARP_DEFER_LISTS", "LARP_SELECTIVE_SKIPS"):
            self.assertNotIn(k, plan["options"])


if __name__ == "__main__":
    unittest.main()
