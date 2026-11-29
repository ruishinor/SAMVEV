"""Offline integrity regression for retained D10 acquisitions."""
import unittest

from tools.d10_preserve_artifacts import check


class D10PreservedAssetsTest(unittest.TestCase):
    def test_exact_acquisition_inventory(self):
        check()


if __name__ == "__main__":
    unittest.main()
