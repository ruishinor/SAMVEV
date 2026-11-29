"""Exercise the public service-function contract using the existing Node test pattern."""
from pathlib import Path
import subprocess
import unittest


class ServiceFunctionTests(unittest.TestCase):
    def test_service_function_contract(self):
        script = Path(__file__).with_name("sl07_service_function.mjs")
        result = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
