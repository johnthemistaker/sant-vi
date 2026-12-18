import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

PATH = Path(__file__).with_name("resumir-partida.py")
SPEC = importlib.util.spec_from_file_location("resumir_partida", PATH)
summary = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = summary
SPEC.loader.exec_module(summary)


class MetricsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name)

    def put(self, name, content):
        (self.run / name).write_text(content, encoding="utf8")

    def test_pm_uses_pid_swapchain_and_keeps_freeze_in_marked_span(self):
        self.put("config.json", json.dumps({"pid": 42, "qpc_frequencia": 1000}))
        self.put("marcos.csv", "qpc,utc,evento,detalhe\n1000,,inicio,\n1450,,fim,\n")
        self.put("presentmon.csv",
            "ProcessID,SwapChainAddress,CPUStartQPC,CPUBusy,CPUWait,GPUBusy,GPUWait\n"
            "42,0xa,1000,4,2,3,1\n"
            "42,0xa,1030,5,3,4,2\n"
            "42,0xa,1430,7,5,6,4\n"
            "42,0xa,1460,9,7,8,6\n"
            "42,0xb,1050,4,2,3,1\n"
            "15,0xc,1040,4,2,3,1\n")
        self.put("frames.txt", "# qpc_frequency=1000\n1 1000\n2 1010\n")
        report = summary.analyze(self.run)
        marked = report["marcado"]
        self.assertEqual(report["fonte"], "presentmon.csv")
        self.assertEqual(report["presentmon"]["swapchain"], "0xa")
        self.assertEqual(marked["intervalos"], 2)
        self.assertAlmostEqual(marked["fps"], 2 / .43)
        self.assertAlmostEqual(marked["max_ms"], 400)
        self.assertAlmostEqual(marked["travadas_por_minuto"][300], 60 / .43)
        self.assertEqual(marked["busy_ms"]["CPUBusy"]["p50_ms"], 6)
        self.assertIsNone(marked["low_1pct"])

    def test_bad_presentmon_falls_back_to_qpc_frames_then_legacy(self):
        self.put("presentmon.csv", "FrameTime,ProcessID\n60,42\n")
        self.put("frames.txt", "# qpc_frequency=1000\n1 1000\n2 1050\n3 1100\n")
        self.assertAlmostEqual(summary.analyze(self.run)["geral"]["fps"], 20)
        self.put("frames.txt", "1 1796460752291654\n2 1796460752391654\n")
        report = summary.analyze(self.run)
        self.assertEqual(report["fonte"], "frames.txt")
        self.assertAlmostEqual(report["geral"]["fps"], 10, places=3)

    def test_batch_percentiles_are_unavailable_even_with_many_frames(self):
        self.put("play.log",
            "2026-12-05T10:00:05Z INFO times between presents over 85 frames: shortest 0, longest 900.0;\n"
            "2026-12-05T10:00:15Z INFO times between presents over 250 frames: shortest 0, longest 400.0;\n"
            "2026-12-05T10:00:20Z INFO times between presents over 50 frames: shortest 0, longest 1200.0;\n")
        result = summary.analyze(self.run)["geral"]
        self.assertEqual(result["fps"], 20)
        self.assertEqual(result["max_ms"], 1200)
        self.assertEqual(result["lotes_max_acima"][300], 2)
        self.assertIsNone(result["p95_ms"])
        self.assertNotIn("travadas_por_minuto", result)

    def test_recreation_mismatch_invalidates_initial_match(self):
        expected = dict(upscaler="dlss", render="1280x720", output="1920x1080", mode="quality", fg=0, reflex="off", rt="hardware")
        self.put("config.json", json.dumps({"pedido": expected}))
        self.put("play.log",
            "INFO NG_RT mode=hardware tier=1.2\n"
            "INFO NG_EFFECTIVE upscaler=dlss render=1280x720 output=1920x1080 mode=quality fg=0 reflex=off\n"
            "INFO NG_EFFECTIVE upscaler=dlss render=960x544 output=1920x1080 mode=performance fg=0 reflex=off\n")
        result = summary.analyze(self.run)
        self.assertEqual(len(result["efetivo"]), 2)
        self.assertFalse(result["configuracao_valida"])
        self.assertFalse(result["comparacao_valida"])
        self.assertIn("960x544", result["divergencias"][0])

    def test_legacy_ng_feature_and_reflex_provenance(self):
        expected = dict(upscaler="dlss", render="1280x720", mode="quality", fg=0, reflex="off", rt="hardware")
        self.put("config.json", json.dumps({"pedido": expected}))
        self.put("play.log",
            "INFO host ray tracing: on, the triangles' positions are copied into a pool\n"
            "INFO DLSS: feature made render=1280x720 output=1920x1080 perf_quality=2\n"
            "dlss           frame generation off at the start;\n"
            "settings       the title's own values; fixed by the environment: reflex=off (LARP_REFLEX)\n")
        self.assertTrue(summary.analyze(self.run)["configuracao_valida"])

    def test_records_loading_and_shutdown_with_no_presents(self):
        self.put("config.json", json.dumps({"fim_utc": "2026-12-05T10:00:30Z"}))
        self.put("play.log",
            "2026-12-05T10:00:00Z INFO initialising\n"
            "2026-12-05T10:00:02Z INFO NG_PHASE loading\n"
            "2026-12-05T10:00:08Z INFO NG_PHASE loaded\n"
            "2026-12-05T10:00:10Z INFO times between presents over 100 frames: longest 40.0\n"
            "2026-12-05T10:00:15Z INFO times between presents over 100 frames: longest 40.0\n"
            "2026-12-05T10:00:25Z INFO title: suspending (window closed)\n")
        report = summary.analyze(self.run)
        self.assertIn("Fase encerramento", summary.display(report))
        phases = report["fases"]
        self.assertEqual(phases["carregamento"], {"janela_de_parede_s": 6})
        self.assertEqual(phases["encerramento"], {"janela_de_parede_s": 5})

    def test_legacy_drive_keeps_long_gaps_within_active_window(self):
        draws = [(1, 4000, None), (3, 4000, None), (100, 4500, None), (110, 40, None)]
        windows = summary.legacy_drive_windows([(2, 115)], draws)
        self.assertEqual(windows, [(2, 100)])
        self.assertEqual(summary.inside([summary.Span(3, 100)], windows)[0].ms, 97000)

    def test_low_thresholds_and_zero_fps_bins(self):
        spans = [summary.Span(i / 10, (i + 1) / 10) for i in range(999)]
        spans.append(summary.Span(99.9, 130.0))
        result = summary.summarize(spans, continuous=True)
        self.assertAlmostEqual(result["low_0_1pct"], 1 / 30.1)
        self.assertTrue(any(bin["fps"] == 0 for bin in result["distribuicao_temporal"]))


if __name__ == "__main__":
    unittest.main()
