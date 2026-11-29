import unittest
import numpy as np
from tools.d04_coastal_flags import flags

class CoastalFlags(unittest.TestCase):
    def test_independent_flags(self):
        mask=np.array([[1,1,1,1,1,0,1,1]])
        e=np.array([[10,-1,5,-2,-99999,-5,np.nan,0]])
        c=np.array([[130,130,210,210,0,210,130,130]])
        np.testing.assert_array_equal(flags(mask,e,c,-99999,0),[[0,2,1,3,12,255,4,0]])
    def test_shape_and_mask(self):
        with self.assertRaises(ValueError): flags(np.zeros((1,2)),np.zeros((1,1)),np.zeros((1,2)),-99999,0)
        with self.assertRaises(ValueError): flags(np.array([2]),np.array([1]),np.array([130]),-99999,0)

if __name__=="__main__": unittest.main()
