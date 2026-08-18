# V41 只读审计 + arnav `base+d` 长尾诊断

日期：2026-07-26  
作者：Codex  
范围：`prvsiyan/rogii-public-frontier-blend-research-visuals@V41` P0-b/P0-c/P0-d；arnav `base+d` 773井逐行 OOF 的 P1 诊断与本赛季止损。  
停止线：P0-d 明确不提交；不再投入 P1/128-seed OOF；未读取 C-lockbox manifest、未对 C 单独评分；未调整 Track B。

## 结论先行

1. **定位纠正**：V41 与 arnav 同源，所以没有独立 blend 价值；正确价值是**直接替换公开底座**。在 `data/intel/20260726T1036Z/` 当日快照中，`[公开]` V41 `6.439` 对应 score-rank 260，银线 `6.4420`、铜线 `6.4760`；本账号 `6.559`、第 975 名。
2. **P0-b/P0-c 判定**：合规与离线复现通过，原样私有 kernel 已 `COMPLETE`。未发现隐藏测试真值、手工标注、竞赛外地质数据或截止后资源；7 Dataset + 1 notebook input、关网、输出、guard 与 cloud source 均已验收。
3. **`0.127 ft` 归因**：P0-d 的 `submission.csv` SHA 为 `b192d3f348...`，与已经提交并取得 `6.566` 的 arnav control 逐字节相同；P0-d 因此不需要、也**不得再提交**。结合逐-cell diff 中只有 DYNQ0261 会改变数值，推导得到 `RMSE 改善 = 6.566 - 6.439 = 0.127 ft`，全部归于 DYNQ0261。这个等式是**基于既有 LB 分数、逐字节同一性和源码差异的推导**，不是 P0-d 独立提交测得。
4. **DYNQ0261 定性**：机制合规，但泛化风险高。它只对 base 引擎 PF seed-branch hedge 已 `applied` 的井沿原方向再推 `0.261 ft`。public split 的 `0.127 ft` 为真，但量级要求方向几乎总推对，且没有独立 OOF 验证；判定为**公开榜调参产物，而非更好引擎**。预计 private LB 大概率回吐，置信度 **0.80**。
5. **P1 本赛季止损**：10.3722 代理上的 `>20` 双 oracle 上界 `+1.3118 ft` 真实存在，但检测层和兜底层独立失败：几何/8-seed 不确定度 PR-AUC 弱，可实现 top-K fallback 又全部为负。本赛季不再投入，也不做 128-seed 严格 OOF；完整反证条件留给未来赛季。
6. **最终两选锁定**：A=V41（LB 调优版，守上限），B=arnav control 6.566（干净版，守下限）。后续更好的同源公开底座只替换 A；只有“非同源、页面真实分更低、且无手调常数”的候选才允许动 B。

## 一、V41 身份与当日页面证据

| 项 | 证据 |
|---|---|
| ref | `prvsiyan/rogii-public-frontier-blend-research-visuals` |
| 精确版本 | `[公开]` `scriptVersionId=337958590`，页面原文 `Version 41 of 45` |
| 页面分 | `[公开]` `Public Score 6.439`；`Best Score 6.439 V41` |
| runtime | `[公开]` `929.2 second run - successful`（15m29s，远低于 9h） |
| license | `[公开]` Apache-2.0 |
| private lineage | V41 登录态页面没有 `Copied from private` 标记 |
| 源文件 | `[自测]` 官方 V41 下载 SHA-256 `f7008bdbc77e7dd5e55967fe3c4a72ac70a49e6c8b7de2787b682475a08672af` |
| 抽取代码 SHA | `[自测]` V41 `a5b416fdc9fdca491a633cb664e4840ddab01e3847f1e88a05da630aa7ea0848`；arnav `ee93ce4c80c6490cbf2f9cfe518e8e3b54516c212aa813c4a045a64b4c126088` |
| 端点 | 当日 scored-version `status` / `output` 成功，`pull` 403；不是整体不可访问。精确源码由页面 Download 获得 |

## 二、7 个 Dataset + 1 个 notebook input

所有 7 个 Dataset 在 2026-07-26 的 `datasets files` 端点均返回 exit 0；以下“使用角色”来自 V41 精确源码静态追踪。

| 输入 | 来源 / license | V41 使用角色 | 当前可访问性与风险 |
|---|---|---|---|
| `phongnguyn23021656/koolbox-offline` | 第三方 `koolbox`/依赖 wheel；license `unknown` | **使用**：本地 wheel 安装；失败时有内置 Trainer shim | 文件列表可读。属于软件依赖，不是地质数据；license 不明，不应镜像再发布 |
| `nina2025/rogii-03` | 8 份历史 submission CSV；license `unknown` | **未见使用**：无显式 root/path | 文件列表可读。包含历史预测，但当前 V41 不消费 |
| `pilkwang/rogii-model-package` | 预训练模型、特征构建器、OOF/`train_gt`；CC0-1.0 | **使用**：默认开启极小权重 model-package correction | 文件列表可读。推理代码不读取 `oof/train_gt.parquet`；二进制模型训练来源只能由公开说明/manifest间接判断，静态审计不能完全证明 |
| `thbdh5765/rogii-v10-fresh-artifacts` | 官方竞赛数据本地训练的 LGBM/CatBoost/TabICL artifacts；CC0-1.0 | **未见使用**：无显式 root/path | 文件列表可读；Dataset 说明明确写由官方 ROGII 竞赛数据生成 |
| `fleongg/rogii-claude-models-pub` | `features.json` + 3 个 LGBM pickle；CC0-1.0 | **使用**：learned trajectory 分支 | 文件列表可读。Dataset 描述为空，二进制 pickle 的训练来源无法仅凭静态源码完全证明；本地未反序列化 |
| `needless090/rogii-tabicl-mirror` | TabICL wheel/checkpoint；license `unknown` | **未见使用**：无显式 root/path | 文件列表可读。外部预训练软件/模型镜像；不应擅自再发布 |
| `ravaghi/wellbore-geology-prediction-artifacts` | 7.3GB `data/train.csv` + 5 个 trainer pickle；Apache-2.0 | **核心使用**：Ridge/LGBM/CatBoost artifact cache | 文件列表可读。V41 新 resolver 要求恰好一个完整 cache，否则 fail-closed |
| `AmgedAlfaqih/7-091-public` | public notebook，Apache-2.0；页面写 `Copied from renji_starfall (+59,-19)`，没有 private 字样 | **链式挂载但未见运行时消费**：V41 源码对 `7-091`/`AmgedAlfaqih` 均 0 次引用；其输出也不在 learned-model roots 内 | `[公开]` 当前 `KernelWorkerStatus.COMPLETE`，页面 21 个输出文件。风险是多一层可变/失效的 notebook 依赖；即使代码未消费，原样复现仍应保留该 input。后续若要删，必须另立变体验证，不能在原样 control 中顺手删除 |

补充：V41 页面 Input 页精确显示 7 个 Dataset + `7.091 PUBLIC` notebook input；竞赛数据另挂。7.091 的输出包含多份 submission CSV，但 V41 的 precomputed learned submission 搜索被限制在 `LEARNED_MODEL_ROOTS`，不会自动吃到该 notebook output。

## 三、与 arnav 的 4 个不同 code cell

V41 有 48 个 code cell，arnav 有 45 个；44 个 V41 cell 与 arnav 完全相同。5,724 条匹配代码行覆盖 V41 的 90.76% 和 arnav 的 99.98%。LCS 对齐后恰好四处非同源：

| V41 code cell | 变化 | 是否改变 `submission.csv` |
|---:|---|---|
| 0 | 把固定 `RIDGE_ARTIFACT_ROOT` 改为两个候选 mount path 的完整性检查；要求 `data/train.csv` + 5 个模型目录恰好匹配一个，否则拒绝 multi-hour fallback | **否**；V41 authoring run 解析到与 arnav 相同的 ravaghi cache |
| 43（notebook cell 48） | 新增 `DYNQ0261`：读取 `pf_seed_branch_hedge_report.csv`，对所有 `reason=applied` 的井按原 shift 符号整体加/减 `0.261 ft`；严格校验 sample ID 顺序、行数、重复井和非分支行不变 | **是，唯一的数值变化** |
| 45（notebook cell 50） | 汇总最终行数、finite、min/max/mean/std 与 SHA，写 JSON/打印摘要 | 否 |
| 47（notebook cell 55） | 生成 4 张只读可视化；运行前后比较 `submission.csv` SHA，不同则 raise | 否 |

## 四、`0.127 ft` 归因与 DYNQ0261 定性

已确认的证据链：

1. `[自测·本账号 LB 实测]` arnav control 为 `6.566`，其 authoring `submission.csv` SHA-256 为 `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`。
2. `[自测]` V41 `DYNQ0261` cell 的输入文件 SHA 正是同一个 `b192d3...`；因此它从我们已实测的确定性 arnav 基底开始。
3. 四个差异 cell 中，只有 `DYNQ0261` 改变预测：对 branch-report 命中的井追加 sign-aware `0.261 ft`。
4. `[自测]` P0-d 把 `_DYN_EXTRA_MAGNITUDE_FT` 设为 0 后，最终 `submission.csv` SHA 为 `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`，与已经提交并取得 `6.566` 的 arnav control 逐字节相同；因此隐藏评分输入相同，分数必然相同，不需要独立提交 P0-d。
5. `[公开]` V41 得分 `6.439`，所以 **RMSE 改善 `6.566 - 6.439 = 0.127 ft`**。四个差异 cell 中唯一改变预测的就是 DYNQ0261，故这 0.127 全部归于该层，而不是 blend 多样性或随机重跑。

证据口径：上述 `0.127 ft` 是由**两个既有 LB 分数 + P0-d/control 逐字节同一性 + 逐-cell 源码归因**推导出来的，不是 P0-d 独立提交测得。P0-d 明确 **DO NOT SUBMIT**，避免浪费一次提交去复现必然相同的 `6.566`。

重要边界：authoring 的三井公开夹具只命中 `00e12e8b`，改变 4,301 行；Competition Notebook 的 LB 评分会换成隐藏评测井重跑，隐藏评分运行究竟命中几口井/多少行不在 authoring Logs 中。因此不能声称 LB 的 0.127 全来自公开夹具中的这一口井，只能确认它来自同一条动态规则。

`0.261` 的来源：V41 scoring cell 与 markdown 没有给出独立 OOF/holdout 选择证据。notebook 残留的 V40 元数据记录 `Q0522=0.522 ft`，附带说明该值由 public 2-ft/3-ft controls 的内部最优推断；`0.261` 恰好是其一半。**较可能**是沿 public-LB 版本链继续细化的步长，但没有足够证据把这个推断升级为“已确认”。

### 4.1 机制与合规

DYNQ0261 读取 base 引擎自己的 `pf_seed_branch_hedge_report.csv`，只对 `reason=applied` 的井，沿既有 `shift` 的同一方向整体再推 `0.261 ft`。选择量来自模型自身输出；没有读取测试 `TVT`、隐藏真值、手工井号或可见井形状常数，所以该机制**合规通过**。

### 4.2 量级压力测试

从 RMSE `6.566 → 6.439` 需要的总体 MSE 降幅为：

```text
6.566² - 6.439² = 1.651635
```

在最理想的“每次方向都推对”条件下，每个被推动行的 MSE 降幅才是：

```text
2 × 0.261 × |e| - 0.261²
```

若被推动行占比为 `f`，为了兑现总体 `1.651635` 的降幅，被推动行需要的平均绝对误差为：

| 假设覆盖率 `f` | 所需被推动行平均 `|e|` |
|---:|---:|
| `4301/14151 = 0.303936`（P0-c 三井 authoring 实测） | **10.5408 ft** |
| `0.5` | **6.4586 ft** |
| `1.0` | **3.2946 ft** |

边界：`0.303936` 是 P0-c 三口可见 authoring 井的覆盖率，不是隐藏 split 的观测覆盖率；隐藏 `f` 未知。即便放宽到所有行都被推动，仍要求平均方向正确且被推动行平均绝对误差约 3.3 ft。RMSE 6.57 模型的总体平均绝对误差通常约 4–5 ft，而 DYN 只碰 seed-branch hedge 已 applied 的井；当 `f<1` 时，条件迅速变得更苛刻。任何方向推错的行不仅没有上述收益，还会增加误差。

**定性结论**：public split 上 `0.127 ft` 改善为真，但兑现它要求分支方向在被选井上近乎总是正确；该条件无法用现有离线证据验证。结合 `0.261` 无独立 OOF、V41 是 45 个版本中的 public Best、作者队伍当日已有 61 次提交，DYNQ0261 判定为**公开榜调参产物**。private LB 大概率回吐，置信度 **0.80**；“这是 public-LB 调优层而非新引擎”的置信度 **0.95**。

能推翻：在查看 V41 public LB 前冻结的严格井级 OOF/独立 holdout 能稳定复现该方向规则的正增益；或赛后 private LB 保留大部分 `0.127 ft`，并有隐藏运行日志证明 applied 覆盖率、方向正确率与条件误差规模足以满足上式。

## 五、合规审计

| 检查 | 结论 |
|---|---|
| 隐藏测试真值 | **未发现**。测试 scoring 路径只依赖 `MD/X/Y/Z/GR/TVT_input`、typewell、模型 artifacts 与运行时 branch report。`TVT` 出现于训练/CV/EDA和同训练井 contact reconstruction；隐藏井没有被读取真值的路径 |
| 手工标注 / 硬编码隐藏井 | **未发现**。DYN cell 不含井 ID、隐藏行数或输出 hash，按运行时 report 动态选井。authoring summary 中出现可见井 ID 只在输出日志，不在选择常数中 |
| 竞赛外地质资源 | **未发现**。活跃 artifacts 指向公开 Kaggle Dataset；`koolbox`/TabICL 是软件或预训练模型，不是外部地质真值 |
| 截止后公开资源 | **未发现**。V41 与所有可见依赖均在 2026-08-05 截止前已公开/可访问 |
| private lineage | V41 页面无 `Copied from private`；链式 7.091 页面为 `Copied from renji_starfall`，不是 private 标记 |
| opaque artifacts | **保留不确定性**。ravaghi/fleongg/pilkwang 含 pickle/模型，静态审计无法密码学证明训练来源；本机未反序列化第三方 pickle。若 manifest/模型来源日后显示隐藏真值、人工隐藏标签或非公开资源，合规结论立即失效 |

合规置信度：**0.85（较高但不是绝对）**。主要剩余不确定性来自第三方二进制 artifact 的内部训练来源，而不是 V41 明文代码。

## 六、离线、9h、输出与 fallback

- **离线**：源码无 `requests/urllib/curl/wget/http(s)`；`subprocess` 仅用于安装挂载的本地 wheel 与探测 `nvidia-smi`。公开页面没有暴露可独立记录的 Internet toggle，但代码本身不需要联网；P0-c 私有 metadata 必须显式 `enable_internet=false`。
- **时限**：精确 V41 页面成功 929.2s；当前依赖齐全时远低于 9h。
- **输出**：authoring run `submission.csv` 为 14,151 行、列 `id,tvt`、ID 顺序匹配 sample、全 finite；SHA-256 `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01`。
- **fallback / fail-closed**：
  - ravaghi cache 缺失/重复：直接 raise，拒绝不受控的 multi-hour training fallback；
  - `koolbox` 缺失：内置 Trainer shim；
  - 单井 projection 异常：回退原始轨迹并记录；
  - learned models 缺失：源码可转向竞赛数据本地训练，但该路径在 CPU/9h 下没有证明，因此不能视为可靠 fallback；
  - DYN 层对 schema、ID 顺序、重复井、命中行数、finite、非命中行不变均 fail-closed。

复现置信度：**0.90**（当前依赖都可访问且公开 run 已成功）。能推翻：原样私有 run 出现 ERROR/超时、某个 active input 在 hidden rerun 不可挂载，或 cloud source/output SHA/guard 日志不符。

## 七、P1：arnav `base+d` 773井长尾

输入是现成 `control_oof_arnav.parquet`：3,783,989 行、773 井、pooled RMSE `10.3722395665`。它是 arnav Ridge(PP) `base+d` 诊断 OOF，不是完整 6.566 final-stack OOF。

### 7.1 长尾规模

| 定义 | 井数 | 占 773 井 | 占总 SSE |
|---|---:|---:|---:|
| `RMSE>15` | 75 | 9.70% | 55.49% |
| `RMSE>20` | 31 | 4.01% | 38.14% |
| `RMSE>25` | 18 | 2.33% | 30.52% |

按单井 SSE 从高到低，top 1%（8井）占 20.80%，top 5%（39井）占 42.68%，top 10%（78井）占 **56.95%**。因此先前“61–66%”不适用于这份精确的 773井 arnav `base+d` OOF；66.43% 是此前 global-U/Track-B dev593 的记录。长尾仍然很强，但此处应使用 56.95%。

### 7.2 只用推理期量的共同特征

只读取 `MD/X/Y/Z/GR/TVT_input`；没有读取 formation columns 或 `TVT` 来构造特征。`RMSE>20` 与其他井的中位数对比：

| 特征 | 灾难井中位数 | 其他井中位数 | 最佳方向单变量 AUC |
|---|---:|---:|---:|
| eval GR 方差 | 209.90 | 181.66 | 0.617（高） |
| eval Z 跨度 | 175.68 ft | 159.40 ft | 0.594（高） |
| PS/eval 段长度 | 4,971 行 | 4,809.5 行 | 0.586（长） |
| 全井长度 | 6,710 行 | 6,570 行 | 0.577（长） |
| 平滑 Z 斜率波动 | 0.02042 | 0.01799 | 0.641（高） |
| 平滑水平转角累计 | 8.91 deg/1000ft | 9.88 deg/1000ft | 0.600（略低） |

方向上存在弱趋势：灾难井略长、GR 更不稳定、Z 跨度与平滑 Z 斜率波动略大，平滑后的轨迹反而略直；但分布高度重叠，最强单变量 AUC 也只有 0.641。`>15` / `>25` 敏感性同样没有形成清晰分离，原始几何量的最佳单变量 AUC 分别只有 0.609 / 0.615。

### 7.3 只用几何特征：不能代表“不可检测”

诊断协议：13 个推理安全井级特征；轨迹先做 101-ft rolling 平滑并每 50 ft 降采样，避免 1-ft 坐标量化噪声；logistic 与浅层 HGB；10 个不同 seed 的 5-fold Stratified OOF；每口井的得分都由未见该井的模型产生。

| `RMSE>20` 模型 | OOF PR-AUC | PR-AUC 10–90% | OOF ROC-AUC | precision/recall@31 | precision 10–90% |
|---|---:|---:|---:|---:|---:|
| logistic | **0.0802** | 0.0711–0.0902 | 0.5853 | **0.1677** | 0.1226–0.1968 |
| shallow HGB | 0.0679 | 0.0537–0.0949 | 0.5840 | 0.0677 | 0.0323–0.1000 |

主阈值 prevalence 是 0.0401。平滑后确有弱信号，但最佳模型选 31 口平均只命中约 5.2 口，约 26 口为误报；而 HGB 只命中约 2.1 口，说明几何选择不稳定。这里的正确结论只限于：**几何特征不够**，不能仅凭这一层推出模型自身不确定度也无法检测；本赛季止损是后续再叠加“不确定度检测弱 + 可实现 fallback 全负”后的端到端决定，见 §8.1。

### 7.4 模型自身不确定度复诊

输入与防泄漏：只使用 Gate2 PF 在推理时已有的 `pf_seed_std / pf_best_loglik_step / pf_mean_loglik_step / pf_spread_loglik_step / pf_seed_entropy / pf_effective_seeds`，将逐行 `pf_seed_std` 聚合为井级 mean/median/std/p75/p90/p95/max；没有把 `truth/TVT/formation` 放进检测特征。10 个 seed × 5-fold Stratified OOF，每口井均由未见该井的 detector 打分。

数据口径校验：用户点名的 `gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl` 实际只有 150 井/758,491 行；完整 `gate2_features_w773_sample2026_p500_s8.pkl` 才有 773 井/3,783,989 行。两者重叠 150 井的 6 个不确定度字段逐值最大差均为 0，因此用完整 cache 补齐 773 井。

| 灾难标签 | 最佳预设模型 | prevalence | OOF PR-AUC | PR-AUC 10–90% | precision@31 | precision@75 |
|---|---|---:|---:|---:|---:|---:|
| `RMSE>15`（75井） | logistic | 0.0970 | **0.1425** | 0.1390–0.1477 | 0.0968 | 0.1373 |
| `RMSE>20`（31井） | logistic | 0.0401 | **0.0954** | 0.0835–0.1188 | 0.1032 | 0.1173 |
| `RMSE>25`（18井） | shallow HGB | 0.0233 | **0.0945** | 0.0681–0.1404 | 0.1226 | 0.0840 |

`>20` 的 logistic top-31 平均命中约 3.2 口，top-75 平均命中约 8.8 口。它证明“不确定度比随机有信号”，但还不够把高风险井安全送入激进 fallback。

公开引擎两份报告的覆盖边界必须单列：`bimodal_selector_report.csv` 只有 3 口可见样例井且 0 active；`pf_seed_branch_hedge_report.csv` 也只有这 3 口，128-seed 分支仅 1 口 applied。三井在 control OOF 的 RMSE 为 3.4237 / 9.0165 / 7.3965，全部低于 15，所以无法从它们估计 PR-AUC。源码确实运行 128-seed，但本地没有 773 井逐井分歧 artifact；把 3 井结果外推到 773 井是不成立的。

检测层结论：几何 PR-AUC `0.0802`；8-seed 不确定度在三档标签上的最佳 PR-AUC `0.0954–0.1425`，仍不足以可靠挑井。公开 128-seed 报告的三井覆盖不足只作为证据边界，不再转化成新的实验待办。

## 八、per-well 最优常数 oracle 上界

全 773 井都用真值均值常数的 pooled RMSE 为 **9.0354097288**，与既有“oracle 9.04”一致。下表只把真灾难井替换为各自真值均值常数，其他井保持 `base+d`：

| 完美知道灾难标签 | oracle pooled RMSE | 相对 10.3722 上界增益 |
|---|---:|---:|
| `RMSE>15` 的 75 井 | 8.4748 | +1.8974 ft |
| `RMSE>20` 的 31 井 | 9.0604 | +1.3118 ft |
| `RMSE>25` 的 18 井 | 9.2853 | +1.0869 ft |

这些是**完美标签 + 真值拟合常数**的双重 oracle，不可实现，也是这条路线在 10.37 代理上的正确总上界。先前几何 logistic 选 31 井后再给予真值均值常数得到 `10.3054（+0.0668 ft）`，正确名称是 **selector-conditioned oracle**，不能冒充总上界。

用本轮最佳 mean-PR logistic detector 的 OOF top-K，再测试无需当前井真值的常数策略，结果仍为负：top-31 下，last-known TVT 常数约 `-0.4315 ft`，public 预测均值常数/交叉拟合 learned 常数约 `-0.1432/-0.1440 ft`；top-75 分别约 `-1.1997 / -0.3301 / -0.3294 ft`。作为对照，同一组选井若违规给予真值均值常数，top-31 约 `+0.0314 ft`、top-75 约 `+0.3430 ft`。这不是路线总上界，而是当前 detector 的兑现能力诊断。

⚠️ 全部数字只对应 **10.3722 的 arnav `base+d` 代理**。真实 6.439/约6.44 final engine 的误差结构与长尾规模没有 OOF 证据，以上井数、占比和 ft 收益均不可直接搬运。

### 8.1 本赛季止损决定

这条路线的正确状态是：**上界真实，但两层均未突破**。

1. **检测层失败**：几何 PR-AUC `0.0802`；8-seed 模型不确定度最佳 PR-AUC `0.0954–0.1425`，top-K precision 低。
2. **兜底层独立失败**：不读取当前井真值的可实现策略全部为负；top-31 为 `-0.14～-0.43 ft`，top-75 为 `-0.33～-1.20 ft`。

因此，即使未来单独改善检测器或删除此前的 128-seed 检测门槛，也没有解决第二层“换成什么”的问题。**本赛季 P1 正式降级止损，不做 128-seed 严格 OOF，不实现 fallback，不再投入。** 决策置信度 **0.95**。

未来赛季的完整反证条件必须同时满足两层，而不是只提高 detector 指标：

- 在与最终引擎误差结构一致的严格独立井级 OOF 上，仅用推理期量稳定识别长尾，且结果跨 seed/fold 稳定；
- 存在不读取当前井真值的具体 fallback，在嵌套 OOF 的 detector top-K 上稳定正增益，置信区间不跨零，并优于“保持原预测”；
- 端到端 detector+fallback 在最终引擎 OOF 上仍有正增益，而不是只在 10.37 `base+d` 代理上成立；
- 预注册后用未参与设计的独立井集确认，排除 selector 与 fallback 共同过拟合。

## 九、P0-c：V41 原版私有 kernel 终态

- private ref：`jinzhouli/rogii-v41-original-dynq0261-20260726@v1`
- 终态：`KernelWorkerStatus.COMPLETE`；private、CPU、`enable_internet=false`；7 Dataset + `AmgedAlfaqih/7-091-public` notebook input 与审计版一致。
- 原始归档 `.ipynb` 与上传 `.ipynb` 逐字节相同，SHA-256 都是 `f7008bdbc77e7dd5e55967fe3c4a72ac70a49e6c8b7de2787b682475a08672af`。
- 云端与上传 notebook 共 56 cells / 48 code cells，逐 cell `source` 完全相同；抽取代码 SHA-256 都是 `a5b416fdc9fdca491a633cb664e4840ddab01e3847f1e88a05da630aa7ea0848`。cloud-pull notebook 的 raw SHA 因执行输出被平台处理而不同，不代表源码差异。
- `submission.csv`：14,151 行、列严格为 `id,tvt`、ID 顺序匹配 sample、0 duplicate、0 NaN、全 finite；SHA-256 `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01`。命名输出与 `submission.csv` 逐字节一致。
- DYN 事务：输入 SHA `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`，命中 `00e12e8b` 的 4,301 行，均追加 `+0.261 ft`；其他 9,850 行完全不变。
- 日志最大时间戳 1007.419659s，`Traceback/Exception/NameError` 均 0 次。

要求的 guard 与 test-wells 日志原文：

```text
projection applied to 3 wells
train wells: 773 | test wells: 3
GUARDED override done: overridden=3 skipped=0 (skipped = kept the blend)
PF seed-branch hedge: {'applied': 1, 'skip_separation': 2}
```

机器可读审计：`docs/control_runs/2026-07-26/jinzhouli__rogii-v41-original-dynq0261-20260726/p0c_v1_audit.json`。

## 十、P0-d：V41 `DYN=0` 私有消融终态

- private ref：`jinzhouli/rogii-v41-ablation-dyn0-20260726@v1`
- 终态：`KernelWorkerStatus.COMPLETE`；private、CPU、`enable_internet=false`；依赖与 P0-c 相同。
- **这是我们的消融改动，不是原作者版本。** 56 cells 中只有 notebook cell 48 / code cell 43 的一行变化：
- **DO NOT SUBMIT**：最终 `submission.csv` 与已提交、已得 `6.566` 的 arnav control 逐字节相同；隐藏预测和分数必然相同，提交不会增加信息。

```diff
-_DYN_EXTRA_MAGNITUDE_FT = 0.261
+_DYN_EXTRA_MAGNITUDE_FT = 0.0
```

- 原 V41 notebook SHA `f7008bdbc77e7dd5e55967fe3c4a72ac70a49e6c8b7de2787b682475a08672af`；消融上传 notebook SHA `a7b0ce49c2bdb7da638608659c20b32c38c7a29c7d14f126bd4c52b2caa5a9a2`。
- 原 V41 抽取代码 SHA `a5b416fdc9fdca491a633cb664e4840ddab01e3847f1e88a05da630aa7ea0848`；消融抽取代码 SHA `45276f7c1761d6de4c848883b898a374742d0ded5ddc493b714a7e26c5f1f2f5`。云端与上传逐 cell `source` 完全相同。
- `submission.csv`：14,151 行、`id,tvt`、顺序匹配、0 duplicate、0 NaN、全 finite；SHA `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`。它与本次及 P0-c 的 `submission_before_dynamic_branch.csv` 都逐字节相同。
- P0-c 与 P0-d 只差 `00e12e8b` 的 4,301 行，绝对差为浮点表示下的 `0.260999999998603–0.261000000000422 ft`；其余行相同。这证明 authoring 三井夹具中，V41 最终输出相对其直接底座的全部数值变化就是 DYNQ0261 手调常数层。
- 日志最大时间戳 868.263739s，`Traceback/Exception/NameError` 均 0 次。

要求的 guard 与 test-wells 日志原文：

```text
projection applied to 3 wells
train wells: 773 | test wells: 3
GUARDED override done: overridden=3 skipped=0 (skipped = kept the blend)
PF seed-branch hedge: {'applied': 1, 'skip_separation': 2}
DYNQ0261 hidden-dynamic branch transaction: {
  "additional_shift_magnitude_ft": 0.0,
  "applied_branch_count": 1,
  "changed_rows": 0,
  "final_file_sha": "b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a",
  "unchanged_rows": 14151,
  "visible_shape_constants_used": false
}
```

源码 diff：`docs/control_runs/2026-07-26/jinzhouli__rogii-v41-ablation-dyn0-20260726/v41_dyn0_source.diff`；机器可读审计：`docs/control_runs/2026-07-26/jinzhouli__rogii-v41-ablation-dyn0-20260726/p0d_v1_audit.json`。

## 十一、新主线：每日重扫公开前沿

从现在到 `2026-08-05 23:59 UTC`，每次开工的固定第一动作是：

1. 按 `dateRun` 递减完整分页扫描全部公开 kernel；候选分数必须打开登录态页面读取真实 `Public Score / Best Score`，标题数字只作搜索词，不能当成绩。
2. 对候选源码与 arnav 家族做 notebook/code SHA、逐-cell diff、LCS 行覆盖比对；同源候选标明**无 blend 价值**，但仍可作为 A 槽直接底座替代。
3. 一旦发现页面真实分严格低于当日铜线，立即停止扩展扫描并报告用户：ref、精确版本、页面分、license、inputs、runtime、同源性与首要合规风险；先审计，不自动运行或提交。
4. 每次追加 `docs/INTEL_LOG.md`：UTC 时间、榜单队伍数/奖牌线/本账号名次、扫描范围、最好候选、页面证据、同源性、讨论区变化、访问状态及今日剩余提交次数。

这是本项目当前唯一保留的主动主线。它只授权只读侦察与记录，不扩大为自动提交、发布或任意候选运行授权。

## 十二、最终两选提前锁定

| 最终槽位 | 候选 | 作用 | 替换规则 |
|---|---|---|---|
| **A** | V41 `6.439` | LB 调优版，守上限 | 后续扫到更好的同源公开底座时，只替换 A |
| **B** | arnav control `6.566` | 干净版，防 DYNQ0261 等手调常数在 private LB 回吐，守下限 | 只有候选同时满足**非同源、页面真实分更低、且无手调常数**，才允许动 B |

`[用户确认]` A、B 均已有竞赛提交存在；不需要重复提交。最终选择规则现在锁定，后续情报只按上表决定替换哪个槽位。

## 十三、停止状态

- P0-c：原样 V41 已完成私有复现与审计；用户确认已有对应竞赛提交。
- P0-d：私有消融已完成并回答问题；**禁止提交**。
- P1：本赛季正式止损；不做 128-seed OOF，不实现 fallback。
- C-lockbox：未读取 manifest，未按 C 过滤/分组，未评分；保持 SEALED。
- Track B：未运行、未调参。
