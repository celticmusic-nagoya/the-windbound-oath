"""Synthetic landmark/geometry regression; not a measurement of Morwen."""
import unittest
from blueprint_engine.measure_vrm_body import ratio_measure,response_pair,resolve_landmarks,inventory,ROLES


def sample(c=1.625,j=1.365,l=0,r=0):
    return dict(crown=(0,0,c),chin=(0,-.04,j),left_sole=(.1,0,l),right_sole=(-.1,0,r))


def uncertainties(v=0):
    return dict.fromkeys(ROLES,v)


class BodyMeasureTests(unittest.TestCase):
    def test_nominal(self):
        x=ratio_measure(sample(),uncertainties())
        self.assertAlmostEqual(x["ratio"],6.25)
        self.assertEqual(x["numerical_status"],"WITHIN_NUMERIC_BAND")
        self.assertEqual(x["D4"],"NOT_ASSESSED")

    def test_uncertainty(self):
        x=ratio_measure(sample(),uncertainties(.005))
        self.assertLess(x["ratio_interval"][0],6.2)
        self.assertGreater(x["ratio_interval"][1],6.3)
        self.assertEqual(x["numerical_status"],"UNCERTAINTY_OVERLAPS_BAND")

    def test_outside(self):
        self.assertEqual(ratio_measure(sample(j=1.4),uncertainties())["numerical_status"],"OUTSIDE_NUMERIC_BAND")

    def test_missing(self):
        p=sample(); del p["chin"]
        with self.assertRaises(ValueError): ratio_measure(p,uncertainties())

    def test_nonfinite(self):
        with self.assertRaises(ValueError): ratio_measure(sample(c=float("nan")),uncertainties())

    def test_wrong_units(self):
        with self.assertRaises(ValueError): ratio_measure(sample(c=162.5,j=136.5),uncertainties())

    def test_unlevel_feet(self):
        with self.assertRaises(ValueError): ratio_measure(sample(l=.03),uncertainties())

    def test_unresolved_order(self):
        with self.assertRaises(ValueError): ratio_measure(sample(j=1.62),uncertainties(.01))

    def test_pair_bracketed(self):
        a=ratio_measure(sample(j=1.38),uncertainties())
        b=ratio_measure(sample(j=1.35),uncertainties())
        q=response_pair(a,b)
        self.assertTrue(q["bracketed"])
        self.assertTrue(q["direction_resolved"])
        self.assertGreater(q["interpolation_only"],0)
        self.assertLess(q["interpolation_only"],.05)
        self.assertFalse(q["next_edit_authorized"])

    def test_pair_no_extrapolation(self):
        a=ratio_measure(sample(j=1.42),uncertainties())
        b=ratio_measure(sample(j=1.4),uncertainties())
        self.assertIsNone(response_pair(a,b)["interpolation_only"])

    def test_pair_uncertain_direction(self):
        a=ratio_measure(sample(),uncertainties(.005))
        b=ratio_measure(sample(j=1.364),uncertainties(.005))
        self.assertFalse(response_pair(a,b)["direction_resolved"])

    def fixture(self):
        objs={"body":({"Body_SKIN":{2,3},"Shoe":{4}}, {2:(.1,0,0),3:(-.1,0,0),4:(.1,0,-.05)}),
              "face":({"Face_SKIN":{0,1},"Hair":{2}}, {0:(0,0,1.625),1:(0,-.04,1.365),2:(0,0,1.7)})}
        bones={"head":(0,0,1.4),"left_foot":(.1,0,.1),"right_foot":(-.1,0,.1)}
        spec={role:dict(object=obj,material=mat,vertex=i,uncertainty_m=0,review_ref="synthetic")
              for role,obj,mat,i in (("crown","face","Face_SKIN",0),("chin","face","Face_SKIN",1),
                 ("left_sole","body","Body_SKIN",2),("right_sole","body","Body_SKIN",3))}
        return objs,bones,spec

    def test_inventory(self):
        o,b,s=self.fixture()
        result=inventory(o,b)
        self.assertEqual(result["material_regions"]["face"]["Face_SKIN"]["highest"]["vertex"],0)
        self.assertEqual(result["status"],"INVENTORY_NOT_ANATOMICAL_MEASUREMENT")

    def test_exact_material_vertex(self):
        o,b,s=self.fixture()
        p,u=resolve_landmarks(o,b,s)
        self.assertAlmostEqual(ratio_measure(p,u)["ratio"],6.25)

    def test_hair_rejected(self):
        o,b,s=self.fixture();s["crown"].update(material="Hair",vertex=2)
        with self.assertRaises(ValueError): resolve_landmarks(o,b,s)

    def test_shoe_rejected(self):
        o,b,s=self.fixture();s["left_sole"].update(material="Shoe",vertex=4)
        with self.assertRaises(ValueError): resolve_landmarks(o,b,s)

    def test_wrong_vertex_rejected(self):
        o,b,s=self.fixture();s["chin"]["vertex"]=2
        with self.assertRaises(ValueError): resolve_landmarks(o,b,s)

    def test_swapped_soles_rejected(self):
        o,b,s=self.fixture();s["left_sole"]["vertex"]=3;s["right_sole"]["vertex"]=2
        with self.assertRaises(ValueError): resolve_landmarks(o,b,s)
