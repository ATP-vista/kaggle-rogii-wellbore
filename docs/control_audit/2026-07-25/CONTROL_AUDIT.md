# Track A public control audit — 2026-07-25

## 结论

**推荐 control：`arnavsalkade/rogii-public-6-451-base@v1`。**

使用时必须把它记为 `[公开]` **6.504**，不能沿用标题中的 6.451。
它是今天四个 handoff 候选中当前可访问、真实 Public Score 最低且公开来源
相对清楚的一个。其代码与 `leonidzaporozhets/new-strategy-score-6-213@v1`
逐字相同；两者页面分数差 0.012，但不能据此推断同代码随机漂移，页面版本归属仍需分别核实。

这是“明确推荐”，但不是“已完全本地复现”。公开运行输出、日志、源码和
依赖已经下载并在本地审计；完整 OOF 重跑仍被 7.3GB 特征 artifact、
GPU-only 参数和跨 Python/scikit-learn pickle 兼容性阻塞。Track B 报表中的
control 误差相关项在获得同口径本地 OOF 前必须保持 `NA`，不能用 LB 分替代。

置信度：**中高**（在当前四候选内）。  
反证条件：本账号同源码重跑显示 arnav 不稳定或失败；依赖失效；发现 artifact
包含隐藏测试真值；或出现依赖更少、真实页面分更低、可完成本地 OOF 的当天公开
control。

## 候选对比

| 候选 | 今日页面真实 Public Score | license / 公开状态 | Kaggle 离线运行 | 依赖 | 随机性与复现 | 结论 |
|---|---:|---|---|---|---|---|
| `pi500phys/rogii-public-6-40-guard-repro` | `[公开]` **11.711**（标题 6.40） | Apache-2.0；公开可下载 | `[公开]` 13m19s，GPU T4×2，关网，成功 | 8 个 Dataset | 128-seed PF + 24/48-seed visible-prefix；公开样例输出与 arnav 的 prediction RMSE 为 `[自测]` 7.8899 ft | **淘汰**：标题严重失真；额外 public-overlap 写回路径在 3 个样例井全部触发 |
| `fleongg/rogii-codex-public-6-40-guard` | `NA` | CLI 两次 403；登录 Chrome 显示 `We can't find that page.` | 无法核实 | 无法核实 | 无法核实 | **淘汰**：当前失效/私有/slug 无效 |
| `arnavsalkade/rogii-public-6-451-base` | `[公开]` **6.504**（标题 6.451） | Apache-2.0；公开可下载 | `[公开]` 13m46s，GPU T4×2，关网，成功 | 8 个 Dataset；1 个额外挂载在当前显式路径下未使用 | 与 leonid 抽取代码 SHA-256 完全相同；公开样例输出逐字节相同 | **推荐**：四者真实分最低；标题偏差较小；无“copied from private”页面标记 |
| `leonidzaporozhets/new-strategy-score-6-213` | `[公开]` **6.516**（标题 6.213） | Apache-2.0；公开可下载；页面标记 `Copied from private notebook` | `[公开]` 12m44s，GPU P100，关网，成功 | 7 个 Dataset | 与 arnav 同代码、同样例输出；两页面分差 `[公开]` 0.012，版本归属未解析，**不得归因为随机重跑** | **备选**：少一个当前未使用的挂载，但标题与真实分差更大、上游私有来源更弱 |

## 源码与输出核验

- arnav 与 leonid 抽取代码 SHA-256 均为
  `f98b963ac6eb4bb6998b23855c89af1f2dc1da61992b660dfd66cd1df8982188`。
- 两份公开 `submission.csv` 都是 14,151 行、列严格为 `id,tvt`、0 重复 ID、
  全部有限，文件 SHA-256 都是
  `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`。
- 相同代码/样例输出关联的页面分为 6.504 与 6.516。当前本账号 control 又以
  相同输出 SHA 得到 6.566，且同代码同环境流水线确定；这些分差应标为页面/版本
  归属未解析，不能再称为 PF 重播种漂移。
- 核心路径包含 128-seed likelihood PF、500 particles、24-seed 校准、
  48-seed final visible-prefix、预训练 LightGBM/CatBoost/Ridge、visible-prefix
  选择和轻量 model-package correction。代码超过 5,800 行，能够静态追踪，
  但不属于易懂的最小 control。
- 未发现 notebook 内的联网请求；metadata 明确 `enable_internet=false`。

## Dataset 依赖

今天八个 metadata 和文件清单都可通过 Kaggle CLI 读取，因此当前属于
“公开可访问”。`datasets status` 端点对所有条目统一返回 404，但随后
metadata/files 均成功，故该 404 不是单项失效证据。

| Dataset | 内容角色 | license | 当前判断 |
|---|---|---|---|
| `phongnguyn23021656/koolbox-offline` | `koolbox` wheel；源码有 fallback Trainer shim | `unknown` | 可读；再发布权未确认 |
| `nina2025/rogii-03` | 多份历史 submission CSV；代码未见显式路径 | `unknown` | 当前可能是冗余挂载 |
| `pilkwang/rogii-model-package` | 可选 model-package correction | CC0-1.0 | 可读；默认 correction 启用但可在差异过大时自动关闭 |
| `thbdh5765/rogii-v10-fresh-artifacts` | 多模型 / OOF / TabICL artifacts；代码未见显式路径 | CC0-1.0 | 当前可能是冗余挂载 |
| `yuki16/rogii-model-package` | arnav 独有的额外挂载 | `unknown` | 显式 root 指向 pilkwang，当前未确认被使用 |
| `fleongg/rogii-claude-models-pub` | 3 个预训练 LGBM + features | CC0-1.0 | **有效依赖**；缺失会转为全量重训 |
| `needless090/rogii-tabicl-mirror` | TabICL wheel/checkpoint | `unknown` | 当前可能是冗余挂载 |
| `ravaghi/wellbore-geology-prediction-artifacts` | 7.3GB 特征表 + 5 个 trainer pickle | Apache-2.0 | **有效依赖**；缺失会触发 GPU 重训，9h fallback 未证明 |

公开可下载意味着技术上可以复制到本账号，但四个 `unknown` license 条目没有
再发布授权证据。不能把“可下载”表述成“可合法镜像”。所有外部 artifact 都由
他人账号维护，删除或改版会造成供应链断裂。

## 合规与 leakage 审计

- 未发现读取隐藏测试 TVT、手工隐藏测试标注或付费商业数据库。
- 所有模型/artifact 当前来自公开 Kaggle Dataset，并早于截止日可访问。
- `pi500phys` 额外包含 `Public-test overlap calibration`：只有测试轨迹与训练轨迹
  在 `MD,X,Y,Z,GR` 上逐行精确相同时，才读取对应训练 `TVT` 并以 0.055 权重
  混入。公开样例正是训练复制品，所以三井全部触发；隐藏新井则保持上游预测。
  这不是读取隐藏测试真值，但会污染本地样例复现，而且对真正隐藏测试无保证，
  因此不能作为 control。
- arnav/leonid 也包含 same-well/contact guard；真实隐藏新井无匹配时应 fallback。
  在没有官方逐项 legality 回复的情况下，不把这种 guard 作为我们原创方案的
  可复用结论。
- 讨论区 Recent Comments 今日未见新的官方规则变更或公开 artifact 禁令。
  关于商业付费外部数据的 4 天前 clarification 仍为 0 回复，不能外推。

## 风险清单

1. 标题分数不可信：四个候选中三个标题与页面真实分不一致。
2. arnav/leonid 是 artifact-heavy 大栈，缺少可靠的 artifact-free ≤9h fallback。
3. 预训练 pickle 依赖 Python/scikit-learn/自定义 `Trainer` 版本，存在反序列化风险。
4. 四个 Dataset license 为 `unknown`，不应擅自镜像或重新发布。
5. 当前只完成公开输出 replay，不是本账号隐藏集重跑；本地 OOF correlation 尚缺。
6. 公开样例只有 3 井且来自训练复制，不能证明隐藏测试性能。
7. 128-seed / 24+48-seed 多段 PF 在当前同代码同环境运行中表现为确定性；改变 seed
   集合或 seed 数会形成新模型变体，不是同一 control 的随机重跑。
8. 公开 control 误差相关不能用 LB 标量估计，必须等待同口径逐行 OOF。
