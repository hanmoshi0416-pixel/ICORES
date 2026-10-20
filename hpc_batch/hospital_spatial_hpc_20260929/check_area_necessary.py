"""Necessary aggregate area conditions only; no optimizer is called."""
from pathlib import Path
import argparse,csv,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor/src'))
from mf_hflp.io import load_hammerfest_instance,load_solution

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    inst=load_hammerfest_instance(area_increase_pct=0,apply_locks=True,neighbor_mode='paper_manual',layout_neighbor_hops=1)
    s=load_solution(ROOT/'common_starts/start0.json');rows=[]
    for floor in range(1,6):
        demand=sum(inst.area_function[f] for f in inst.functions if inst.floor_of[s.centers[f]]==floor)
        capacity=sum(inst.area_location[i] for i in inst.locations if inst.floor_of[i]==floor)
        rows.append(dict(floor=floor,required_area=demand,original_available_area=capacity,
                         necessary_total_relaxation_pct=max(0.,(demand/capacity-1)*100)))
    with (a.output/'floor_total_area_necessary_condition.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    summary=dict(total_demand=sum(inst.area_function.values()),total_original_capacity=sum(inst.area_location.values()),
                 necessary_increase_pct_for_historical_floor_assignment=max(r['necessary_total_relaxation_pct'] for r in rows),
                 proven_infeasible_fixed_floor_grid_points=[0,4],
                 limitation='Only aggregate area capacity. Passing does not imply geometric feasibility. Does not prove 8 percent minimal.')
    (a.output/'area_necessary_condition_note.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':main()
