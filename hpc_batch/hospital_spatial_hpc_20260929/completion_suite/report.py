from pathlib import Path
import json,csv,collections,statistics,hashlib
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;OUT=WORK/'空间布局实验重设计_20260929/全部补充实验分析'
def rd(n):return list(csv.DictReader((OUT/n).open(encoding='utf-8-sig')))
def table(rs,cols):
 return '\n'.join(['|'+'|'.join(cols)+'|','|'+'|'.join(['---']*len(cols))+'|']+['|'+'|'.join(str(r.get(c,'')) for c in cols)+'|' for r in rs])
failure_diagnosis=json.loads((OUT/'E10_失败诊断复核.json').read_text());
r=json.loads((OUT/'补充实验完整性核验.json').read_text());h=json.loads((ROOT/'history_audit/summary.json').read_text())
areas=rd('E07_面积可行性.csv');scale=rd('E09_规模与参考界限.csv');moves=rd('E11_调整数量约束.csv');stress=rd('E10_压力汇总.csv');fresh=rd('E08_从零生成.csv');failure=rd('E08_逐候选失败原因.csv');abl=rd('E03_同层消融配对.csv')
status=[]
for e,name,size,notes in [
 ('E01','历史方案全库审计',str(h['layout_records'])+'条文件记录','重复文件、完整空间状态和实际运行中心输入分别去重；不可比文件单列'),
 ('E02','相同预算方法比较','96次','沿用上一轮完整正式结果'),
 ('E03','同层选组消融','12次','与上一轮同起点同种子的P1/B3配对'),
 ('E04','四起点敏感性','复用96次','沿用上一轮分层分析'),
 ('E05','空间—运行排序','10候选 / 1000验证','候选库与训练规则冻结'),
 ('E06','新任务独立测试','800次','已冻结选择后执行，保留不利结果'),
 ('E07','面积及中心自由度','42次','可行、证明不可行、未知分开记录'),
 ('E08','从零分配及诊断反馈','30次','实验完成不等于生成方法成功'),
 ('E09','规模与参考解','150次 / 30实例','另有10个6科室实例穷举核对'),
 ('E10','新压力机制','400次','含同种子无扰动对照与组合压力'),
 ('E11','中心调整数量限制','18次','原可选项也已执行；不作为真实施工费用')]:status.append(dict(编号=e,项目=name,规模=size,状态='已执行并复核',说明=notes))
with (OUT/'E01-E11最终验收.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,status[0]);w.writeheader();w.writerows(status)
area_summary=[]
for pct in [0,4,6,7,8,10,12]:
 row={'面积放宽':str(pct)+'%'}
 for m,cn in [('fixed','固定中心'),('free','释放中心')]:
  ss=collections.Counter(x['state'] for x in areas if int(x['area'])==pct and x['scope']==m)
  row[cn]='；'.join({'feasible':'可行','proven_infeasible':'证明不可行','unknown_time_limit':'限时未知'}[k]+f' {v}/3' for k,v in ss.items())
 area_summary.append(row)
abrows=[]
for base in ['P1','B3']:
 ss=[float(x['difference']) for x in abl if x['baseline']==base]
 abrows.append({'对照':base,'同层组较优':sum(x<0 for x in ss),'相同':sum(x==0 for x in ss),'同层组较差':sum(x>0 for x in ss),'平均目标差':round(statistics.mean(ss),3)})
fr=[]
for m,cn in [('single','单次分配'),('multiple','多候选'),('diagnostic','诊断反馈')]:
 ss=[x for x in fresh if x['method']==m];valid=[x for x in ss if x['valid']=='True']
 fr.append({'方法':cn,'完整可行':f'{len(valid)}/10','平均候选数':round(statistics.mean(int(x['candidates']) for x in ss),2),'已证明的楼层排除约束':sum(int(x['cuts']) for x in ss),'不同成功楼层分配':len({x['assignment_hash'] for x in valid})})
sc=[]
for n in [6,10,14]:
 ex=[x for x in scale if int(x['size'])==n and x['method']=='exact'];row={'科室数':n,'完整参考已证优':str(sum(x['reference_proved']=='True' for x in ex))+'/10'}
 for m in ['B1','B2','B3','P1']:
  vals=[float(x['difference_pct']) for x in scale if int(x['size'])==n and x['method']==m];row[m+'平均差%']=round(statistics.mean(vals),3)
 sc.append(row)
mv=[]
for cap in ['0','4','8','12','16','unlimited']:
 ss=[x for x in moves if x['cap']==cap]
 mv.append({'调整上限':'不限制' if cap=='unlimited' else cap,'平均空间目标':round(statistics.mean(float(x['objective']) for x in ss),3),'最低观测目标':min(float(x['objective']) for x in ss),'实际调整数':','.join(x['changed_centers'] for x in sorted(ss,key=lambda x:x['seed']))})
st=[]
for rule in ['distance','linear']:
 for condition in ['control','demand_150','capacity_70','speed_80','combined']:
  base=next(x for x in stress if x['rule']==rule and x['setting']==condition and x['layout']=='M0')
  chosen=next(x for x in stress if x['rule']==rule and x['setting']==condition and x['layout']=='B1_other')
  st.append({'路径':rule,'压力':condition,'新方案等待min':round(float(chosen['average_wait_min']),3),'较M0等待差min':round(float(chosen['average_wait_min'])-float(base['average_wait_min']),3),
   '新方案配送准时%':round(float(chosen['delivery_on_time_all_generated_pct']),3),'较M0准时差pp':round(float(chosen['delivery_on_time_all_generated_pct'])-float(base['delivery_on_time_all_generated_pct']),3),'新方案失败任务数':chosen['failed_tasks']})
text=f'''# E01—E11 全部实验执行与分析

2026年9月29日。本报告补齐此前《空间布局实验重设计与已有数据分析》的E01—E11清单。上一轮96次空间比较、250次训练、1000次验证和800次独立测试全部保留。本轮新增272个超算作业，其中20个作业各含20次压力仿真；因此不能把272说成272次仿真，也不能把400次压力仿真再算成400个调度作业。

## 1. 逐项验收

{table(status,['编号','项目','规模','状态','说明'])}

“已执行并复核”表示预定设置、原始结果和约束/指标检查齐全，不表示假设全部成立，也不表示限时求解证明了全局最优。必要条件直接排除的设置保留证明记录；没有为了数量重复运行已知矛盾的MILP。

## 2. 历史方案不是独立样本库

共登记{h['layout_records']}条布局相关文件记录，对应{h['unique_raw_files']}份不同原始文件；在共同的paper_manual邻接、业务锁定和8%面积情景下，{h['statuses']['valid']}条记录通过完整空间审计。去重后为{h['unique_valid_complete_states']}种完整空间状态、{h['unique_valid_operational_inputs']}种中心停靠输入。相同中心的不同面积分配在当前中心停靠仿真中不应重复算作独立布局证据。

另有31条只含运行中心映射、88条小实例/不完整/不同规模记录，以及11条缺乏可读取完整空间状态的记录。7条不满足共同模型：其中3条来自12%面积情景，另外4条来自不同邻接设定；这表明它们不能直接混入8%主比较，不足以断言原实验本身无效。全部原文件快照、来源及SHA256均保存于 `hospital_spatial_hpc_20260929/history_audit/`。

## 3. E03：同层组不是自动更好或更差

差值定义为同层组目标减对照目标，负值才是改善。

{table(abrows,['对照','同层组较优','相同','同层组较差','平均目标差'])}

每组6个可移动科室，4个共同起点、3个种子、600秒。第5层只有4个可移动科室，因此固定组大小使其不属于同层组候选范围；不能把这一消融解释为只改变了“跨层协同”一个因素。原P1对B3的负面证据继续有效，不应因某一消融结果较好就重写成普遍优势。

## 4. E07：重新解释面积余量

{table(area_summary,['面积放宽','固定中心','释放中心'])}

这是固定历史楼层归属下的完整面积、邻接、中心与业务约束可行性检查。释放中心档的目标没有被最小化，不能把其可行解的距离目标与主实验最优观测值作算法优劣比较。0%和4%已违反至少一层的总面积必要条件；其三种种子记录不是三份独立统计证据。最低可行测试档也不等于连续面积参数上的精确最小值。

## 5. E08：从零生成是否成立

{table(fr,['方法','完整可行','平均候选数','已证明的楼层排除约束','不同成功楼层分配'])}

本实验没有导入历史楼层分配。两种多候选方法均最多5个候选；诊断组仅在独立层内可行性MILP证明不可行后，排除对应楼层科室组合。超时不产生不可行排除约束。本轮合计检验{len(failure)}个候选，失败状态汇总为{'；'.join('第'+key[0]+'层，'+('证明不可行' if key[1]=='floor_Infeasible' else key[1])+'：'+str(n)+'个' for key,n in collections.Counter((x['failure_floor'],x['status']) for x in failure).items())}。完整失败记录见 `E08_逐候选失败原因.csv`，每一候选的上层分配、下层状态和日志也保留。

若以上可行率不足以支撑从零生成，论文必须保留“既有楼层归属下的空间优化”边界，不能将上层有解当成整院布局有解。该实验回答的是当前实现和预算下的实际能力；既不证明问题全局不可行，也不保证延长预算就能成功。

## 6. E09：小规模参考解和界限

以下差异相对完整固定楼层MILP在120秒内获得的参考可行解；四个方法各60秒。负值意味着某方法优于限时参考解，参考尚未证优时这是允许的。

{table(sc,['科室数','完整参考已证优','B1平均差%','B2平均差%','B3平均差%','P1平均差%'])}

30例中共有{r['E09_proved']}例参考被证明最优；其余必须报告有效界限与参考可行解，不能标成最优差距。另对全部10个6科室实例枚举合法中心配置，独立核对MILP参考结果，见 `E09_六科室穷举独立核对.csv`。这些是构造的完整小医院模型，保留固定楼层、中心锁定、面积和邻接要求，但不包含真实医院的全部复杂性，不是额外30家真实医院。

## 7. E10：固定方案在新压力下的表现

保留上一轮选择的4个布局，不重选，不重训先验。以下摘录上一轮服务规则选中的B1_other与M0，其他布局全部结果也在表中。

{table(st,['路径','压力','新方案等待min','较M0等待差min','新方案配送准时%','较M0准时差pp','新方案失败任务数'])}

control为无扰动；demand_150为需求1.5倍；capacity_70为并发容量0.7倍；speed_80为速度0.8倍；combined同时施加三项。每条件10个新种子，任务哈希在所有布局和路径规则间配对一致。共400次仿真中失败任务总数为{r['stress_failed_tasks']}；已完成事件的容量与权限检查全部通过。失败任务不能从准时率分母中删除。

进一步重建预定路径后，{failure_diagnosis['counts'].get('planned_path_individual_capacity_infeasible',0)}个失败任务的路径包含容量小于单任务载荷的边；这种路径即使无人排队也不能运送该任务。另有{failure_diagnosis['counts'].get('queue_or_service_delayed_past_horizon',0)}个任务的路径容量可单独容纳且无排队时能在截止前结束，实际却因排队或服务延后超过仿真截止。完整分类见 `E10_失败原因分类.csv`。前一类证明所选路径不可执行，不证明所有备选路径都不可执行；当前路由只过滤权限而没有按单任务载荷过滤边容量，这一局限必须保留，不能把全部失败归咎于拥堵。

配对区间按10个种子重抽10000次，属于逐项描述性95%区间，没有同时置信保证；本轮不依显著性重新选择布局。等待/急诊时间条件于完成任务，必须结合失败数和全生成任务准时率解释。P95是各次仿真的分位数再作平均，不能说成合并全部任务的总体P95。

## 8. E11：调整数量与空间收益

{table(mv,['调整上限','平均空间目标','最低观测目标','实际调整数'])}

三次结果来自固定B3程序及201—203种子，时间均为600秒；上限约束按全院中心相对历史起点的变化数计算。限时搜索的曲线不必单调，不能删除“允许改动更多却没找到更好解”的点。零调整也允许面积份额重新分配，但中心距离目标不应变化。中心数不等于改造费用。

## 9. 图表、代码及复现入口

新增F07—F12共6组图，均提供SVG、PDF、PNG；加上上一轮12组，共18组。中文为微软雅黑，SVG使用字形路径，PDF嵌入字体。CSV保留每个实例/种子和全部不利结果。

- 运行与参数说明：`hospital_spatial_hpc_20260929/completion_suite/README.md`
- 冻结协议与哈希：同目录 `protocol.json`
- 原始补充结果：`hospital_spatial_hpc_20260929/completion_results/`
- 原始计算日志：`hospital_spatial_hpc_20260929/logs/completion_63083793_*.out/.err`
- 完整复核与源文件哈希：本目录 `补充实验完整性核验.json`

本轮补齐的是已列实验，不是把论文所有论断自动判为成立。论文需据正负证据修改贡献、适用范围和结论；当前交付没有覆盖原论文正文。
'''
(OUT/'全部实验结果与论文使用说明.md').write_text(text)
(WORK/'空间布局实验重设计_20260929/实验规划_全部执行后.csv').write_text((OUT/'E01-E11最终验收.csv').read_text(encoding='utf-8-sig'),encoding='utf-8-sig')
print('Saved final experiment report and E01-E11 ledger')
