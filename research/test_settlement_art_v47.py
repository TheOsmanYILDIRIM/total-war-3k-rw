import copy
import json
from pathlib import Path
import unittest
from PIL import Image
import settlement_art_v47 as m

HERE=Path(__file__).parent
class TestSettlementArt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slots=json.loads((HERE/"settlements_v47.json").read_text())
        cls.cat=json.loads((HERE/"settlement_types_v47.json").read_text())["settlements"]
    def test_real_source(self):
        self.assertEqual(len(m.catalog_rows(self.slots,self.cat,892,702)),201)
        self.assertEqual(sum(m.KINDS.values()),201)
        self.assertEqual(m.KINDS["city"],73)
        self.assertEqual(m.KINDS["farms"],25)
    def test_wrong_coords(self):
        bad=copy.deepcopy(self.slots);bad[0]["world_x"]+=20
        with self.assertRaisesRegex(ValueError,"coordinate disagreement"):
            m.catalog_rows(bad,self.cat,892,702)
    def test_wrong_types(self):
        bad=copy.deepcopy(self.cat);bad[next(iter(bad))]["kind"]="city"
        with self.assertRaisesRegex(ValueError,"type counts"):
            m.catalog_rows(self.slots,bad,892,702)
    def test_missing_region(self):
        bad=copy.deepcopy(self.cat);bad.pop(next(iter(bad)))
        with self.assertRaises(ValueError):
            m.catalog_rows(self.slots,bad,892,702)
    def test_art(self):
        images=[m.model(k) for k in m.KINDS]
        self.assertTrue(all(im.size==(60,60) and im.mode=="RGBA" and im.getbbox() for im in images))
        self.assertEqual(len(images),20) # 20 distinct categories in pinned source catalogue
        self.assertEqual(len({im.tobytes() for im in images}),20)
        self.assertTrue(all(im.getpixel((0,0))[3]==0 for im in images))
if __name__=="__main__":unittest.main()
