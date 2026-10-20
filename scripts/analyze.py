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
    fig.text(.01,.01,note or 'Reconstruction from public data and synthetic demand experiments; not measured in a hospital.',fontsize=8,color='#444')
    fig.tight_layout(rect=(0,.055,1,.95));fig.savefig(F/f'{id}.pdf',bbox_inches='tight');fig.savefig(F/f'{id}.png',dpi=170,bbox_inches='tight');plt.close(fig)
    INDEX.append(dict(id=id,title=title,file=f'figures/{id}.pdf',source=source,note=note,status='generated'))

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
    ax.set_aspect('equal');ax.set_title(f'Floor {floor}',fontsize=9);ax.set_xlabel('Reconstructed plan x');ax.set_ylabel('Reconstructed plan y')

def figures_static(inst,fm,art):
    hospital_network=network(load_simulation_data()['alloc_1'])
    diagram('F01','Scope of the study and levels of validation',['Reconstructed building\nfunctions and demand','Permission and path\nlayout model','Time-limited solve\nfeasibility audit','Independent task simulation\neffects and limits'],'The object of study is a reconstructed prototype; spatial safety and real operational usability require separate review.','results/frozen/config.json')
    diagram('F02','Research questions and evidence chain',['Q1 permission network\nexhaustive enumeration and ablation','Q2 load proxy\ncounterexamples and sensitivity','Q3 computational cost\ncoverage and bounds','External operational evaluation\npaired-seed intervals'],'Zero penalty, performance degradation and non-convergence within the time limit are all retained as research results.','tables/small_correctness.csv; mechanism_ablation.csv; simulation_paired.csv')
    fig,axes=plt.subplots(1,5,figsize=(16,4))
    for floor,ax in enumerate(axes,1):draw_network(ax,hospital_network,floor)
    finish('F03','Reconstructed floors and circulation network','data/simulation/layout.json; distance.json','Plan units are reconstructed coordinates; dashed lines are inferred connections and have not been verified on site.')
    fig,ax=plt.subplots(figsize=(7,4));ax.axis('off')
    positions=[(.15,.5),(.5,.5),(.85,.5)]
    for (x,y),label in zip(positions,['L1\ncentre x=1\nshare t=0.2','L2\noccupancy w=1\nshare t=0.8','L3\ncirculation node\ncarries no functional area']):ax.text(x,y,label,ha='center',va='center',transform=ax.transAxes,bbox=dict(boxstyle='round',fc='#edf3f5',pad=.7))
    ax.annotate('occupancy adjacency',xy=(.38,.72),xytext=(.15,.72),arrowprops=dict(arrowstyle='<->',color='#d97706'),xycoords='axes fraction');ax.annotate('actual traversable edge',xy=(.77,.27),xytext=(.5,.27),arrowprops=dict(arrowstyle='<->',color='#174a73'),xycoords='axes fraction')
    finish('F04','Centres, occupancy shares and circulation edges are modelled separately','tests/test_research_protocol.py','Definitional illustration, not a solved hospital layout; explicit centres are not back-inferred from the largest share; some existing circulation connections still borrow spatial adjacency and must be verified on site.')
    diagram('F05','Provenance tracking of figure results',['Raw inputs\nSHA-256','Frozen network/OD\nconfiguration and seeds','Solution and run JSON\nnative status/bound','CSV → PNG/PDF\nverification script'],'See manifests/; the shared package excludes licences, private keys and virtual environments.','manifests/frozen_inputs_and_code.json')
    # Show a same-floor OD with a large policy-dependent distance difference.
    candidates=[(art.distance('W',i,j)-art.distance('P',i,j),i,j) for i in range(1,89) for j in range(i+1,89) if inst.floor_of[i]==inst.floor_of[j]]
    _,i,j=max(candidates);fig,axes=plt.subplots(1,4,figsize=(14,4))
    pathrows=[]
    for k,ax in zip('PSMW',axes):
        for eid in art.path_edges(k,i,j):
            e=art.edges[eid];xa,ya=e['x_a'],e['y_a']+60*(e['floor_a']-1);xb,yb=e['x_b'],e['y_b']+60*(e['floor_b']-1)
            ax.plot([xa,xb],[ya,yb],c=PALETTE['PSMW'.index(k)],marker='.',lw=2,ls='--' if 'inferred' in e['category'] else '-')
            pathrows.append(dict(flow=k,origin=i,destination=j,edge=eid,**e))
        ax.set_title(f'{k}: L{i} → L{j}\nlength {art.distance(k,i,j):.2f}');ax.set_xlabel('x');ax.set_ylabel('y + 60x(floor-1)')
    csvout('F06_paths.csv',pathrows);finish('F06','Path comparison of flow classes for the same OD','tables/F06_paths.csv','Floors are manually offset on the vertical axis; the distance is the sum of the raw edge lengths, and the line style marks inferred connections.')
    c=pd.read_csv(T/'small_correctness.csv');fig,axes=plt.subplots(1,3,figsize=(11,3.5))
    for (n,g),ax in zip(c.groupby('n_functions'),axes):
        ax.bar(g.name.str[-1],g.enumerated_best,color=PALETTE);ax.set_title(f'{n} functions: {g.enumerated.iloc[0]} enumerated');ax.set_ylabel("Each configuration's own objective");ax.set_ylim(bottom=0)
    finish('F07','Degenerate and non-degenerate small instances with enumeration checks','tables/small_correctness.csv','A/C use the public network, B/D use an analogous network; this figure compares optimal values of different objectives and must not be used directly to compute a method improvement rate.')
    xx,yy=np.meshgrid(np.linspace(0,100,101),np.linspace(0,100,101));fig,axes=plt.subplots(1,2,figsize=(10,4))
    for ax,z,title in [(axes[0],np.maximum(0,xx+yy-60),'Over-threshold load max(0, LC+LD-60)'),(axes[1],np.minimum(xx,yy),'Daily load overlap proxy min(LC,LD)')]:
        im=ax.imshow(z,origin='lower',extent=(0,100,0,100),aspect='auto',cmap='viridis');fig.colorbar(im,ax=ax);ax.set_title(title,fontsize=10);ax.set_xlabel('LC');ax.set_ylabel('LD');ax.scatter([100,30],[0,20],c='red',marker='x')
    finish('F08','Over-threshold load cannot replace clean-dirty co-occupancy','src/mf_hflp/evaluator.py','Counterexample to an arithmetic definition; not an observation from a hospital experiment, and not an infection probability.')
    diagram('F09','Execution and acceptance workflow',['prepare\nfreeze data','small / full\nsolve and accept','polish / simulate\nlayouts and tasks','analyze / verify\nfigures and deliverables'],'Any configuration without a feasible solution keeps its failure record and is not included in the effect evaluation.','scripts/research.py')
    se=pd.read_csv(T/'technical_sensitivity.csv');q=se[se.kind=='q'].sort_values('value');fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    axes[0].plot(q.value,q.efficiency,'o-',color=PALETTE[0]);axes[0].set_ylabel('Complete OD score (load units x distance)')
    axes[1].plot(q.value,q.runtime,'o-',color=PALETTE[1]);axes[1].set_ylabel('Solver call seconds')
    for ax in axes:ax.set_xlabel('Retained fraction of non-zero OD pairs q (%)');ax.set_xticks([10,25,50,100])
    finish('F10','Complete score and computational cost of demand screening','tables/technical_sensitivity.csv; od_coverage.csv','Technical instance with 6 functions / 9 locations; the complete score is recomputed uniformly. The first batch suffered parallel load, so the times are descriptive only.')
    if (T/'polishing.csv').exists():
        po=pd.read_csv(T/'polishing.csv');fig,ax=plt.subplots(figsize=(9,4));x=np.arange(len(po));ax.bar(x-.18,po.before,.36,label='before polishing');ax.bar(x+.18,po.after,.36,label='after polishing');ax.set_xticks(x,po.name.str.replace('_historical','').str.replace('_warm_start',''),rotation=20);ax.set_ylabel('Number of function-location occupancy relations');ax.legend()
        finish('F11','Paired results of polishing the fixed-centre assignments','tables/polishing.csv','The number of occupancy relations is not a physical room count; the invariants of the centres, the main objective and the simulation mapping are documented in the audit.')
    ab=pd.read_csv(T/'mechanism_ablation.csv');fig,axes=plt.subplots(1,3,figsize=(11,3.6))
    for (n,g),ax in zip(ab.groupby('n'),axes):
        ax.bar(g.config,g.efficiency,color=PALETTE);ax.set_title(f'{n}-function technical instance');ax.set_ylabel('Complete score on the unified analogous network');ax.set_ylim(bottom=0)
    finish('F12','Unified score of the four network and penalty configurations','tables/mechanism_ablation.csv','Time-limited solutions retain the gap; a single solve has no statistical interval; when the day-scale penalty is inactive it must not be claimed to be effective.')
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    for kind,label in [('rho','normal capacity'),('stress_rho','capacity x0.02 technical stress')]:
        g=se[se.kind==kind].sort_values('value')
        axes[0].plot(g.value,g.efficiency,'o-',label=label);axes[1].plot(g.value,g.hinge,'o-',label=label)
    for ax in axes:ax.set_xscale('symlog',linthresh=1);ax.set_xlabel('Penalty weight rho');ax.legend(fontsize=8)
    axes[0].set_ylabel('Complete OD efficiency cost');axes[1].set_ylabel('Over-threshold load proxy')
    finish('F13','Active range and cost of the penalty weight','tables/technical_sensitivity.csv','Capacity x0.02 is a deliberately constructed technical stress condition, not a calibrated hospital capacity.')
    serial=T/'efficiency_serial_repeats.csv'
    if serial.exists():
        frame=pd.read_csv(serial);fig,axes=plt.subplots(1,2,figsize=(11,4));trace_rows=[]
        for strong,label,color in [(0,'not strengthened',PALETTE[0]),(1,'right-marginal strengthened',PALETTE[1])]:
            tr=pd.DataFrame(read(LOG/f'efficiency_r0_s{strong}.log.trace.json'))
            for key,style in [('incumbent','-'),('bound','--')]:
                valid=tr[key].notna() & (tr[key].abs()<1e20)
                axes[0].step(tr.loc[valid,'seconds'],tr.loc[valid,key],where='post',label=label+(' feasible objective' if key=='incumbent' else ' lower bound'),c=color,ls=style)
            trace_rows += [dict(strengthened=strong,**row) for row in tr.to_dict('records')]
            group=frame[frame.strengthened==bool(strong)]
            axes[1].scatter([strong]*len(group),group.runtime,label=label,c=color)
        axes[0].set_xlabel('Solver runtime seconds');axes[0].set_ylabel('Objective and lower bound of the same model');axes[0].legend(fontsize=7)
        axes[1].set_xticks([0,1],['not strengthened','right-marginal strengthened']);axes[1].set_ylabel('Call elapsed time (s, including the build interface)')
        csvout('F14_native_trace.csv',trace_rows)
        finish('F14','Serial strengthening control on the same model and native traces','tables/efficiency_serial_repeats.csv; F14_native_trace.csv','Left: first-round native callbacks; right: 3 timing repetitions with the same search seed, not 3 independent samples of a randomised algorithm.')
    else:
        raise RuntimeError('Run scripts/efficiency.py serially before plotting F14')
    choices=['as_built','historical_M0','local_A','local_D'];present=[k for k in choices if (R/f'layouts/{k}.json').exists()];fig,axes=plt.subplots(len(present),5,figsize=(17,3*len(present)),squeeze=False)
    for r,k in enumerate(present):
        alloc=read(R/f'layouts/{k}.json');centers=allocation_to_centers(alloc)
        for fl,ax in enumerate(axes[r],1):draw_network(ax,hospital_network,fl,centers);ax.set_title(f'{k} / floor {fl}',fontsize=9)
    finish('F15','Explicit-centre layouts of the complete case','results/layouts/*.json','Shows centre positions only and does not replace room area subdivision or a construction plan; historical_M0 is the old solution re-evaluated.')
    details=F/'layout_details';details.mkdir(exist_ok=True)
    for k in present:
        centers=allocation_to_centers(read(R/f'layouts/{k}.json'))
        for floor in range(1,6):
            fig,ax=plt.subplots(figsize=(8,6));draw_network(ax,hospital_network,floor,centers);ax.set_title(f'{k} / floor {floor} / explicit centres (not a construction layout)');fig.tight_layout()
            fig.savefig(details/f'{k}_floor{floor}.pdf',bbox_inches='tight');plt.close(fig)
    tiny=runpy.run_path(str(ROOT/'tests/test_research_protocol.py'));flows=[tiny['flow']('A',0,['A','C']),tiny['flow']('B',8,['B','C'])];old=SimulationEngine(tiny['TinyNetwork']()).run(flows);new=EventSimulationEngine(tiny['TinyNetwork']()).run(flows)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5));tr=[]
    for ax,res,label in zip(axes,[old,new],['whole-route booking (old)','actual edge-arrival dispatch (new)']):
        for yi,r in enumerate(res['flows']):
            for seg in r['segments']:
                ax.broken_barh([(seg['t0'],seg['t1']-seg['t0'])],(yi-.25,.5),facecolors=PALETTE[yi]);ax.text((seg['t0']+seg['t1'])/2,yi,f"{seg['a']}-{seg['b']}",ha='center',va='center',fontsize=8);tr.append(dict(engine=label,task=r['id'],**seg))
        ax.set_yticks([0,1],['task A','task B']);ax.set_xlim(0,22);ax.set_title(label);ax.set_xlabel('minutes')
    csvout('F16_micro_trace.csv',tr);finish('F16','Timing counterexample for early booking of a downstream corridor','tables/F16_micro_trace.csv','A hand-built micro example with two tasks, where the actual run produces the time intervals; resource capacity is 1, first-come-first-served and non-preemptive.')

def dynamic_figures():
    df=pd.read_csv(T/'simulation_runs.csv');base=df[(df.demand_scale==1)&(df.capacity_scale==1)&(~df.elevator_E1_closed)&(df.engine=='event')]
    comparisons=[(a,b) for a,b in [('local_D','as_built'),('local_D','local_A'),('local_B','local_A'),('full_D','full_A'),('historical_M2','historical_M0')] if a in set(df.layout) and b in set(df.layout)]
    pairs=paired_rows(df,comparisons);pairs.to_csv(T/'simulation_paired.csv',index=False,encoding='utf-8-sig')
    base.groupby(['layout','scenario']).mean(numeric_only=True).to_csv(T/'simulation_means.csv',encoding='utf-8-sig')
    use=pairs[(pairs.demand_scale==1)&(pairs.capacity_scale==1)&(~pairs.elevator_E1_closed)&(pairs.engine=='event')]
    metrics=['average_travel_time_min','average_wait_min','emergency_average_total_min','clean_dirty_edge_minute_conflicts'];names=['Travel time difference (min)','Waiting time difference (min)','Emergency total time difference (min)','Clean-dirty co-occupancy difference (edge-minutes)']
    for suffix,comp in [('',comparisons[0]),('_vs_A',('local_D','local_A'))]:
        if comp not in comparisons:continue
        g=use[use.comparison==' - '.join(comp)];fig,axes=plt.subplots(1,4,figsize=(15,4.5))
        for ax,m,label in zip(axes,metrics,names):
            rows=g[g.metric==m];y=np.arange(len(rows));ax.errorbar(rows.mean_difference,y,xerr=[rows.mean_difference-rows.ci_low,rows.ci_high-rows.mean_difference],fmt='o',capsize=3);ax.axvline(0,c='gray',lw=.8);ax.set_yticks(y,rows.scenario,fontsize=8);ax.set_xlabel(label)
        finish('F17'+suffix,'Paired effects across the five scenarios: '+' − '.join(comp),'tables/simulation_paired.csv','20 independent test seeds per scenario; 10000 paired bootstrap resamples over seeds, pointwise 95% intervals, without multiple-comparison correction.')
    g=base[base.scenario=='baseline'];fig,axes=plt.subplots(1,3,figsize=(11,4))
    for ax,m,label in zip(axes,metrics,names):
        sub=g[g.layout.isin(['local_A','local_D'])].pivot(index='seed',columns='layout',values=m)
        if set(['local_A','local_D']).issubset(sub):
            for _,row in sub.iterrows():ax.plot([0,1],row[['local_A','local_D']],'-o',alpha=.5,lw=.7,ms=3)
        ax.set_xticks([0,1],['A public no penalty','D classified with penalty']);ax.set_ylabel(label.replace(' difference',''))
    finish('F18','Run distributions by seed in the baseline scenario','tables/simulation_runs.csv','Lines connect identical task lists; a single task is not treated as an independent repeat.')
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
            im=ax.imshow(matrix,aspect='auto',extent=(0,1800,len(keys),0),vmin=0,vmax=max(e['capacity'] for t in traces.values() for e in t['edge_stats']),cmap='viridis');ax.set_yticks(np.arange(len(keys))+.5,[f'{a} / {b}' for a,b in keys],fontsize=6);ax.set_xlabel('minutes');ax.set_title(k+' / baseline / seed 101');plt.colorbar(im,ax=ax,label='Mean occupancy units per 5 minutes')
            heatrows += [dict(layout=k,edge=f'{a}|{b}',minute_5min=bucket*5,mean_load=matrix[i,bucket]) for i,(a,b) in enumerate(keys) for bucket in range(360)]
        csvout('F19_heatmap.csv',heatrows);finish('F19','Time-of-day load of the critical corridors','tables/F19_heatmap.csv; results/runs/*trace.json.gz','The same set of high-load corridors; the displayed occupancy load is not equated with clean-dirty co-occupancy or infection risk.')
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
        ax.set_xlabel('Day-scale over-threshold load proxy');ax.set_ylabel('Waiting minutes' if m=='average_wait_min' else 'Clean-dirty co-occupancy edge-minutes')
    finish('F20','Static load proxy against operational performance','tables/full_static_evaluation.csv; simulation_means.csv','If all values on the x-axis are 0 the correlation coefficient is not identifiable; no regression line is fitted and no predictive power of the proxy is claimed.')
    g=pairs[(pairs.comparison=='local_D - local_A')&(pairs.scenario=='baseline')&(pairs.engine=='event')];fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,m,title in zip(axes,['average_wait_min','completion_rate_pct'],['Waiting time difference (min)','Completion rate difference (pp)']):
        r=g[g.metric==m].copy();labels=[f"demand {x.demand_scale:g} / capacity {x.capacity_scale:g}"+('/E1 off' if x.elevator_E1_closed else '') for _,x in r.iterrows()];y=np.arange(len(r));ax.errorbar(r.mean_difference,y,xerr=[r.mean_difference-r.ci_low,r.ci_high-r.mean_difference],fmt='o',capsize=3);ax.set_yticks(y,labels,fontsize=8);ax.axvline(0,c='gray',lw=.8);ax.set_xlabel(title)
    finish('F21','Paired effects of demand, capacity and elevator-outage perturbations','tables/simulation_paired.csv','10 seeds per perturbation condition and 20 baseline seeds; paths are recomputed after the E1 traversable edge is disabled. Cross-hospital generalisation is unverified.')
    return df,pairs

def main():
    inst,fm,art=static_tables();figures_static(inst,fm,art);df,pairs=dynamic_figures();csvout('figure_index.csv',INDEX)
    save(R/'analysis_summary.json',dict(runs=len(df),layouts=sorted(df.layout.unique()),base_runs=int(((df.demand_scale==1)&(df.capacity_scale==1)&(~df.elevator_E1_closed)&(df.engine=='event')).sum()),paired_rows=len(pairs),figures=len(INDEX),max_route_violations=int(df.route_rule_violations.max()),min_completion=float(df.completion_rate_pct.min())))
    announce('Analysis tables and figures generated')
if __name__=='__main__':main()
