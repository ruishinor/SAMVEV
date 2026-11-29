import unittest
from pathlib import Path

class FaroeRuntimePackage(unittest.TestCase):
    def test_source_preserving_runtime_package(self):
        root=Path(__file__).resolve().parents[1]
        self.assertTrue((root/"web/terrain/territories/faroe/islands/index.json").is_file())
        from tools.d10_faroe_runtime import publish
        publish(check=True)
