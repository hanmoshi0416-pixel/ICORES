"""Summarize all completed development trials, never cherry-pick runs."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent
rows=[]
for p in sorted((ROOT/'pilot').glob('*/result.json')):
    row=json.loads(p.read_text());row['run_id']=p.parent.name
    s=json.loads((p.parent/'solution.json').read_text())
    row['center_signature']=str(sorted(s['centers'].items()))
    rows.append(row)
if not rows:raise SystemExit('No completed trials')
with (ROOT/'开发试运行结果.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
text=['# 空间布局开发试运行结果','',f'已完成{len(rows)}/12次。以下均为本机开发试验，不与超算正式试验混合。',
      '每次180秒总预算、2线程；本机同时运行两个进程。初始解目标13670。',
      '共同模型采用两侧边际等式线性化；与旧版本直接比较时，模型实现和预算均有变化，不能单独归因于算法。',
      '','|方法|种子|最终目标|改善率|实际秒|变化中心数|峰值内存MB|完整审计|','|---|---:|---:|---:|---:|---:|---:|---|']
for r in rows:
    text.append(f"|{r['method']}|{r['seed']}|{r['final_objective']}|{r['improvement_pct']:.3f}%|{r['wall_s']:.2f}|{r['changed_centers']}|{r['peak_rss_mb']:.1f}|{r['valid']}|")
text+=['','## 当前解释范围','',
       '- B1为单轮逐层，B2为多轮逐层，B3为随机选组联合调整，P1为高联系代价选组联合调整。',
       '- 方法共用约束与求解接口；受限子问题的最优状态或差距不代表整院全局最优。',
       '- 同一建筑、同一起点、每方法3个搜索种子；本轮只检查程序、搜索表现和资源需求，不进行泛化或显著性宣称。',
       '- 所有方案保留，包括无改进；P1优于基线不是实验前提。',
       '- 迭代上限为200次，达到上限会提前停止；正式协议需明确此停止规则。',
       '- 本轮试验没有评价多流运行，空间目标更低不能说明配送或急诊表现更好。']
(ROOT/'开发试运行结果.md').write_text('\n'.join(text)+'\n')
print(json.dumps({'completed':len(rows),'methods':sorted({r['method'] for r in rows}),'all_valid':all(r['valid'] for r in rows),'best_objective':min(r['final_objective'] for r in rows)},ensure_ascii=False))
