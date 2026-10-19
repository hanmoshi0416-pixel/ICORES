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
    assert json.loads((a.analysis/'完整性与复核.json').read_text())['complete']
    with (a.analysis/'逐次运行结果.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    pick=min((r for r in rows if float(r['budget_s'])==600),key=lambda r:(float(r['final_objective']),r['run_id']))
    p=ROOT/'results'/pick['phase']/pick['run_id']/'solution.json'
    inst=instance();sol=load_solution(p);assert audit(inst,sol)['valid']
    names=json.loads((ROOT/'layout_renderer/department_names_zh.json').read_text())
    renderer._function_label=lambda inst,k:''
    renderer._legend_label=lambda inst,k:f'F{k} {names[str(k)]}'
    font=Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc')
    assert font.exists(),'Provide Microsoft YaHei before generating final Chinese figures'
    fontManager.addfont(str(font));family=FontProperties(fname=str(font)).get_name()
    bold=font.with_name('msyhbd.ttc')
    if bold.exists():fontManager.addfont(str(bold))
    matplotlib.rcParams.update({'pdf.fonttype':42,'svg.fonttype':'path','axes.unicode_minus':False})
    original=Figure.savefig
    def savefig(fig,*args,**kwargs):
        for t in fig.findobj(Text):
            t.set_fontfamily(family)
            if t.get_text().startswith('F') and '\n' in t.get_text():
                t.set_text(t.get_text().strip());t.set_fontsize(9);t.set_fontstyle('normal')
                t.set_bbox(dict(facecolor='white',alpha=.8,edgecolor='none',pad=.3))
            if t.get_text().startswith('F') and ' ' in t.get_text():t.set_fontsize(10)
        kwargs['dpi']=250
        return original(fig,*args,**kwargs)
    Figure.savefig=savefig
    out=a.analysis/'最佳观测方案建筑图';out.mkdir(exist_ok=True)
    for floor in range(1,6):
        for ext in ['svg','pdf','png']:
            renderer.draw_single_floor_solution(out/f'第{floor}层.{ext}',floor,inst,sol.centers,sol.placements,
                fractions=sol.fractions,title=f'第{floor}层：本次空间目标最低的观测方案',style='paper',show_labels=True)
    Figure.savefig=original
    provenance=dict(run_id=pick['run_id'],objective=sol.objective,solution=str(p.relative_to(ROOT)),
        solution_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        renderer='layout_renderer/visualizations/layouts.py; unchanged user floor geometry',
        note='Shows center/occupation/area shares; not proof of operational benefit or globally optimal architectural design.')
    (out/'绘图来源.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2))
    print(json.dumps(provenance,ensure_ascii=False))

if __name__=='__main__':main()
