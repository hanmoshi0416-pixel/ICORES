"""Descriptive development plots; no confidence intervals for three search seeds."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
ROOT=Path(__file__).resolve().parent
font=Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc')
if font.exists():font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
bold=font.with_name('msyhbd.ttc')
if bold.exists():font_manager.fontManager.addfont(str(bold))
plt.rcParams.update({'svg.fonttype':'path','axes.spines.top':False,'axes.spines.right':False,'font.size':10,'axes.unicode_minus':False})
rows=[]
for p in sorted((ROOT/'pilot').glob('*/result.json')):
    d=json.loads(p.read_text());d['events']=json.loads((p.parent/'events.json').read_text());rows.append(d)
assert len(rows)==12 and len({(r['method'],r['seed']) for r in rows})==12
colors={'B1':'#376989','B2':'#6a8d62','B3':'#b18442','P1':'#80649d'}
labels={'B1':'单轮逐层','B2':'多轮逐层','B3':'随机选组','P1':'代价选组'}
fig,axes=plt.subplots(1,2,figsize=(11.6,5.2));fig.subplots_adjust(left=.075,right=.98,bottom=.27,top=.81,wspace=.25)
for k,(m,col) in enumerate(colors.items()):
    runs=[r for r in rows if r['method']==m]
    for j,r in enumerate(runs):
        axes[0].scatter(k+(j-1)*.13,r['final_objective'],color=col,s=48,marker=['o','s','^'][j],edgecolors='white',linewidths=.6,zorder=3)
        xs=[0]+[e['elapsed_s'] for e in r['events']]+[max(180,r['wall_s'])]
        ys=[r['initial_objective']]+[e['incumbent'] for e in r['events']]+[r['final_objective']]
        axes[1].step(xs,ys,where='post',color=col,alpha=.7,linewidth=1.35,label=m if j==0 else None)
axes[0].set_xticks(range(4),[m+'\n'+labels[m] for m in colors]);axes[0].set_ylabel('完整空间目标（越低越好）')
axes[0].set_title('A  各次运行的最终可行解',loc='left',fontsize=12)
axes[1].set_title('B  在手最优目标随时间变化',loc='left',fontsize=12);axes[1].set_xlabel('累计墙钟时间 / 秒');axes[1].set_ylabel('完整空间目标')
axes[1].legend(frameon=False,ncol=4,fontsize=8,loc='upper right');axes[1].set_xlim(0,max(181,max(r['wall_s'] for r in rows))+2)
for ax in axes:
    ax.grid(axis='y',alpha=.18,zorder=0);ax.axhline(13670,color='#7c8790',linestyle='--',linewidth=.8)
    ax.set_ylim(min(r['final_objective'] for r in rows)-200,13800)
fig.suptitle('空间布局开发试运行：相同历史起点，四种搜索策略',x=.075,ha='left',fontsize=15,fontweight='bold',y=.96)
fig.text(.075,.13,'每方法3个搜索种子；180秒上限、2线程；本机双任务并行。虚线为初始目标13670，详细数值见配套CSV。',fontsize=9,color='#44515c')
fig.text(.075,.085,'首轮另有200轮上限，B3/P1提前停止；后续水平线表示保留终止解，不表示仍在计算。此停止规则已修正。',fontsize=9,color='#44515c')
fig.text(.075,.04,'点为单次运行，线为已验证可行目标。开发数据仅用于方法与资源检查，不代表多医院泛化或运行绩效。',fontsize=9,color='#44515c')
fig.savefig(ROOT/'开发试运行比较.svg');fig.savefig(ROOT/'开发试运行比较.png',dpi=180)
print('Saved source-backed SVG and preview')
