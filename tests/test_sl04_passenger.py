"""Bounded passenger allocation and backlog regression checks."""
from pathlib import Path
import subprocess
import unittest


class PassengerTests(unittest.TestCase):
    def test_passenger_conservation(self):
        script = Path(__file__).with_name("sl04_passenger.mjs")
        result = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
