import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from automode_cn.downloads import download_verified, extract_zip_safe
from automode_cn.hardware import recommend_profile


class HardwareTests(unittest.TestCase):
    def test_recommends_light_for_constrained_machines(self):
        self.assertEqual(recommend_profile({"ram_gb": 8, "cpu_count": 4}), "light")
        self.assertEqual(recommend_profile({"ram_gb": 16, "cpu_count": 8}), "balanced")


class DownloadTests(unittest.TestCase):
    def test_download_verifies_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.bin"
            source.write_bytes(b"fixture")
            destination = Path(tmp) / "model.gguf"
            download_verified(source.as_uri(), destination, hashlib.sha256(b"fixture").hexdigest())
            self.assertEqual(destination.read_bytes(), b"fixture")
            with self.assertRaises(ValueError):
                download_verified(source.as_uri(), destination, "0" * 64)

    def test_zip_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../escape.txt", "bad")
            with self.assertRaises(ValueError):
                extract_zip_safe(archive, Path(tmp) / "out")


if __name__ == "__main__":
    unittest.main()
