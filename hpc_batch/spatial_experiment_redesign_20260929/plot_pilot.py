"""Descriptive development plots; no confidence intervals for three search seeds."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
# the English labels need no CJK font, so the macOS-specific font
# registration of the original version is dropped
plt.rcParams.update({'svg.fonttype':'path','axes.spines.top':False,'axes.spines.right':False,'font.size':10,'axes.unicode_minus':False})
rows=[]
for p in sorted((ROOT/'pilot').glob('*/result.json')):
    d=json.loads(p.read_text());d['events']=json.loads((p.parent/'events.json').read_text());rows.append(d)
assert len(rows)==12 and len({(r['method'],r['seed']) for r in rows})==12
colors={'B1':'#376989','B2':'#6a8d62','B3':'#b18442','P1':'#80649d'}
labels={'B1':'single-pass floor by floor','B2':'multi-pass floor by floor','B3':'random group','P1':'cost-selected group'}
fig,axes=plt.subplots(1,2,figsize=(11.6,5.2));fig.subplots_adjust(left=.075,right=.98,bottom=.27,top=.81,wspace=.25)
for k,(m,col) in enumerate(colors.items()):
    runs=[r for r in rows if r['method']==m]
    for j,r in enumerate(runs):
        axes[0].scatter(k+(j-1)*.13,r['final_objective'],color=col,s=48,marker=['o','s','^'][j],edgecolors='white',linewidths=.6,zorder=3)
        xs=[0]+[e['elapsed_s'] for e in r['events']]+[max(180,r['wall_s'])]
        ys=[r['initial_objective']]+[e['incumbent'] for e in r['events']]+[r['final_objective']]
        axes[1].step(xs,ys,where='post',color=col,alpha=.7,linewidth=1.35,label=m if j==0 else None)
axes[0].set_xticks(range(4),[m+'\n'+labels[m] for m in colors]);axes[0].set_ylabel('full_spatial_objective (lower is better)')
axes[0].set_title('A  Final feasible solution of each run',loc='left',fontsize=12)
axes[1].set_title('B  Incumbent objective over time',loc='left',fontsize=12);axes[1].set_xlabel('cumulative wall-clock time / s');axes[1].set_ylabel('full_spatial_objective')
axes[1].legend(frameon=False,ncol=4,fontsize=8,loc='upper right');axes[1].set_xlim(0,max(181,max(r['wall_s'] for r in rows))+2)
for ax in axes:
    ax.grid(axis='y',alpha=.18,zorder=0);ax.axhline(13670,color='#7c8790',linestyle='--',linewidth=.8)
    ax.set_ylim(min(r['final_objective'] for r in rows)-200,13800)
fig.suptitle('Spatial layout development pilot: same historical start point, four search strategies',x=.075,ha='left',fontsize=15,fontweight='bold',y=.96)
fig.text(.075,.13,'3 search seeds per method; 180 s cap, 2 threads; two concurrent tasks on the local machine. The dashed line is the initial objective 13670; see the accompanying CSV for detailed values.',fontsize=9,color='#44515c')
fig.text(.075,.085,'The first pass also had a 200-iteration cap, so B3/P1 stopped early; a later horizontal segment means the terminating solution was retained, not that computation is still running. This stopping rule has since been corrected.',fontsize=9,color='#44515c')
fig.text(.075,.04,'Points are individual runs, lines are verified feasible objectives. The development data is used only for method and resource checks and does not represent multi-hospital generalisation or operational performance.',fontsize=9,color='#44515c')
fig.savefig(ROOT/'development_pilot_comparison.svg');fig.savefig(ROOT/'development_pilot_comparison.png',dpi=180)
print('Saved source-backed SVG and preview')
