import copy
import unittest
from pipeline.core.paths import WEB_DATA
from pipeline.sources.transport_expansion import danish_only, extend, load, MANIFEST

class TransportExpansionTests(unittest.TestCase):
    def test_rebuild_and_original_danish(self):
        packet=load(WEB_DATA/"transport.json")
        base=danish_only(packet)
        self.assertEqual(len(base["flows"]),40)
        self.assertEqual(extend(base),packet)
        self.assertEqual(len(packet["flows"]),123)
        self.assertEqual(len([f for f in packet["flows"] if f["table"]=="SKIB31-P6"]),23)
        ferry=[f for f in packet["flows"] if f["table"]=="SSB-04225-SE"]
        self.assertEqual([(f["directed"],f["value"]) for f in ferry],[(True,394025),(True,663838)])
        self.assertNotIn("x",packet["nodes"]["port_area:SE02"])
        rail=[f for f in packet["flows"] if f["category"]=="rail"]
        self.assertEqual(sum(f["value"] for f in rail),79642297)
        self.assertEqual(sum(f["value"]==0 for f in rail),12)
        self.assertTrue(all("x" not in packet["nodes"][f["origin"]] for f in rail))
        self.assertEqual(len([f for f in packet["flows"] if f.get("scope")=="service"]),4)

    def test_reject_changed_cells_and_membership(self):
        base=danish_only(load(WEB_DATA/"transport.json"))
        for change in ("rail","county","airport","ferry"):
            m=load(MANIFEST)
            if change=="rail": m["rail"]["matrix"][0][0]+=1
            elif change=="county": m["rail"]["members"][0]["state"]="NO-99"
            elif change=="airport": m["aviation"][1]=copy.deepcopy(m["aviation"][0])
            else: m["ferry"]["rows"][0][2]="0"
            with self.subTest(change=change), self.assertRaises(ValueError):
                extend(base,manifest=m)
