"""Validate geometric invariants in an isolated Chapter 8 renderer process."""
import json
import subprocess
import sys
import unittest
from pathlib import Path


class CompactCellTests(unittest.TestCase):
    def test_real_shared_location_preserves_area_and_removes_middle_gap(self):
        root=Path(__file__).resolve().parents[2] / 'repro_fixed'
        code = '''
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from visualizations.layouts import _location_polygon, _split_location_polygon
p=_location_polygon(1,24)
a=[(3,.15,np.array([30.,5.])),(37,.518518518518,np.array([70.,5.]))]
pieces=_split_location_polygon(p,a,floor_id=1,loc=24,cell_layout='compact')
base=Polygon(p)
g={f:unary_union(v) for f,v in pieces.items()}
assert abs(g[3].area/base.area-.15)<1e-7
assert abs(g[37].area/base.area-.518518518518)<1e-7
assert g[3].intersection(g[37]).area<1e-8
assert g[3].boundary.intersection(g[37].boundary).length>1e-5
assert all(v.geom_type=='Polygon' for v in g.values())
assert g[3].centroid.x < g[37].centroid.x
single=_split_location_polygon(p,[(3,.4,np.array([30.,5.]))],cell_layout='compact')
assert abs(unary_union(single[3]).area/base.area-.4)<1e-7
# Publication occupancy mode fills a singly occupied cell and normalizes shared
# t fractions over the whole location while preserving their ratio.
coherent_single=_split_location_polygon(p,[(3,.4,np.array([30.,5.]))],cell_layout='coherent')
assert abs(unary_union(coherent_single[3]).area/base.area-1)<1e-7
coherent=_split_location_polygon(p,a,cell_layout='coherent')
cg={f:unary_union(v) for f,v in coherent.items()}
assert abs((cg[3].area/cg[37].area)-(.15/.518518518518))<1e-7
assert abs(unary_union(list(cg.values())).area/base.area-1)<1e-7
'''
        result=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_real_coherent_cases_follow_cross_cell_continuity(self):
        root=Path(__file__).resolve().parents[2] / 'repro_fixed'
        audit=Path(__file__).resolve().parents[1] / 'scripts/audit_f1_coherent_rendering.py'
        result=subprocess.run([sys.executable,str(audit)],cwd=root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_all_shared_locations_preserve_area_and_corridor_frontage(self):
        project=Path(__file__).resolve().parents[1]
        root=project.parent / 'repro_fixed'
        audit=project / 'scripts/audit_f1_corridor_frontage.py'
        output=project / 'outputs/figures/F1_M0_vs_M2_final_corridor_v2/F1_corridor_frontage_audit.json'
        result=subprocess.run([sys.executable,str(audit)],cwd=root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        report=json.loads(output.read_text(encoding='utf-8'))
        self.assertTrue(report['valid'])
        self.assertEqual(report['layouts']['M0']['shared_location_count'],44)
        self.assertEqual(report['layouts']['M2']['shared_location_count'],42)
        m2={row['location']:row for row in report['layouts']['M2']['records']}
        for location,functions in {'L81':('F19','F47'),'L79':('F21','F22')}.items():
            for function in functions:
                item=m2[location]['occupants'][function]
                self.assertEqual(item['fragment_count'],1)
                self.assertLessEqual(item['area_fraction_error'],1e-7)
                self.assertGreaterEqual(
                    item['frontage_share']+1e-7,item['minimum_frontage_share']
                )

    def test_floor1_central_hub_uses_horizontal_dividers(self):
        root=Path(__file__).resolve().parents[2] / 'repro_fixed'
        code = '''
import json
from pathlib import Path
import numpy as np
from hammerfest.data import load_instance
from visualizations.layouts import _continuity_anchor_point, _location_polygon, _split_location_polygon
solution=json.loads((Path.cwd().parent/'MF-HFLP/outputs/solutions/F_M2_q10_rho10.json').read_text(encoding='utf-8'))
centers={int(k):int(v) for k,v in solution['centers'].items()}
placements={int(k):list(map(int,v)) for k,v in solution['placements'].items()}
fractions={tuple(map(int,k.split(':'))):float(v) for k,v in solution['fractions'].items()}
inst=load_instance(neighbor_mode='paper_manual')
location=26
functions=[f for f,locs in placements.items() if location in locs]
assignments=[]
for function in functions:
    floor_locs=[loc for loc in placements[function] if inst.floor_of[loc]==1]
    assignments.append((function,fractions[(function,location)],_continuity_anchor_point(
        inst,1,function,location,floor_locs,centers)))
parts=_split_location_polygon(_location_polygon(1,location),assignments,floor_id=1,loc=location,cell_layout='corridor_frontage')
assert set(parts)==set(functions)
for left_index,left in enumerate(functions):
    for right in functions[left_index+1:]:
        shared=parts[left][0].boundary.intersection(parts[right][0].boundary)
        for line in getattr(shared,'geoms',[shared]):
            if getattr(line,'length',0)>1e-6 and hasattr(line,'coords'):
                ys=[point[1] for point in line.coords]
                assert max(ys)-min(ys)<1e-7, line.wkt
'''
        result=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
