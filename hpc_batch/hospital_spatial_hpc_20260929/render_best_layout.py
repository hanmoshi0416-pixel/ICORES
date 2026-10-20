"""Render the audited best observed 600-second layout using the user's renderer."""
from pathlib import Path
import argparse, csv, hashlib, json, sys
import matplotlib
matplotlib.use('Agg')
from matplotlib.font_manager import fontManager, FontProperties
from matplotlib.figure import Figure
from matplotlib.text import Text

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'benchmark'))
from solver_benchmark import instance, audit
from mf_hflp.io import load_solution
sys.path.insert(0,str(ROOT/'layout_renderer'))
from visualizations import layouts as renderer

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--analysis',type=Path,required=True);a=ap.parse_args()
    assert json.loads((a.analysis/'completeness_and_review.json').read_text())['complete']
    with (a.analysis/'per_run_results.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    pick=min((r for r in rows if float(r['budget_s'])==600),key=lambda r:(float(r['final_objective']),r['run_id']))
    p=ROOT/'results'/pick['phase']/pick['run_id']/'solution.json'
    inst=instance();sol=load_solution(p);assert audit(inst,sol)['valid']
    names=json.loads((ROOT/'layout_renderer/department_names_en.json').read_text())
    renderer._function_label=lambda inst,k:''
    renderer._legend_label=lambda inst,k:f'F{k} {names[str(k)]}'
    # the English labels need no CJK font, so the platform-specific font
    # registration of the Chinese version is dropped
    matplotlib.rcParams.update({'pdf.fonttype':42,'svg.fonttype':'path','axes.unicode_minus':False})
    original=Figure.savefig
    def savefig(fig,*args,**kwargs):
        for t in fig.findobj(Text):
            if t.get_text().startswith('F') and '\n' in t.get_text():
                t.set_text(t.get_text().strip());t.set_fontsize(9);t.set_fontstyle('normal')
                t.set_bbox(dict(facecolor='white',alpha=.8,edgecolor='none',pad=.3))
            if t.get_text().startswith('F') and ' ' in t.get_text():t.set_fontsize(10)
        kwargs['dpi']=250
        return original(fig,*args,**kwargs)
    Figure.savefig=savefig
    out=a.analysis/'best_observed_layout_drawings';out.mkdir(exist_ok=True)
    for floor in range(1,6):
        for ext in ['svg','pdf','png']:
            renderer.draw_single_floor_solution(out/f'floor_{floor}.{ext}',floor,inst,sol.centers,sol.placements,
                fractions=sol.fractions,title=f'Floor {floor}: observed layout with the lowest spatial objective in this run',style='paper',show_labels=True)
    Figure.savefig=original
    provenance=dict(run_id=pick['run_id'],objective=sol.objective,solution=str(p.relative_to(ROOT)),
        solution_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        renderer='layout_renderer/visualizations/layouts.py; unchanged user floor geometry',
        note='Shows center/occupation/area shares; not proof of operational benefit or globally optimal architectural design.')
    (out/'drawing_source.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2))
    print(json.dumps(provenance,ensure_ascii=False))

if __name__=='__main__':main()
