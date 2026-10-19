> **最新完整补跑：E01—E11已执行。请先看同包顶层《全部实验交付说明_20260929.md》和 `completion_suite/README.md`。下文主要保留上一批空间与运行评价的操作记录。**

# 医院空间布局实验：交大超算操作与复现指南

本轮日期：2026年9月29日。实际使用上海交通大学 π 集群 CPU 分区、开源 HiGHS 1.15.1。没有启用 Gurobi，也不需要 GPU。账号认证信息不写入本文件或打包文件。

## 1. 目录与证据

本机工作包：`hospital_spatial_hpc_20260929/`。

远端工作目录：

```
/lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/hospital_spatial_hpc_20260929
```

登录节点用于上传、编辑、提交和查看状态。求解任务通过 Slurm 在计算节点执行，不在登录节点求解。

实际作业记录：

- `63072474`：安装依赖并运行模型校验，完成且退出码为 0。
- `63072751_0`：CPU 队列单次试运行，完成且退出码为 0；目标 13670 → 13046，完整空间审计通过。
- `63076345`：96 组正式数组实验，32 并发，每个任务 2 核、8GB；完成情况以 `job_registry.json` 和保存的 Slurm 记账记录为准。

## 2. 本轮环境

远端使用 `miniconda3/24.3.0` 的 Python 3.12.2 创建专属 `.venv`，依赖版本为：

```
highspy==1.15.1
numpy==2.5.3
PuLP==3.3.2
```

`.venv` 是 Linux 环境，不可复制 macOS 虚拟环境替代。首次安装通过计算节点上的环境检查作业完成。已安装时无需重复安装：

```bash
ssh bohan.feng@pilogin.hpc.sjtu.edu.cn
cd /lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/hospital_spatial_hpc_20260929
module load miniconda3/24.3.0
export PYTHON_BIN="$PWD/.venv/bin/python"
"$PYTHON_BIN" -m pip freeze
```

校验程序 `benchmark/check_benchmark.py` 包括医院六种邻域的暖启动代数可行性检查、小实例穷举最优值 41/75/47 与求解结果对照、非法布局拒绝和预算耗尽保持起点。该程序会调用优化器，须经 Slurm 执行。

## 3. 正式实验具体做了什么

共同模型固定楼层归属，优化中心位置、空间占用及面积份额；保留未释放科室对面积、占用和中心数量的影响。业务锁定、邻接、窗位、面积及同层要求均进入检查。当前使用原案例面积增加 8% 的研究情景，不代表真实医院面积测量。

四种方法：

|方法|如何释放空间变量|停止方式|
|---|---|---|
|B1 单轮逐层|依次调整 5→4→3→2→1 层|完成一轮或总预算耗尽|
|B2 多轮逐层|同样顺序重复调整|总预算耗尽，单次调用不超过 30 秒|
|B3 随机选组|均匀随机选六个可移动科室，联合调整|同上|
|P1 代价选组|由高加权联系代价科室对选锚点，再扩展至六个科室|同上|

四个起点：历史可行起点及三个预先生成、检查合格的扰动起点。四者仍属于同一栋建筑和同一楼层分配，不是四家医院。三个搜索种子为 201、202、203；两档算法总预算为 180、600 秒。共 `4×4×3×2=96` 次。任务顺序在提交前打乱并冻结。

算法预算包括建模、求解、候选审计、记录过程，不含各次共用的输入加载和初始审计。末次建模、审计及求解器返回可能产生少量预算超出，原始墙钟时间和超出量全部保存。子问题求解差距 1% 不是整院全局最优差距。

P1 是待检验策略，不预设一定优于随机选组。无改善记录也保留；若其效果差，就不能在论文中宣布该策略有效。

## 4. 如何查看作业

```bash
squeue -j 63076345
sacct -j 63076345 --format=JobID,State,Elapsed,AllocCPUS,TotalCPU,MaxRSS,ExitCode
```

`PENDING` 只是排队；`RUNNING` 只是运行；`COMPLETED` 与退出码 `0:0` 是必要条件，还需检查结果文件、输入版本与约束。`JobArrayTaskLimit` 表示达到本数组的并发上限，不是实验故障。

每项输出位于 `results/formal_v2/<运行编号>/`：

|文件|用途|
|---|---|
|protocol.json|方法、种子、预算、主机、求解器版本、代码与起点 SHA256|
|result.json|完整空间目标、改善比例、迭代、接受次数、内存、实际耗时|
|solution.json|中心、占用、面积份额，可用于画布局和后续运行评价|
|audit.json|保存时的完整空间检查|
|events.json / events.jsonl|逐次邻域、在手目标、耗时、求解状态和子问题界限|
|solver.log|HiGHS 原生日志|
|checkpoint.json|最近一次被接受的改善解，若没有改善则可能不存在|

Slurm 标准输出和错误位于 `logs/63076345_<任务序号>.out/.err`。程序拒绝覆盖已有 `result.json`。发生失败时保留记录，另建阶段名称重跑，不能悄悄替换失败记录。

## 5. 如何重跑

**以下命令会实际消耗超算额度。不要为了查看结果而重跑。** 更换阶段名称可防止覆盖本轮正式结果；代码、输入、版本应保持冻结。

```bash
export PYTHON_BIN="$PWD/.venv/bin/python"
export MANIFEST=benchmark/formal_jobs.csv
export EXPERIMENT_PHASE=formal_replicate_01
sbatch -p cpu --mem=8G --job-name=hosp-spatial-replicate --array=0-95%32 job_array.slurm
```

单独重跑清单第 0 行时使用 `--array=0`。单任务是一个进程、两个 CPU 线程；数组的并行仅让不同实验同时运行，不表示单个 MILP 使用了 64 核或多节点。

冻结任务清单、输入和代码哈希见 `formal_protocol.json`，对应 `benchmark/formal_jobs.csv`。安装与开发试运行不混入正式方法统计。

## 6. 如何下载

传输使用学校数据节点：

```bash
scp bohan.feng@data.hpc.sjtu.edu.cn:/lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/formal_results_63076345.tar.gz .
```

此命令只下载已经打包的结果。文件存在与哈希一致性应在传输前后核对。归档包含原始结果、日志、正式协议与作业记账信息，不包含虚拟环境或认证文件。

## 7. 本机复算与绘图

分析程序不会重新求解。先把归档中的 `results/`、`logs/`、正式协议等解压到工作包内，再在工作包父目录执行：

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
论文可复现实验/.venv/bin/python hospital_spatial_hpc_20260929/analyze_formal.py \
  --output 空间布局实验重设计_20260929/正式实验分析 --figures
```

绘图环境为 Matplotlib 3.11.2，中文字体使用本机已安装的微软雅黑。不随包分发商业字体；更换电脑需自行提供合法字体。SVG 把字形转为矢量路径，避免跨电脑缺字；PDF 嵌入字体。PNG 仅用于预览，论文优先使用 PDF 或 SVG，不需要再截图降低清晰度。

重跑阶段的分析增加 `--phase formal_replicate_01` 并使用不同输出目录。程序逐一检查全部 96 项，缺失、失败或不匹配时保存检查结果并退出，不生成最终排名。

输出包括逐次数据、方法汇总、起点分层、配对差异、邻域诊断、最佳观测方案科室对贡献和中心变更，以及四组 SVG/PDF/PNG 图。方法比较采用同起点同种子配对，给出全部观测差异；不把三个搜索种子包装成跨医院显著性检验。

## 8. 得到这些数据之后，论文能怎么写

可以写：在给定案例、固定楼层分配和统一计算预算下，各方法的可行目标、改进比例、起点敏感性和搜索表现。可以展示“本批候选中最低观测目标”的布局。

暂不能写：医院整体全局最优、从零生成完整医院方案、所有运行指标改善、在其他医院有效。必须继续对冻结候选进行共同任务运行评价，再用未参与选择的任务验证最终选择，才能把空间结果与多流运行结论连起来。

官方操作文档：

- https://docs.hpc.sjtu.edu.cn/login/sshlogin.html
- https://docs.hpc.sjtu.edu.cn/job/jobsample1.html
- https://docs.hpc.sjtu.edu.cn/job/partition.html

## 9. 用原有代码绘制新的建筑布局

原建筑绘图模块已原样保存到 `layout_renderer/`，来源与 SHA256 见其中的 `source_provenance.json`。没有另造建筑轮廓。核验完成后运行：

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
论文可复现实验/.venv/bin/python hospital_spatial_hpc_20260929/render_best_layout.py \
  --analysis 空间布局实验重设计_20260929/正式实验分析
```

读取本批 600 秒运行中最低空间目标的完整方案，使用原有 `draw_single_floor_solution` 绘制五层建筑，输出位于分析目录下的 `最佳观测方案建筑图/`。每层提供 SVG、PDF、PNG；`绘图来源.json` 绑定具体运行编号和解文件哈希。字体来自本机微软 Office 安装，中文科室名称沿用上一版已核对的名称表。

绘图只展示当前模型的科室中心、占用和面积份额，不增加未实现的房间、医护路径或运行效果。它不是实际施工图，也不将面积份额示意当成精确科室边界测量。

## 10. 面积总量必要条件

```bash
论文可复现实验/.venv/bin/python hospital_spatial_hpc_20260929/check_area_necessary.py \
  --output 空间布局实验重设计_20260929/hpc_run
```

该脚本只计算总量，不调用求解器。案例总需求 16279 平方米、原总容量 16280 平方米；总量几乎相等不代表能按空间和业务条件分配。按历史楼层归属，第 3 层需求 3531、原容量 3370，必要放宽下限为 `3531/3370−1≈4.777%`。因此固定楼层实验中的 0% 与 4% 档位已被总面积必要条件排除；6%、7%、8% 等仍须检查邻接、中心、占用及其他约束。不能把总量可容纳视为完整可行，也不能宣称 8% 是最小可行值。

## 11. 候选运行评价与独立测试

`operations/engine.py` 直接抽取原项目中的路径、事件推进和时间步长类，算法未作改动。`engine_sources.json` 记录原文件与类代码哈希；`regression_check.json` 验证历史任务 805 下两种路径规则的完整输出与原程序一致。新的 `operations/run.py` 负责候选登记、任务分组、负载训练、指标汇总和预定选择。

本批规则在验证前冻结：每方法从历史起点、其他起点各取一个 600 秒代表，加上 M0 与论文旧 L2，按实际仿真输入去重，得到 10 个候选。每个候选单独训练相同形式的负载先验，不能直接借用其他布局的专用先验。

|阶段|每情景种子|每候选运行数|用途|
|---|---|---:|---|
|训练|70001—70005|25|五情景的距离路径负载先验|
|验证|71001—71010|100|五情景、两路径规则，选择布局|
|测试|72001—72020|200|冻结选择后，用新任务检查效果|

路径规则为距离最短与线性负载代价，后者系数固定为 1；时间步长为 0.25 分钟。五种情景等权。此前项目协议及脚本中未发现这些新种子编号；每轮又检查实际任务哈希在各布局之间一致。

布局选择只读取线性负载规则的验证结果：

- S1：空间目标最低，平局按编号。
- S2：所有验证任务完成且权限有效的候选中，平均等待最低，平局按调整中心数、编号。
- S3：在 S2 的基本条件之上，急诊平均总时间不高于 M0、全部生成配送任务的准时率不低于 M0；再按等待、调整中心数、编号排序。M0 保持可选。

这些相对门槛是研究筛选规则，不是医院临床规范或非劣性统计证明。三种规则可以选中同一布局。测试取所选布局与 M0/L2 的去重集合；不得看过测试结果后重新选择。

### 运行与保存

原始结果在 `operation_results/`，包含 `protocol.json`、`allocations/`、`priors/`、`validation/`、`selection.json`、`test/` 和代表任务记录 `task_records/`。每条记录包含任务哈希、阶段、指标、完成与失败数、容量/权限核验、外部出入口签名。测试结果另绑定冻结选择文件的哈希。

集群上的阶段按依赖先后执行：prepare → train_validate → select → test。使用 `operations/job.slurm`，每个候选一个 1 核、4GB 作业；无 GPU。索引超出去重候选数量时明确跳过，不能把跳过的作业算成仿真实验。

如需重跑，应复制到一个新的工作目录，保留完整空间结果作为输入，但不要复制 `operation_results/` 与旧错误批次结果；原目录保留不动。环境可以继续使用已验证的远端虚拟环境。四个阶段入口为：

```bash
"$PYTHON_BIN" operations/run.py prepare
"$PYTHON_BIN" operations/run.py train_validate --index 0
"$PYTHON_BIN" operations/run.py select
"$PYTHON_BIN" operations/run.py test --index 0
```

这些命令中训练/验证/测试会真正运行仿真，须在计算节点使用；`--index` 对应冻结候选列表或选中列表的序号。全批须逐候选运行完成，不能只运行索引 0 后就执行选择。本轮的实际数组脚本及作业编号随结果保存。

### 已发现并修正的问题

第一版运行汇总把急诊类型写成了 `emergency`，真实类型应为 `emergency_patient`，导致急诊均值为空。选择程序报错，独立测试没有启动。错误版本全部保存在 `operation_results_v1_metric_bug/`，原代码也保存在其中，不能用于论文结果。

修正版 `layout_selection_v2_emergency_metric` 采用正确类型，并核对重新计算的急诊均值与引擎原始汇总（允许原汇总保留两位小数的舍入差）。`emergency_metric_check.json` 的核对使用历史任务 805。修正后重新执行训练和验证；未使用测试结果调参，也没有覆盖错误记录。

### 分析命令

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
论文可复现实验/.venv/bin/python hospital_spatial_hpc_20260929/operations/analyze.py \
  --output 空间布局实验重设计_20260929/运行筛选分析 --figures
```

先核对完整任务组合、任务哈希、冻结选择哈希、外部出入口与软件依赖，再输出汇总、配对差、95%区间和 SVG/PDF。按仿真种子块配对重抽，保留同一种子的五情景关联；不把同一仿真里的任务当作独立样本。对全部布局、路径规则和四个终点的 P 值统一作 Holm 校正，区间仍是逐项区间。


## 12. 从完整交付包独立复现

解压 `医院空间布局_超算实验完整结果_20260929.zip` 后，在解压目录的终端中执行。压缩包不包含虚拟环境或商业字体，依赖可按版本重新安装。使用 Python 3.12：

```bash
python3.12 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r hospital_spatial_hpc_20260929/requirements-analysis.txt
export MPLCONFIGDIR=/tmp/hospital_mpl_cache
.venv-analysis/bin/python hospital_spatial_hpc_20260929/analyze_formal.py --output 复核输出/空间
.venv-analysis/bin/python hospital_spatial_hpc_20260929/operations/analyze.py --output 复核输出/运行
.venv-analysis/bin/python hospital_spatial_hpc_20260929/check_area_necessary.py --output 复核输出/面积
```

以上重算保存解的目标、约束和统计结果，不重新运行96次优化。前文使用的 `论文可复现实验/.venv/bin/python` 是原电脑的解释器路径，在新电脑上替换为 `.venv-analysis/bin/python`。空间分析先于建筑绘图运行。加 `--figures` 可重绘统计图；建筑图入口使用 `render_best_layout.py --analysis 复核输出/空间`。

绘图程序目前明确使用本机 Office 的微软雅黑文件 `/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc`。其他电脑需要提供合法可用的微软雅黑，并调整三个绘图入口的字体路径；否则只运行不带 `--figures` 的数据分析。已交付的 SVG 为字形路径，PDF嵌入字形，阅读不依赖本机安装该字体。

冻结运行协议包含六个上传时产生的 `vendor/data/simulation/._*.json` 元数据文件。它们不参与模型计算，但参与当时冻结的依赖哈希；完整包保留这些文件，以便原样验证。不要删除后再把依赖哈希不一致误认为模型结果错误。

压缩包内 `交付文件_SHA256.json` 提供逐文件校验值；压缩包外同名 `.sha256` 文件提供整个压缩包校验值。原始错误批次明确放在 `operation_results_v1_metric_bug/`，不得与有效结果合并。本机与远端虚拟环境、Office字体、登录凭据都未打包。
