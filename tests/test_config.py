import base64
import json
import tempfile
import unittest
from pathlib import Path

from automode_cn.config import load_config, protect_secret, reconcile_settings, recover_secret, save_config


class ConfigTests(unittest.TestCase):
    def test_cc_switch_overwrite_updates_upstream_and_preserves_models(self):
        settings = {
            "env": {"ANTHROPIC_BASE_URL": "http://127.0.0.1:19999", "CUSTOM": "keep"},
            "modelPicker": {"options": [{"model": "ccs-claude-x--step-5[1m]"}]},
        }
        config = {"router_url": "http://127.0.0.1:15722", "upstream": "http://127.0.0.1:15721"}
        merged, changed = reconcile_settings(settings, config)
        self.assertTrue(changed)
        self.assertEqual(config["upstream"], "http://127.0.0.1:19999")
        self.assertEqual(merged["env"]["ANTHROPIC_BASE_URL"], "http://127.0.0.1:15722")
        self.assertEqual(merged["env"]["CUSTOM"], "keep")
        self.assertEqual(merged["modelPicker"], settings["modelPicker"])
        self.assertFalse(reconcile_settings(merged, config)[1])

    def test_config_round_trip_and_secret_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            save_config(path, {"api_key": protect_secret("fixture-secret")})
            loaded = load_config(path)
            self.assertEqual(recover_secret(loaded["api_key"]), "fixture-secret")
            self.assertNotIn("fixture-secret", path.read_text(encoding="utf-8"))
        self.assertIsInstance(base64.b64encode(b"x"), bytes)


if __name__ == "__main__":
    unittest.main()
