from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.network_health import __main__ as cli


class MonitorCLI(unittest.TestCase):
    def invoke(self, *args):
        output, error = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            code = cli.main(list(args))
        return code, output.getvalue(), error.getvalue()

    def test_default_is_offline(self):
        with patch.object(cli.probe, "collect", side_effect=AssertionError):
            code, text, _ = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("DEMO", text)
