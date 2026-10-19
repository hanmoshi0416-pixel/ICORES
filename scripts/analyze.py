#!/usr/bin/env python3
"""Build tables, paired uncertainty, source-linked thesis figures and report."""
from research import *
import gzip,runpy
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
font=Path('/System/Library/Fonts/STHeiti Light.ttc')
if font.exists():
    font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
plt.rcParams.update({'font.size':10,'axes.unicode_minus':False,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130})
F=ROOT/'figures';F.mkdir(exist_ok=True)
INDEX=[]
PALETTE=['#174a73','#d97706','#0d8070','#a34365']

def finish(id,title,source,note=''):
    fig=plt.gcf();fig.suptitle(f'{id}  {title}',fontsize=13)
    fig.text(.01,.01,note or '公开资料重建与合成需求实验；非医院实测。',fontsize=8,color='#444')
    fig.tight_layout(rect=(0,.055,1,.95));fig.savefig(F/f'{id}.pdf',bbox_inches='tight');fig.savefig(F/f'{id}.png',dpi=170,bbox_inches='tight');plt.close(fig)
    INDEX.append(dict(id=id,title=title,file=f'figures/{id}.pdf',source=source,note=note,status='已生成'))

def diagram(id,title,items,note,source):
    fig,ax=plt.subplots(figsize=(10,3.8));ax.axis('off');n=len(items)
    for k,text in enumerate(items):
        x=.05+k*.9/n;w=.8/n
        ax.text(x+w/2,.55,text,ha='center',va='center',transform=ax.transAxes,bbox=dict(boxstyle='round,pad=.7',fc='#e7f0f4',ec=PALETTE[0]),fontsize=10)
        if k<n-1:ax.annotate('',xy=(x+.9/n-.02,.55),xytext=(x+w+.02,.55),xycoords='axes fraction',arrowprops=dict(arrowstyle='->',color='#555'))
    finish(id,title,source,note)

def paired_rows(df,comparisons,extra_cols=None):
    metrics=['average_travel_time_min','average_wait_min','p95_wait_min','emergency_average_total_min','delivery_on_time_all_generated_pct','clean_dirty_edge_minute_conflicts','completion_rate_pct']
    rows=[];rng=np.random.default_rng(20260925)
    groups=['scenario','demand_scale','capacity_scale','elevator_E1_closed','engine']
    for lhs,rhs in comparisons:
        for key,left in df[df.layout==lhs].groupby(groups):
            right=df[df.layout==rhs]
            for c,v in zip(groups,key):right=right[right[c]==v]
            join=left.merge(right,on='seed',suffixes=('_left','_right'),validate='one_to_one')
            if join.empty:continue
            assert (join.task_sha256_left==join.task_sha256_right).all()
            for metric in metrics:
                delta=(join[metric+'_left']-join[metric+'_right']).to_numpy(float);n=len(delta)
                boot=delta[rng.integers(0,n,(10000,n))].mean(1)
                rows.append(dict(comparison=f'{lhs} - {rhs}',**dict(zip(groups,key)),metric=metric,n=n,left_mean=join[metric+'_left'].mean(),right_mean=join[metric+'_right'].mean(),mean_difference=delta.mean(),ci_low=np.quantile(boot,.025),ci_high=np.quantile(boot,.975),bootstrap_seed=20260925,resamples=10000))
    return pd.DataFrame(rows)

def static_tables():
    inst,fm,art=prepared();rows=[]
    for p in sorted((R/'solutions').glob('*.json')):
        sol=load_solution(p);det=sol.metadata.get('backend_details',{})
        rows.append(dict(name=p.stem,backend=sol.metadata.get('backend'),status=sol.status,has_solution=sol.has_solution,objective=sol.objective,bound=det.get('best_bound'),gap=sol.mip_gap,runtime=sol.runtime_s,wall=sol.metadata.get('total_wall_seconds'),variables=det.get('variables'),constraints=det.get('constraints'),requested_budget=sol.metadata.get('requested_budget')))
    csvout('solver_results.csv',rows)
    rows=[]
    for name,path in [('historical_M0',ROOT/'data/imported/M0_historical_warm_start.json'),('historical_M2',ROOT/'data/imported/M2_historical_reference.json')]+[(f'{prefix}_{k}',R/f'solutions/{prefix}_{k}.json') for prefix in ('full','local') for k in 'ABCD']:
        if not path.exists():continue
        sol=load_solution(path)
        if not sol.has_solution:continue
        ev=evaluate_layout(sol,flow_matrices=fm,artifacts=art,inst=inst,exposure_window_min=1440)
        save(R/f'evaluation/{name}.json',ev)
        rows.append(dict(layout=name,efficiency=ev['weighted_efficiency'],hinge=ev['exposure_hinge'],shared_load_proxy=ev['CDX'],**{f'distance_{k}':v for k,v in ev['PT'].items()}))
    csvout('full_static_evaluation.csv',rows)
    smallinst=small_instance(6,[1,8,20,29,35,40,49,59,66]);smallfm=synthetic_flows(6,206);rows=[]
    for kind in ['q','rho','stress_rho','strength_']:
        for p in sorted((R/'solutions').glob(kind+'*.json')):
            # Avoid classifying stress_rho as rho and unrelated names.
            sol=load_solution(p)
            if not sol.has_solution:continue
            a=NetworkArtifacts.load(R/'frozen/stress_network') if kind=='stress_rho' else art
            ev=evaluate_layout(sol,flow_matrices=smallfm,artifacts=a,inst=smallinst,exposure_window_min=1440)
            rows.append(dict(name=p.stem,kind=kind,value=int(p.stem.removeprefix(kind)),efficiency=ev['weighted_efficiency'],hinge=ev['exposure_hinge'],runtime=sol.runtime_s,gap=sol.mip_gap,bound=sol.metadata['backend_details'].get('best_bound'),objective=sol.objective,status=sol.status))
    csvout('technical_sensitivity.csv',rows)
    return inst,fm,art

def draw_network(ax,n,floor,centers=None):
    for e in n.edges.values():
        a,b=n.nodes[e.a],n.nodes[e.b]
        if a.floor==b.floor==floor:ax.plot([a.x,b.x],[a.y,b.y],color='#b9c4cb',lw=.5,ls='--' if 'inferred' in e.category else '-')
    loc=[v for v in n.nodes.values() if v.kind=='LOC' and v.floor==floor]
    ax.scatter([v.x for v in loc],[v.y for v in loc],s=15,c='#174a73',zorder=3)
    for v in loc:ax.text(v.x,v.y,v.name,fontsize=5,color='#333')
    if centers:
        for f,i in centers.items():
            key=next((v for v in loc if v.name==f'L{i}'),None)
            if key:
                ax.scatter([key.x],[key.y],s=40,c='#d97706',zorder=4);ax.text(key.x+.6,key.y+.6,f'D{f}',fontsize=5,color='#9b3800')
    ax.set_aspect('equal');ax.set_title(f'{floor}层',fontsize=9);ax.set_xlabel('重建平面 x');ax.set_ylabel('重建平面 y')

def figures_static(inst,fm,art):
    hospital_network=network(load_simulation_data()['alloc_1'])
    diagram('F01','研究范围与验证层次',['重建建筑\n功能与需求','权限与路径\n布局模型','限时求解\n可行性审计','独立任务仿真\n效应与局限'],'研究对象为重建原型；空间安全及真实运营可用性须另行审核。','results/frozen/config.json')
    diagram('F02','研究问题与证据链',['Q1 权限网络\n全枚举与消融','Q2 负载代理\n反例与敏感性','Q3 计算代价\n覆盖率与界','外部运行评价\n配对种子区间'],'惩罚为零、性能退化及限时未收敛均作为研究结果保留。','tables/small_correctness.csv; mechanism_ablation.csv; simulation_paired.csv')
    fig,axes=plt.subplots(1,5,figsize=(16,4))
    for floor,ax in enumerate(axes,1):draw_network(ax,hospital_network,floor)
    finish('F03','重建楼层与交通网络','data/simulation/layout.json; distance.json','平面单位为重建坐标；虚线为推断连接，未经现场核验。')
    fig,ax=plt.subplots(figsize=(7,4));ax.axis('off')
    positions=[(.15,.5),(.5,.5),(.85,.5)]
    for (x,y),label in zip(positions,['L1\n中心 x=1\n份额 t=0.2','L2\n占用 w=1\n份额 t=0.8','L3\n交通节点\n不承载功能面积']):ax.text(x,y,label,ha='center',va='center',transform=ax.transAxes,bbox=dict(boxstyle='round',fc='#edf3f5',pad=.7))
    ax.annotate('占用邻接',xy=(.38,.72),xytext=(.15,.72),arrowprops=dict(arrowstyle='<->',color='#d97706'),xycoords='axes fraction');ax.annotate('实际通行边',xy=(.77,.27),xytext=(.5,.27),arrowprops=dict(arrowstyle='<->',color='#174a73'),xycoords='axes fraction')
    finish('F04','中心、占用份额与交通边分别建模','tests/test_research_protocol.py','定义示意，不是求解得到的医院布局；显式中心不由最大份额反推；现有部分交通连接仍借用位置邻接，须实地核验。')
    diagram('F05','图表结果的来源追踪',['原始输入\nSHA-256','冻结网络/OD\n配置与种子','解与运行 JSON\n原生状态/界','CSV → PNG/PDF\n验证脚本'],'参见 manifests/；共享包排除许可证、私钥、虚拟环境。','manifests/frozen_inputs_and_code.json')
    # Show a same-floor OD with a large policy-dependent distance difference.
    candidates=[(art.distance('W',i,j)-art.distance('P',i,j),i,j) for i in range(1,89) for j in range(i+1,89) if inst.floor_of[i]==inst.floor_of[j]]
    _,i,j=max(candidates);fig,axes=plt.subplots(1,4,figsize=(14,4))
    pathrows=[]
    for k,ax in zip('PSMW',axes):
        for eid in art.path_edges(k,i,j):
            e=art.edges[eid];xa,ya=e['x_a'],e['y_a']+60*(e['floor_a']-1);xb,yb=e['x_b'],e['y_b']+60*(e['floor_b']-1)
            ax.plot([xa,xb],[ya,yb],c=PALETTE['PSMW'.index(k)],marker='.',lw=2,ls='--' if 'inferred' in e['category'] else '-')
            pathrows.append(dict(flow=k,origin=i,destination=j,edge=eid,**e))
        ax.set_title(f'{k}: L{i} → L{j}\n长度 {art.distance(k,i,j):.2f}');ax.set_xlabel('x');ax.set_ylabel('y + 60×(楼层−1)')
    csvout('F06_paths.csv',pathrows);finish('F06','同一OD的流类路径比较','tables/F06_paths.csv','楼层在纵轴人工错开；距离是原始边长之和，线型标示推断连接。')
    c=pd.read_csv(T/'small_correctness.csv');fig,axes=plt.subplots(1,3,figsize=(11,3.5))
    for (n,g),ax in zip(c.groupby('n_functions'),axes):
        ax.bar(g.name.str[-1],g.enumerated_best,color=PALETTE);ax.set_title(f'{n}功能：枚举{g.enumerated.iloc[0]}种');ax.set_ylabel('各配置自身目标');ax.set_ylim(bottom=0)
    finish('F07','小实例退化与非退化及枚举验证','tables/small_correctness.csv','A/C为公共网络，B/D为类网络；本图比较不同目标的最优值，不能据此直接算方法改善率。')
    xx,yy=np.meshgrid(np.linspace(0,100,101),np.linspace(0,100,101));fig,axes=plt.subplots(1,2,figsize=(10,4))
    for ax,z,title in [(axes[0],np.maximum(0,xx+yy-60),'超阈负载 max(0, LC+LD−60)'),(axes[1],np.minimum(xx,yy),'两组日负载重合代理 min(LC,LD)')]:
        im=ax.imshow(z,origin='lower',extent=(0,100,0,100),aspect='auto',cmap='viridis');fig.colorbar(im,ax=ax);ax.set_title(title,fontsize=10);ax.set_xlabel('LC');ax.set_ylabel('LD');ax.scatter([100,30],[0,20],c='red',marker='x')
    finish('F08','超阈负载不能替代洁污共占','src/mf_hflp/evaluator.py','算术定义反例；不是医院实验观测，也不表示感染概率。')
    diagram('F09','实际运行与验收流程',['prepare\n冻结数据','small / full\n求解与验收','polish / simulate\n布局与任务','analyze / verify\n图表与交付'],'任何无可行解的配置保留失败记录，不进入效果评价。','scripts/research.py')
    se=pd.read_csv(T/'technical_sensitivity.csv');q=se[se.kind=='q'].sort_values('value');fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    axes[0].plot(q.value,q.efficiency,'o-',color=PALETTE[0]);axes[0].set_ylabel('完整OD评分（负载单位×距离）')
    axes[1].plot(q.value,q.runtime,'o-',color=PALETTE[1]);axes[1].set_ylabel('求解调用秒数')
    for ax in axes:ax.set_xlabel('保留非零OD对比例 q (%)');ax.set_xticks([10,25,50,100])
    finish('F10','需求筛选的完整评分与计算代价','tables/technical_sensitivity.csv; od_coverage.csv','6功能/9位置技术实例；完整评分统一重算。初次批次存在并行负载，时间仅供描述。')
    if (T/'polishing.csv').exists():
        po=pd.read_csv(T/'polishing.csv');fig,ax=plt.subplots(figsize=(9,4));x=np.arange(len(po));ax.bar(x-.18,po.before,.36,label='整理前');ax.bar(x+.18,po.after,.36,label='整理后');ax.set_xticks(x,po.name.str.replace('_historical','').str.replace('_warm_start',''),rotation=20);ax.set_ylabel('功能—位置占用关系数');ax.legend()
        finish('F11','固定中心分配整理的配对结果','tables/polishing.csv','占用关系数不是物理房间数；中心、主目标和仿真映射的不变量另见审计。')
    ab=pd.read_csv(T/'mechanism_ablation.csv');fig,axes=plt.subplots(1,3,figsize=(11,3.6))
    for (n,g),ax in zip(ab.groupby('n'),axes):
        ax.bar(g.config,g.efficiency,color=PALETTE);ax.set_title(f'{n}功能技术实例');ax.set_ylabel('统一类网络完整评分');ax.set_ylim(bottom=0)
    finish('F12','网络与惩罚四配置的统一评分','tables/mechanism_ablation.csv','限时解保留Gap；单次求解无统计区间；日尺度惩罚不活跃时不能宣称惩罚有效。')
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    for kind,label in [('rho','常规容量'),('stress_rho','容量×0.02 技术压力')]:
        g=se[se.kind==kind].sort_values('value')
        axes[0].plot(g.value,g.efficiency,'o-',label=label);axes[1].plot(g.value,g.hinge,'o-',label=label)
    for ax in axes:ax.set_xscale('symlog',linthresh=1);ax.set_xlabel('惩罚权重 ρ');ax.legend(fontsize=8)
    axes[0].set_ylabel('完整OD效率成本');axes[1].set_ylabel('超阈负载代理')
    finish('F13','惩罚权重的活跃范围与代价','tables/technical_sensitivity.csv','容量×0.02是刻意构造的技术压力条件，不是已校准医院容量。')
    serial=T/'efficiency_serial_repeats.csv'
    if serial.exists():
        frame=pd.read_csv(serial);fig,axes=plt.subplots(1,2,figsize=(11,4));trace_rows=[]
        for strong,label,color in [(0,'未强化',PALETTE[0]),(1,'右边际强化',PALETTE[1])]:
            tr=pd.DataFrame(read(LOG/f'efficiency_r0_s{strong}.log.trace.json'))
            for key,style in [('incumbent','-'),('bound','--')]:
                valid=tr[key].notna() & (tr[key].abs()<1e20)
                axes[0].step(tr.loc[valid,'seconds'],tr.loc[valid,key],where='post',label=label+(' 可行目标' if key=='incumbent' else ' 下界'),c=color,ls=style)
            trace_rows += [dict(strengthened=strong,**row) for row in tr.to_dict('records')]
            group=frame[frame.strengthened==bool(strong)]
            axes[1].scatter([strong]*len(group),group.runtime,label=label,c=color)
        axes[0].set_xlabel('求解器运行秒数');axes[0].set_ylabel('同模型目标与下界');axes[0].legend(fontsize=7)
        axes[1].set_xticks([0,1],['未强化','右边际强化']);axes[1].set_ylabel('调用耗时（秒，含构建接口）')
        csvout('F14_native_trace.csv',trace_rows)
        finish('F14','同模型串行强化对照与原生轨迹','tables/efficiency_serial_repeats.csv; F14_native_trace.csv','左图第一轮原生回调；右图相同搜索种子3次计时重复，不是3个独立随机算法样本。')
    else:
        raise RuntimeError('Run scripts/efficiency.py serially before plotting F14')
    choices=['as_built','historical_M0','local_A','local_D'];present=[k for k in choices if (R/f'layouts/{k}.json').exists()];fig,axes=plt.subplots(len(present),5,figsize=(17,3*len(present)),squeeze=False)
    for r,k in enumerate(present):
        alloc=read(R/f'layouts/{k}.json');centers=allocation_to_centers(alloc)
        for fl,ax in enumerate(axes[r],1):draw_network(ax,hospital_network,fl,centers);ax.set_title(f'{k} / {fl}层',fontsize=9)
    finish('F15','完整案例显式中心布局','results/layouts/*.json','展示中心位置，不代替房间面积分割或施工方案；historical_M0为旧解重新评价。')
    details=F/'layout_details';details.mkdir(exist_ok=True)
    for k in present:
        centers=allocation_to_centers(read(R/f'layouts/{k}.json'))
        for floor in range(1,6):
            fig,ax=plt.subplots(figsize=(8,6));draw_network(ax,hospital_network,floor,centers);ax.set_title(f'{k} / {floor}层 / 显式中心（非施工布局）');fig.tight_layout()
            fig.savefig(details/f'{k}_floor{floor}.pdf',bbox_inches='tight');plt.close(fig)
    tiny=runpy.run_path(str(ROOT/'tests/test_research_protocol.py'));flows=[tiny['flow']('A',0,['A','C']),tiny['flow']('B',8,['B','C'])];old=SimulationEngine(tiny['TinyNetwork']()).run(flows);new=EventSimulationEngine(tiny['TinyNetwork']()).run(flows)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5));tr=[]
    for ax,res,label in zip(axes,[old,new],['整链预约（旧）','实际边到达派发（新）']):
        for yi,r in enumerate(res['flows']):
            for seg in r['segments']:
                ax.broken_barh([(seg['t0'],seg['t1']-seg['t0'])],(yi-.25,.5),facecolors=PALETTE[yi]);ax.text((seg['t0']+seg['t1'])/2,yi,f"{seg['a']}-{seg['b']}",ha='center',va='center',fontsize=8);tr.append(dict(engine=label,task=r['id'],**seg))
        ax.set_yticks([0,1],['任务A','任务B']);ax.set_xlim(0,22);ax.set_title(label);ax.set_xlabel('分钟')
    csvout('F16_micro_trace.csv',tr);finish('F16','提前预约后续通道的时序反例','tables/F16_micro_trace.csv','两任务手工微例，实际运行产生时间段；资源容量1，先到先服务，不可抢占。')

def dynamic_figures():
    df=pd.read_csv(T/'simulation_runs.csv');base=df[(df.demand_scale==1)&(df.capacity_scale==1)&(~df.elevator_E1_closed)&(df.engine=='event')]
    comparisons=[(a,b) for a,b in [('local_D','as_built'),('local_D','local_A'),('local_B','local_A'),('full_D','full_A'),('historical_M2','historical_M0')] if a in set(df.layout) and b in set(df.layout)]
    pairs=paired_rows(df,comparisons);pairs.to_csv(T/'simulation_paired.csv',index=False,encoding='utf-8-sig')
    base.groupby(['layout','scenario']).mean(numeric_only=True).to_csv(T/'simulation_means.csv',encoding='utf-8-sig')
    use=pairs[(pairs.demand_scale==1)&(pairs.capacity_scale==1)&(~pairs.elevator_E1_closed)&(pairs.engine=='event')]
    metrics=['average_travel_time_min','average_wait_min','emergency_average_total_min','clean_dirty_edge_minute_conflicts'];names=['行走时间差（分钟）','等待时间差（分钟）','急救总时长差（分钟）','洁污共占差（边分钟）']
    for suffix,comp in [('',comparisons[0]),('_vs_A',('local_D','local_A'))]:
        if comp not in comparisons:continue
        g=use[use.comparison==' - '.join(comp)];fig,axes=plt.subplots(1,4,figsize=(15,4.5))
        for ax,m,label in zip(axes,metrics,names):
            rows=g[g.metric==m];y=np.arange(len(rows));ax.errorbar(rows.mean_difference,y,xerr=[rows.mean_difference-rows.ci_low,rows.ci_high-rows.mean_difference],fmt='o',capsize=3);ax.axvline(0,c='gray',lw=.8);ax.set_yticks(y,rows.scenario,fontsize=8);ax.set_xlabel(label)
        finish('F17'+suffix,'五情景配对效应：'+' − '.join(comp),'tables/simulation_paired.csv','每情景20个独立测试种子；种子成对bootstrap 10000次，95%逐项区间，非多重比较校正。')
    g=base[base.scenario=='baseline'];fig,axes=plt.subplots(1,3,figsize=(11,4))
    for ax,m,label in zip(axes,metrics,names):
        sub=g[g.layout.isin(['local_A','local_D'])].pivot(index='seed',columns='layout',values=m)
        if set(['local_A','local_D']).issubset(sub):
            for _,row in sub.iterrows():ax.plot([0,1],row[['local_A','local_D']],'-o',alpha=.5,lw=.7,ms=3)
        ax.set_xticks([0,1],['A 公共无惩罚','D 分类有惩罚']);ax.set_ylabel(label.replace('差',''))
    finish('F18','常态情景同种子运行分布','tables/simulation_runs.csv','连线连接相同任务列表；不把单个任务当成独立重复。')
    traces={}
    for k in ['local_A','local_D']:
        path=R/f'runs/{k}__baseline__s101__d1.0__c1.0__closed0__event_trace.json.gz'
        if path.exists():
            with gzip.open(path,'rt') as f:traces[k]=json.load(f)
    if traces:
        totals={}
        for tr in traces.values():
            for v in tr['edge_minute_loads']:
                key=(v['a'],v['b']);totals[key]=totals.get(key,0)+v['load']
        keys=sorted(totals,key=totals.get,reverse=True)[:10];fig,axes=plt.subplots(len(traces),1,figsize=(12,3.2*len(traces)),squeeze=False);heatrows=[]
        for ax,(k,tr) in zip(axes[:,0],traces.items()):
            matrix=np.zeros((len(keys),360))
            for v in tr['edge_minute_loads']:
                key=(v['a'],v['b'])
                if key in keys and v['minute']<1800:matrix[keys.index(key),v['minute']//5]+=v['load']/5
            im=ax.imshow(matrix,aspect='auto',extent=(0,1800,len(keys),0),vmin=0,vmax=max(e['capacity'] for t in traces.values() for e in t['edge_stats']),cmap='viridis');ax.set_yticks(np.arange(len(keys))+.5,[f'{a} / {b}' for a,b in keys],fontsize=6);ax.set_xlabel('分钟');ax.set_title(k+' / baseline / seed 101');plt.colorbar(im,ax=ax,label='5分钟平均占用单位')
            heatrows += [dict(layout=k,edge=f'{a}|{b}',minute_5min=bucket*5,mean_load=matrix[i,bucket]) for i,(a,b) in enumerate(keys) for bucket in range(360)]
        csvout('F19_heatmap.csv',heatrows);finish('F19','关键通道时段负载','tables/F19_heatmap.csv; results/runs/*trace.json.gz','同一组高负载通道；展示占用负载，不把它等同于洁污共占或感染风险。')
    ev=pd.read_csv(T/'full_static_evaluation.csv');means=base[base.scenario=='baseline'].groupby('layout').mean(numeric_only=True).reset_index();g=ev.merge(means,on='layout');fig,axes=plt.subplots(1,2,figsize=(10,4))
    for ax,m in zip(axes,['average_wait_min','clean_dirty_edge_minute_conflicts']):
        ax.scatter(g.hinge,g[m],c=PALETTE[0]);
        last_label_y=-float('inf');span=max(float(g[m].max()-g[m].min()),.01)
        for (value,hinge),same in g.groupby([m,'hinge'],sort=True):
            names=set(same.layout)
            if names=={'historical_M0','full_A','full_B','full_C','full_D'}: label='historical M0 / full A–D'
            else:label='/'.join(same.layout).replace('local_A/local_C','local A/C').replace('local_B/local_D','local B/D')
            label_y=max(value,last_label_y+span*.08);last_label_y=label_y
            ax.annotate(label,(hinge,value),xytext=(.002,label_y),textcoords='data',fontsize=7,arrowprops=dict(arrowstyle='-',lw=.5,color='#888'))
        ax.set_xlabel('日尺度超阈负载代理');ax.set_ylabel('等待分钟' if m=='average_wait_min' else '洁污共占边分钟')
    finish('F20','静态负载代理与运行表现','tables/full_static_evaluation.csv; simulation_means.csv','若横坐标均为0，相关系数不可识别；不拟合回归线，不宣称代理具有预测效力。')
    g=pairs[(pairs.comparison=='local_D - local_A')&(pairs.scenario=='baseline')&(pairs.engine=='event')];fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,m,title in zip(axes,['average_wait_min','completion_rate_pct'],['等待时间差（分钟）','完成率差（百分点）']):
        r=g[g.metric==m].copy();labels=[f"需求{x.demand_scale:g}/容量{x.capacity_scale:g}"+('/停E1' if x.elevator_E1_closed else '') for _,x in r.iterrows()];y=np.arange(len(r));ax.errorbar(r.mean_difference,y,xerr=[r.mean_difference-r.ci_low,r.ci_high-r.mean_difference],fmt='o',capsize=3);ax.set_yticks(y,labels,fontsize=8);ax.axvline(0,c='gray',lw=.8);ax.set_xlabel(title)
    finish('F21','需求、容量与停梯扰动的配对效应','tables/simulation_paired.csv','扰动条件各10种子，基准20种子；E1通行边停用后重新寻路。跨医院泛化未验证。')
    return df,pairs

def main():
    inst,fm,art=static_tables();figures_static(inst,fm,art);df,pairs=dynamic_figures();csvout('figure_index.csv',INDEX)
    save(R/'analysis_summary.json',dict(runs=len(df),layouts=sorted(df.layout.unique()),base_runs=int(((df.demand_scale==1)&(df.capacity_scale==1)&(~df.elevator_E1_closed)&(df.engine=='event')).sum()),paired_rows=len(pairs),figures=len(INDEX),max_route_violations=int(df.route_rule_violations.max()),min_completion=float(df.completion_rate_pct.min())))
    announce('Analysis tables and figures generated')
if __name__=='__main__':main()
