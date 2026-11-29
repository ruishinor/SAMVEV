"""Exercise the exact shipped transport graph model and replay contract."""
from pathlib import Path
import subprocess
import unittest

class TransportReferenceTests(unittest.TestCase):
    def test_reference_and_session(self):
        script = Path(__file__).with_name("s02_transport.mjs")
        result = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Passed 224 reference assertions", result.stdout)
