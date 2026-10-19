#!/usr/bin/env python3
from research import *
import pandas as pd
import shutil
from mf_hflp.constants import FLOW_TYPE_TO_CLASS,FLOW_POLICY
from mf_hflp.sim.scenarios import BASE_COUNTS

def md(frame):
    frame=frame.copy()
    def cell(x):
        if isinstance(x,float):return '' if pd.isna(x) else f'{x:.5g}'
        return str(x).replace('|','/').replace('\n',' ')
    return '| '+' | '.join(map(str,frame.columns))+' |\n| '+' | '.join(['---']*len(frame.columns))+' |\n'+'\n'.join('| '+' | '.join(cell(x) for x in r)+' |' for r in frame.itertuples(index=False,name=None))

def main():
    inst,fm,art=prepared();summ=read(R/'analysis_summary.json');runs=pd.read_csv(T/'simulation_runs.csv');pairs=pd.read_csv(T/'simulation_paired.csv');static=pd.read_csv(T/'full_static_evaluation.csv');solver=pd.read_csv(T/'solver_results.csv');correct=pd.read_csv(T/'small_correctness.csv')
    actual=int((runs.execution=='executed').sum());aliases=len(runs)-actual
    group=pairs[(pairs.comparison=='local_D - local_A')&(pairs.demand_scale==1)&(pairs.capacity_scale==1)&(~pairs.elevator_E1_closed)&(pairs.engine=='event')]
    baseline_effect=group[group.scenario=='baseline'].set_index('metric')
    selected=group[group.metric.isin(['average_travel_time_min','average_wait_min','emergency_average_total_min','clean_dirty_edge_minute_conflicts'])][['scenario','metric','n','mean_difference','ci_low','ci_high']]
    stat=static.set_index('layout');improve=(stat.loc['historical_M0','efficiency']-stat.loc['local_D','efficiency'])/stat.loc['historical_M0','efficiency']*100
    tests=(LOG/'tests_research_final.log').read_text();testline=next((s for s in reversed(tests.splitlines()) if ' passed' in s),'请查看日志')
    report=f'''# 实验结果报告与论文使用边界

本报告由 `scripts/report.py` 从本目录JSON/CSV生成。原代码、历史布局、本次新增方法与重跑结果分别标记。本批次为公开资料重建和合成任务实验，不是医院实测或已完成工程应用验证。

## 一、已经完成什么

- 本机独立Python环境已建立；Gurobi受限版通过小模型求解验证。用户密钥的官方激活返回ERROR 203，完整授权未成功；完整模型使用HiGHS。
- 核心回归集：`{testline}`。旧网页/HPC等完整测试集仍有外部依赖或旧语义失败，首次日志保留，不声称原软件所有功能通过。
- 12组小实例与全部合法中心枚举匹配，最大目标误差 `{correct.absolute_error.max():.3g}`。
- 实际保存{len(solver)}份求解/启发式解记录；大模型可行性、导出中心与目标均另外验收。
- 仿真共{len(runs)}个逻辑配置记录，其中{actual}次实际执行、{aliases}条同状态别名复用。别名不是独立重复；另有固定中心整理前后的配对验收运行，见独立验收文件。
- {summ['base_runs']}条五情景主实验记录，种子101—120；其余为扰动和旧引擎比较。图与表的最新数量及来源以目录CSV为准。

## 二、必须直接报告的求解结果

{md(solver[solver.name.str.startswith('full_')][['name','status','objective','bound','gap','runtime','variables','constraints']])}

这些完整MILP在120秒预算下均保留可行解，Gap较大。它们在本次预算内未改善共同初解，不能用来证明全局最优或高效收敛。A/B/C/D原目标定义不同，原始目标值不能直接计算改善率。首批计时有同机其他计算负载，因此只作运行记录；强化效率另有后续串行重复试验。

## 三、本次新增局部方法及其实际增量

新增程序以历史M0可行布局为相同起点，枚举允许的单中心移动和双中心交换，以全量D—D需求目标排序。候选先经过位置、面积上界和锁定条件筛选，再用固定中心分配MILP判断是否存在满足面积、占用、邻接和锁定约束的解；仅接受可行且严格降低该配置目标的候选。最多60次分配检查、6轮；全部检查与接受轨迹保存。空间分配检查使用词典序整理程序，达到限时且未证明该阶段最优的候选被保守拒绝，拒绝并不证明该中心安排不可行。

该方法是本次整理新增代码，不属于学生历史完成内容；属于可核验的方法/工程改进。其是否具有文献意义上的新颖性还需研究现状比对，不能直接命名为新算法并宣称首创。局部搜索没有全局下界，Gap留空。

统一类网络、完整OD重新评分如下：

{md(static[['layout','efficiency','hinge','shared_load_proxy']])}

在此统一静态指标下，local_D相对历史M0可行初解降低效率成本约 **{improve:.2f}%**。这个比例仅指本批次完整内部D—D负载距离指标，不是仿真总耗时改善率、不含所有出入口/内部服务点任务段，也不是与全局最优的差距。

常规日尺度下，惩罚项为零；local_A与local_C、local_B与local_D得到相同中心布局。由此只能说明本次数据和阈值下惩罚未提供可观察的额外决策贡献。容量×0.02的技术压力试验使代理进入活跃范围，但不能据此反推真实医院需要这种容量设置。

## 四、运行层面是否有效

**静态成本降低没有转化为全部运行指标改善。** 常态情景下，local_D相对local_A的平均等待增加{baseline_effect.loc['average_wait_min','mean_difference']:.4f}分钟，急救总时长增加{baseline_effect.loc['emergency_average_total_min','mean_difference']:.4f}分钟，洁污共占增加{baseline_effect.loc['clean_dirty_edge_minute_conflicts','mean_difference']:.2f}边分钟；全生成配送任务准时率提高{baseline_effect.loc['delivery_on_time_all_generated_pct','mean_difference']:.2f}个百分点。必须一起报告这些权衡，不能只选择有利指标。指定电梯停用扰动中，最差完成率为{summ['min_completion']:.1f}%，不能宣称任意停梯仍可稳定运行。

以下是local_D减local_A的配对差，负值代表对应时间或共占指标下降；不利方向同样保留。

{md(selected)}

该表以同一情景同一测试种子为配对单位，95%区间来自10,000次种子bootstrap。区间未做多重比较校正，不把落在零的一侧简单等同于已证明临床或工程价值。相对原始配置的完整比较见 `tables/simulation_paired.csv` 和F17；准时率、完成率、P95等待均在完整表中。

原始配置、历史M0、历史M2、四种完整MILP和四种局部布局是不同来源；历史布局只做统一版本重评价，不改写为本次重新优化。完全相同中心和运行状态的配置通过别名复用减少重复计算，统计样本量始终按独立种子计算。

面积敏感性补充：在不改变既定中心的条件下，历史M0、local_A、local_D在0%和4%位置面积扩张时均无可行分配，在8%和12%时可行。这只是所测固定中心布局的结论，不证明其他中心配置也不可行；完整记录见 `tables/area_fixed_centers.csv`。

## 五、正确性与计量修复

1. 中心显式导出，分配整理不再因最大份额改变仿真停靠位置。
2. 仿真距离改为实际路径边长之和；行走、容量等待和停留分别计量。
3. 新引擎按实际到达边的时间派发；两任务微例显示旧整链预约会把晚到任务提前占用后续通道。新引擎仍是离散分钟容量模型，未模拟真实电梯调度、楼梯、对向交通或人员行为。
4. 通行违规由路径逐边检查；未完成任务保留；配送准时率新增全体生成任务分母。
5. 自动补连通边采用确定遍历顺序。建筑边和外部入口固定，内部药房/血库等服务点随中心移动。固定顺序前后全部OD距离、路径及无向物理边一致的证明见 `determinism_equivalence.json`，因此早期优化目标仍可复核；试运行仿真另行归档，正式批次重跑。
6. 不从PuLP的笼统状态认定最优；保存原生HiGHS状态、有效界、Gap和整数可行性。
7. 优化OD仅统计原链中相邻的D—D段，不跳过服务点后把两侧D串成新段。非D停靠点包括外部入口和药房、血库等内部服务点；这些相关段目前只在运行评价中计入。它是明确的优化范围限制，尚不是所有任务成本的完整优化。

## 六、哪些论文结论可以写，哪些不能写

可写：小实例验证表明实现与枚举目标一致；显式中心与固定版本消除了若干评价口径冲突；本次新增可行性校验局部搜索改善了所定义的静态目标；运行效果存在指标权衡，应报告配对差与区间；在常规日尺度下超阈代理未体现增量作用。

不能写：已取得无限制Gurobi授权；所有完整实例达到最优；惩罚降低了感染风险；所有指标均改善；重建输入已由医院核签；已有跨医院泛化证据；新增局部方法就是学生原先PPT中已实现的算法；对照原论文直接宣称首创。

仍须注意：交通网络把部分位置邻接当成内部连接，并自动连接不连通分量，需逐边确认实际门、廊道与权限。四类优化policy与细任务policy存在聚合差异，例如急救被归P而运行采用clinical、部分血制品和遗体任务有独立权限。容量和速度是合成参数；日通量代理忽略边占用持续时间及峰值。已有五情景与扰动只能说明当前重建案例的条件稳定性。

## 七、最需要继续补强的工作

1. 若要以完整MILP为主方法：提高统一预算、尝试更好且一致的初解与更强模型，并保留限时下界。现有约76%的Gap不能被文字掩盖。
2. 若以新增局部方法为主线：补充多起点、邻域与分配检查消融，增加不同规模/其他案例，说明拒绝限时候选的保守性；不要只与未改善初解的短时MILP比较就宣称算法优越。
3. 校准或重新设计日负载代理；把时段、边占用时间、细任务权限、内部服务点和固定外部入口纳入更一致的优化模型。未完成前将惩罚贡献降级。
4. 取得实际入口、通行边、面积与业务约束的人工核验；缺乏这些资料时保留“重建原型”定位。
5. 根据本次真实结果修改摘要、方法、实验及结论，统一新旧名称和计量单位。此前62页论文初稿不应直接附上本批次图片后当作定稿。

完整复现步骤见《操作指南.md》，修改清单见《代码修改与论文同步说明.md》。
'''
    (ROOT/'docs/实验结果报告.md').write_text(report)
    # Paper table pack: retain prior narrative tables only as draft-source tables,
    # replace all experimental cells with machine-readable current data.
    import runpy
    oldpath=ROOT.parent/'硕士论文完整初稿/_build/assets.py'
    old=read(ROOT/'config/narrative_tables.json')
    pack=ROOT/'论文插入材料';pack.mkdir(exist_ok=True);(pack/'tables').mkdir(exist_ok=True)
    mapping={};status=[]
    def table(code,title,frame,source,state='已生成；范围见注释'):
        frame.to_csv(pack/f'tables/{code}.csv',index=False,encoding='utf-8-sig');mapping[code]=(title,frame,source);status.append(dict(table=code,title=title,source=source,status=state))
    for code in ['T01','T02','T06','T07','T08','T11','T23']:
        if code in old:
            obj=old[code];table(code,obj['title'],pd.DataFrame(obj['rows'],columns=obj['headers']),'原论文初稿说明性表格；须按新协议同步','说明性初稿；非新增实验结论')
    table('T03','贡献与证据分级',pd.DataFrame([
        ['类网络建模','有实现/枚举/消融/配对运行','方法扩展；不宣称首次'],['日负载惩罚','常规为零，压力条件可激活','核心贡献尚不成立'],['显式中心与整理','映射/时序/配对不变量通过','工程可靠性贡献'],['新增局部搜索','候选日志/空间审计/完整评分/运行结果','本次新增；新颖性待文献检验']],columns=['内容','证据','分级']),'results/; tests/')
    table('T04','场景规模与面积',pd.DataFrame([dict(楼层=f,位置数=len(inst.locations_on_floor(f)),可用面积=sum(inst.area_location[i] for i in inst.locations_on_floor(f))) for f in inst.floors]),'data/base/；面积按+8%配置，非现场改造量')
    table('T05','输入数据与哈希',pd.DataFrame([dict(文件=k,SHA256=v) for k,v in read(ROOT/'manifests/frozen_inputs_and_code.json').items() if k.startswith('data/')]),'manifests/frozen_inputs_and_code.json')
    table('T08','细任务与优化类别',pd.DataFrame([dict(任务=k,类=FLOW_TYPE_TO_CLASS[k],优化policy=FLOW_POLICY[FLOW_TYPE_TO_CLASS[k]],日基础数量=v) for k,v in BASE_COUNTS.items()]),'src/mf_hflp/constants.py; sim/scenarios.py；细policy以源码为准')
    table('T09','交通边参数',pd.read_csv(T/'network_edges.csv'),'冻结网络；capacity为原合成容量，hazard仅数值权重')
    table('T10','正式批次配置',pd.DataFrame([dict(参数=k,值=json.dumps(v,ensure_ascii=False)) for k,v in read(R/'frozen/config.json').items()]),'results/frozen/config.json')
    table('T12','消融配置',pd.DataFrame([['A','公共','0'],['B','分类','0'],['C','公共','10'],['D','分类','10']],columns=['配置','网络','rho']),'同一组内需求/可行域一致；full与local不直接混比')
    table('T13','小实例正确性',correct,'tables/small_correctness.csv')
    env=read(ROOT/'manifests/environment.json');table('T14','环境与版本',pd.DataFrame([dict(参数=k,值=json.dumps(v,ensure_ascii=False)) for k,v in env.items()]),'manifests/environment.json')
    table('T15','求解状态界与效率',solver,'tables/solver_results.csv；串行重复另见efficiency_serial_repeats.csv')
    table('T16','筛选覆盖与质量',pd.read_csv(T/'od_coverage.csv'),'完整OD覆盖；质量/时间另见technical_sensitivity.csv')
    table('T17','固定中心分配整理',pd.read_csv(T/'polishing.csv'),'tables/polishing.csv；本批已整理初解多为幂等检查')
    table('T18','消融与敏感性',pd.read_csv(T/'technical_sensitivity.csv'),'技术实例；完整运行配对另见T20')
    table('T19','运行记录计数',runs.groupby(['layout','engine','execution']).size().reset_index(name='记录数'),'别名非独立样本；训练/测试种子分离')
    table('T20','五情景配对效果',pairs[(pairs.demand_scale==1)&(pairs.capacity_scale==1)&(~pairs.elevator_E1_closed)&(pairs.engine=='event')],'tables/simulation_paired.csv')
    heat=T/'F19_heatmap.csv';table('T21','关键通道平均与峰值负载',pd.read_csv(heat).groupby(['layout','edge']).mean_load.agg(['mean','max']).reset_index(),'tables/F19_heatmap.csv；5分钟聚合值，非一分钟峰值')
    table('T22','需求容量与停梯扰动',pairs[(pairs.demand_scale!=1)|(pairs.capacity_scale!=1)|(pairs.elevator_E1_closed)],'合成扰动；固定中心面积敏感性另见tables/area_fixed_centers.csv；跨医院未验证')
    # Remove duplicate status rows when refreshed T08 overrides earlier narrative table.
    status=list({r['table']:r for r in status}.values());csvout('paper_table_index.csv',status)
    chunks=['# 论文表格插入包\n\n说明表仍需导师检查，结果表来自本批次原始记录。较长CSV应按研究问题拆成主表和附表，不建议全部塞入正文。\n']
    for code,(title,frame,source) in sorted(mapping.items()):
        chunks.append(f'## {code} {title}\n\n来源/边界：{source}\n\n'+md(frame.head(25))+ ('\n\n超过25行，完整内容见CSV。' if len(frame)>25 else '')+'\n')
    (pack/'论文表格.md').write_text('\n'.join(chunks))
    # Standalone XeLaTeX appendix, not an invented SJTU official template.
    tex=[r'\documentclass[UTF8,a4paper]{ctexart}',r'\usepackage[margin=2.5cm]{geometry}',r'\usepackage{graphicx,longtable,booktabs,hyperref}',r'\title{医院多流布局优化：可复现实验插入材料}',r'\author{作者信息待填写}',r'\date{}',r'\begin{document}',r'\maketitle',r'\section{使用说明}',
         '本附件为规范中文结构，不代表上海交通大学官方格式。结果来自公开资料重建与合成任务。完整MILP为限时可行解；新增局部搜索不提供全局最优性证明。正式论文须同步修改方法、单位和研究贡献。']
    for row in pd.read_csv(T/'figure_index.csv').to_dict('records'):
        tex += [r'\begin{figure}[p]\centering',r'\includegraphics[width=0.95\textwidth,height=0.78\textheight,keepaspectratio]{../'+row['file']+'}',r'\caption{'+row['title'].replace('_',r'\_')+'}',r'\label{fig:new-'+row['id'].replace('_','-')+'}',r'\end{figure}']
    tex += [r'\end{document}'];(pack/'实验图集.tex').write_text('\n'.join(tex))
    shutil.copy2(ROOT/'docs/实验结果报告.md',pack/'可引用实验文字.md')
    gap=[
        ['G01','已完成','12配置枚举匹配；并非大模型最优证明'],['G02','部分完成','q覆盖和6功能技术质量已补；完整规模q100求解尚缺'],['G03','已完成技术验收','10对整理与动态不变量；多为幂等性，不能声称新获整理收益'],['G04','部分完成','三规模静态消融、ρ及压力条件、完整局部布局运行；未做各技术规模10种子动态评价'],['G05','部分完成','环境、界、Gap已补；串行强化3次及轨迹；完整模型更大统一预算仍需补'],['G06','已完成限定范围','原配置/历史/完整MILP/新增局部中心布局与审计；非施工布局'],['G07','已完成','新引擎微例、确定性、独立种子、配对区间'],['G08','已完成限定范围','11布局五情景20种子逻辑记录；相同状态别名不可计为新样本'],['G09','部分完成','代表性边分钟轨迹与代理图；代理为零无法识别相关性'],['G10','部分完成','需求/容量倍率、停E1、固定中心面积敏感性；跨医院未做'],['G11','待外部核验','实际入口、门廊、业务约束、容量标定、专家意见'],['G12','部分完成','报告可引用；创新主张需按负结果收缩'],['ACK01','待作者填写','不得代编真实致谢'],['ACH01','待作者填写','不得代编成果']]
    csvout('论文待补项目最新状态.csv',[dict(编号=a,状态=b,说明=c) for a,b,c in gap])
    announce('Chinese results report and paper insertion pack saved')
if __name__=='__main__':main()
