import unittest
from unittest.mock import patch

from automode_cn import cli


class PortTests(unittest.TestCase):
    def test_setup_refuses_to_take_over_an_unknown_service(self):
        with patch.object(cli, "health", return_value={"ok": True, "service": "classifier-router"}):
            self.assertFalse(cli.port_available())


if __name__ == "__main__":
    unittest.main()
