# Round 4 最终报告：Frontier-II V8 精确审计与私有配对运行

结论先行：**交接要求的四项技术准入全部通过，但不应把剩余额度改抽 Frontier-II V8。**
精确 V8 的真实页面分为 `7.505`，远差于 control 系实测均值 `6.5302`。即使把 control
的 `sigma_LB=0.0501` 乐观迁移给 V8，剩余 39 抽的最好一抽规划值仍约
`7.407`（严格正态次序统计期望为 `7.397`），不可能改善当前 `6.446`。

本轮只执行了一个原样 private fidelity run 和两个 private warmed-repeat；**零 Kaggle
竞赛提交、零额度探测、未触碰 C-lockbox**。

## 1. 精确 V8 页面事实与源码

精确 URL：
`https://www.kaggle.com/code/prvsiyan/rogii-public-score-frontier-ii-visuals?scriptVersionId=338353575`

| 项 | `[公开]` 精确页面/官方版本记录 |
|---|---|
| 页面分 | `Public Score 7.505`；`Best Score 7.505 V8` |
| runtime | `500.8 second run - successful`；官方记录 `500.8493253s`，CPU |
| license | `This Notebook has been released under the Apache 2.0 open source license.` |
| source version | kernel `126680965`，version record `201288167`，run/scriptVersion `338353575` |

精确下载文件为 `source_exact_v8/rogii-public-score-frontier-ii-visuals-v8.ipynb`，
SHA-256 `3efeed099bf16126fbb3ec436f2c2c7c51c07165f0a21e39961661d6faa605c4`。
它有 48 个 code cells，末尾 DYNQNEG1220 标记与页面 V8 一致。

## 2. 精确 metadata：阻断已解除

经用户明确允许，使用登录态页面官方
`kernelsService.listKernelVersions({kernelId:126680965})` 读取精确版本记录；归档于
`exact_metadata/KAGGLE_INTERNAL_VERSION_RECORD.json`。

| 字段 | 精确 V8 值 | 证据状态 |
|---|---|---|
| `docker_image` | `gcr.io/kaggle-images/python@sha256:c370a5ff133d162d17c2dca332b50f3e85c0b0ed1471ee18e98e3009eee80b08` | PASS |
| `enable_gpu` | `false`；accelerator `none` | PASS |
| `dataset_sources` | 6 项，见下 | PASS |
| `kernel_sources` | `packagemanager/pm-125564438-at-07-07-2026-07-28-00` | PASS |

六个 datasets：

1. `phongnguyn23021656/koolbox-offline`
2. `nina2025/rogii-03`
3. `thbdh5765/rogii-v10-fresh-artifacts`
4. `fleongg/rogii-claude-models-pub`
5. `needless090/rogii-tabicl-mirror`
6. `ravaghi/wellbore-geology-prediction-artifacts`

官方记录另确认 `pinning_type=unpinned`、`used_custom_docker_image=false`、internet=false、
run succeeded。此前把当前 V20 的 BYOD/7 datasets/零 kernel source 回填给 V8 是版本错配；
此前把 Input 中的 notebook source 识别成 `AmgedAlfaqih/7-091-public` 也已纠正，精确 V8
来源是上述 `packagemanager/...`。

## 3. 可见井硬编码复审

搜索口径：仅拼接 code cell source，搜索三口可见 well ID、任意独立 8 位十六进制、
`14151/4301/3836/6014`、64 位 SHA 字面量、`Q0522/0.522`、固定统计签名，并人工读取
最终 scoring transaction。

- 三口已知 ID 中只命中 `00bbac68`：位于 `CFG.SHOW_FIGS` 下的 visualization `DEMO`，
  不参与预测或选择。
- `23021656` 来自 dataset owner；`773` 只在 OOF 调参注释。
- `14151/4301`、64 位 SHA 字面量、`Q0522/0.522` 在 code cells 中均为 0 命中。
- DYNQNEG1220 从本次 `pf_seed_branch_hedge_report.csv` 的 `reason=applied` 行动态读取
  well/shift/moved_rows，再以本次 sample ID 校验；没有固定目标井、shape、SHA 或统计门。
- 顶层 notebook metadata 含作者 visible-output SHA 记录，但不执行、不参与 selection。

与 arnav control 的非空非注释归一化代码覆盖为 `4216/4219=99.9289%`：它是同源
直接换底座候选，不是异构 blend 分量。同源性没有被作为准入拒绝理由。

**硬编码门：PASS。置信度 0.99。** 可证伪条件：发现未扫描执行路径以可见井 ID、固定
行数/统计/SHA 决定评分修正。

## 4. 精确 V8 private fidelity run

私有对象：`jinzhouli/rogii-frontier-ii-v8-fidelity-20260729a`。上传 notebook 与公开 V8
逐字节相同，SHA 均为 `3efeed099b...05c4`；仅在外部 metadata 做了以下更改：

- 【我们的改动】新 private id/title/code_file；
- 【我们的改动】把精确历史默认 digest 显式固定为 `c370...80b08`，防止默认镜像漂移；
- 【我们的改动】`is_private=true` 与零提交说明。

build manifest：`private_exact_v8/build-manifest.json`。云端终态 metadata 已回拉到
`private_exact_v8/cloud_source_postrun_v1/`，四字段、CPU、internet=false、private=true
全部匹配。运行自然终态为 `COMPLETE`；没有竞赛提交。

### submission 审计

| 项 | `[自测]` 值 |
|---|---:|
| rows / columns | `14151` / `id,tvt` |
| NaN / non-finite | `0 / 0` |
| ID 顺序 | 与 sample 完全一致 |
| tvt min / max | `11587.818593358395 / 12240.016065617148` |
| mean / std | `11903.867143110543 / 277.7694438118606` |
| SHA-256 | `50f36175c2acc33946d86bec66d67db5d7bc438a3f60c2d66f44a1c9668758bb` |

该 SHA 与公开 V8 notebook 归档的 visible output 相同。Ridge/LightGBM/CatBoost 确定性
指纹也一致（例如 LightGBM-1 `10.7668`、CatBoost-1 `10.5750`）。这证明三口样例重现，
**不证明隐藏 PF 路径确定，也不把 guard 抄真值的样例输出当模型精度证据**。

### 与 control 终稿逐行 diff

control 文件：`docs/control_runs/2026-07-25/jinzhouli__rogii-public-6-451-control-20260725/
output_notebook_v1/submission.csv`，SHA
`b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`。

| 项 | `[自测]` 值 |
|---|---:|
| ID 顺序 | 完全相同 |
| 改动行 | `4301 / 14151 = 30.3936%` |
| RMSE(V8, control) | `0.6725908990011642 ft` |
| max_abs | `1.2200000000011642 ft` |
| mean delta(V8-control) | `-0.3708020634583844 ft` |
| delta 形状 | 改动行全部约 `-1.22 ft`，其余为 0 |

因此 V8 是 control 同引擎上的单个 DYNQNEG1220 分支，不是异构模型。

## 5. 两次独立 warmed-repeat

【我们的测量改动】沿用 Round 3 工装，强制 hidden-well path，关闭 guard 与同井训练复制，
在每个 private run 内对 V8 实际运营循环 `selector + likPF` 各跑 N=6；V8 原版已关闭
Gold/visible-prefix/model-package。报告写入后显式抛出
`ROUND4_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_ERROR`，所以两件终态 `ERROR` 是预期停止，
不是缺产物。完整构建差异与 SHA：

- r1 `warmed_repeat/frontier-r1/notebook_code.diff`，SHA
  `67ae60c2df0d2532d35e2f1ec76ffe140cd77b1f392b2efd73f050936963d0d3`
- r2 `warmed_repeat/frontier-r2/notebook_code.diff`，SHA
  `0cda031dc13399e64596e955f3b16c4b0b1f293de6bf862bdceb1f0c10e6a7db`
- source code SHA `53f333924d817f6bf95e1aad18b93cf27b9a0b4393ca5f18ecfc9450d574d981`
- 两个 built/cloud code SHA 均为
  `d9838414bc64f2dd745e326abbf904bc171b332b96814b98251ca0fbf082b82c`

两件云端 metadata 均与精确 V8 四字段一致，报告、完整日志、输出、cloud source 已回拉。

### r1 全部样本（秒 / 3井）

| 循环 | pass1..6 | pass2..6 median |
|---|---|---:|
| Frontier selector | `162.826700, 163.923843, 162.859733, 166.384111, 166.833763, 166.425038` | `166.384111` |
| Frontier likPF | `44.444281, 49.903101, 48.877654, 47.675880, 49.635603, 47.576253` | `48.877654` |
| control selector | `168.703633, 167.053592, 167.793198, 169.517283, 168.408792, 169.177551` | `168.408792` |
| control Gold | `131.427451, 131.495678, 133.382339, 129.415508, 129.351268, 128.947263` | `129.415508` |
| control likPF | `37.907216, 34.271899, 40.252454, 39.321036, 40.876702, 40.004274` | `40.004274` |

`m_frontier=71.753922 s/井`，`m_control=112.609524 s/井`，
**paired ratio=`0.637192`**，平台边际成本降幅 `36.2808%`。

### r2 全部样本（秒 / 3井）

| 循环 | pass1..6 | pass2..6 median |
|---|---|---:|
| Frontier selector | `172.598526, 173.125398, 175.663003, 182.430570, 174.955673, 176.516857` | `175.663003` |
| Frontier likPF | `47.104588, 51.301155, 51.887529, 50.114747, 57.912605, 52.761740` | `51.887529` |
| control selector | `166.998419, 166.441985, 166.212584, 166.430938, 163.953488, 165.277252` | `166.212584` |
| control Gold | `130.553475, 130.443186, 142.923258, 155.591561, 145.846132, 144.501981` | `144.501981` |
| control likPF | `39.962900, 40.373912, 38.148086, 39.797424, 40.316979, 33.625870` | `39.797424` |

`m_frontier=75.850177 s/井`，`m_control=116.837330 s/井`，
**paired ratio=`0.649195`**，平台边际成本降幅 `35.0805%`。

两次比值均 `<=1.0`，所以按 Round 4 明示门槛，**出分率口径 PASS**。组件级上，V8 的
selector/likPF 并非每项都更快；总成本降低主要来自运营变体移除了 Gold/visible-prefix。
这些是三井同台相对证据，不能用于绝对隐藏井数或 `F+Nc` 外推。

## 6. 四项判定与换底座规划

| 门 | 判定 | 依据 |
|---|---|---|
| 页面分/runtime/license/依赖 | PASS | 精确页面、官方版本记录、6 datasets + PM source 均可取 |
| 原样 private output | PASS | COMPLETE；格式、SHA、云端 metadata 齐全 |
| 两次 runtime ratio | PASS | `0.637192 / 0.649195 <= 1.0` |
| 可见井硬编码 | PASS | code-only 搜索与最终 transaction 人工复审 |

四门只回答“能否作为可执行底座”，不回答“是否值得换”。质量规划如下：

- `[规划假设·低置信度]` V8 只有一个真实页面抽签，故以 `mu_hat=7.505` 作为点估计，
  暂借 control 的 `sigma_LB=0.0501`；不再使用已失效的 `+0.062` 环境惩罚。
- 沿 handoff 的 `1/(N+1)` 分位近似，39 抽最好一抽为
  `7.505 + 0.0501*Phi^-1(1/40) = 7.406806`，即约 **`7.407`**。
- 若用严格正态次序统计期望，`E[min_39]=7.397256`；两种口径结论一致。
- V8 点估计比 control 均值差 `0.9748`，约为迁移 sigma 的 `19.46` 倍；即使精确 mu
  因单样本而低置信，换底座无战略合理性。

**最终决策：四门准入 PASS，但换底座 REJECT；不要把剩余额度改抽 V8。**

置信度：四字段/页面/license/私跑格式 `0.999`；runtime ratio `0.99`（仅相对同台）；
“不换 V8”`>0.999`（在上述 sigma 迁移下）。可证伪条件：精确 V8 页面分不属于
run `338353575`，或多次独立 V8 竞赛分显示其真实 mu 接近/低于 `6.43`。本轮未被授权用
竞赛提交检验该反常假说。

## 7. 2026-07-29 UTC 当日情报

快照：`data/intel/20260729T034955Z/`。

- `[公开]` 5881 队；金第 21=`5.690`，银第 294=`6.414`，铜第 588=`6.452`。
- `[公开]` 本账号榜单行 `6.446`、Rank `537`、17 submissions。
- `[公开]` 页面原文剩余 `3 submissions`，已 Cancel；DRAW 5/6 当时均 `PENDING`。
- `[公开]` dateRun 页 1–11 有记录，第 12 页原样 `Not found`；最新 10 个 ref 已拉源码
  并核真实页面。Recent Comments 未见 organizer 新规则/leak/artifact-legality 澄清。
- 唯一新异构件 Anubhav Dilated 1-D TCN+LGBM 在三口已 `12304.3s`，无 hidden 锚点，
  runtime gate FAIL；其他新高分页被可见井硬编码、空源码或不可执行源码拦截。

该快照是当时证据，不冒充后续实时状态；完整候选表保留在本报告上一版对应的
`docs/INTEL_LOG.md` 03:50 UTC 条目。

## 8. 本轮明确没做的事

- 没有 Kaggle 竞赛提交、没有探额度、没有重复 DRAW。
- 没有访问、评分或修改 C-lockbox；没有恢复 Track B。
- 没有把三井 absolute runtime 外推为 hidden runtime。
- 没有把跨运行 PF 输出差归因 docker 或单一消融，也没有声称预测中性。
- 没有因为四门通过就自动授权换底座或提交。
