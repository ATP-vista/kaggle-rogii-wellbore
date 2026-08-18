# Round 13 执行报告｜2026-08-04｜3×`a=-0.55` + 2×exact-BYOD control

执行窗口：`2026-08-04T01:25Z–02:14Z`。结果：交接授权的三次独立
`a=-0.55,c1=0,c2=0` 位移载体与两次不可变 exact-BYOD control 同版本 hidden rerun
均获 Kaggle 提交成功回包；批后唯一一次 CLI 字段投影登记读取确认五条记录存在、当时
均为 `PENDING`，随后按用户要求停止读取。用户于 14:44Z 通知出分后，14:45Z 仅做
一次授权 score readout；五条均为 `COMPLETE`，详见
`round13_score_readout_20260804.md`。

## 1. D-2 routine 与 tripwire

`[公开]` 01:25Z leaderboard archive 共 6,102 队，金/银/铜线为第 22/305/610 名的
`5.562/6.361/6.410`；本账号最好 `6.437`、官方 Rank 858。

- tripwire 1 不触发：`6.410 < 6.437`，账号仍在铜牌区外；
- `[自测]` 短窗截止外推 `6.401320`，相对交接基准 `6.3998` 偏
  `+0.001520`，tripwire 2 不触发；
- `[公开]` dateRun 全扫 1,100 refs，第 12 页原样 `Not found`；
- `[公开]` 新候选 `evgendvorkin/rogii-physics-lb-7-872-v48` 精确 V59 页面最好分
  `6.361`，但输出固定 `00e12e8b`、4,301/14,151 行并列出三口可见样例井，
  Gate 1 失败，未运行、fork 或提交；
- routine 前按 08-04 UTC 时间戳计数为已用 `0/5`，没有 quota probe。

完整证据见 `docs/INTEL_LOG.md` 的 `2026-08-04 01:25 UTC` 条目及
`data/intel/20260804T0125Z/`。

## 2. 两臂载体与云端 fail-closed 审计

三份位移载体从冻结、已审计的 Round 9 `a=-0.55` notebook 逐字节复制，只修改私有
Kaggle `ref/title/code_file`。共同本地 notebook SHA-256 为
`64d8015f1544399a713af3e825a5ab66cf7d2f15f26f394c2c687669d8b6d976`；
四项 metadata 全部保真。两份 control manifest 则都引用交接指定的不可变原版 V1：
`jinzhouli/rogii-arnav-control-byod-pin-20260728a / scriptVersionId 338352660`，
没有新 push、没有代码或 metadata 修改。

| arm/draw | private V1 / scriptVersionId | visible rows | 审计要点 | visible submission SHA |
|---|---|---:|---|---|
| control 1 | `rogii-arnav-control-byod-pin-20260728a` / `338352660` | 14,151 | exact unchanged，shared audit PASS | `b192d3f348ae…` |
| control 2 | `rogii-arnav-control-byod-pin-20260728a` / `338352660` | 14,151 | exact unchanged，shared audit PASS | `b192d3f348ae…` |
| shift 1 | `rogii-round13-neg055-draw-1-20260804` / `340028694` | 14,151/14,151 | 全行 `-0.55`，`0.054289s` | `a864d2567d97…` |
| shift 2 | `rogii-round13-neg055-draw-2-20260804` / `340028706` | 14,151/14,151 | 全行 `-0.55`，`0.052297s` | `a864d2567d97…` |
| shift 3 | `rogii-round13-neg055-draw-3-20260804` / `340030332` | 14,151/14,151 | 全行 `-0.55`，`0.050950s` | `a864d2567d97…` |

`[自测]` 三次 shift authoring 均自然 `COMPLETE`，逐份 source/output/log/metadata
审计均 `PASS`：sample ID 顺序正确、TVT 有限、14,151 行全部被施加位移、原 source
cells 不变、四项 metadata 全等，且 Ridge 五折与 LightGBM/CatBoost 指纹齐全。
`[自测]` control 的新鲜只读云端审计确认原版 notebook SHA
`d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90`，
可见输出逐字节等于归档 control。

相同 visible SHA 只证明三口可见样例下的载体性质，不证明 hidden 输出相同。三个 shift
以不同 `scriptVersionId` 和 submission ID 证明独立运行；两个 control 按交接的
“同版本重新提交”条款复用不可变 `338352660`，以不同 competition submission ID
证明两次独立 hidden rerun。本文不把它们误写成五个不同 authoring 版本。

## 3. 今日五抽与 Kaggle 受理

| 实际顺序 | 臂 / draw | kernel V1 / scriptVersionId | submission id | UTC | submit 正文 |
|---:|---|---|---:|---|---|
| 1 | control 1/2 | `rogii-arnav-control-byod-pin-20260728a` / `338352660` | `55225992` | `01:45:05.423` | `4 submissions remaining today` |
| 2 | control 2/2 | `rogii-arnav-control-byod-pin-20260728a` / `338352660` | `55225995` | `01:45:09.793` | `3 submissions remaining today` |
| 3 | shift 1/3 | `rogii-round13-neg055-draw-1-20260804` / `340028694` | `55226343` | `02:02:04.903` | `2 submissions remaining today` |
| 4 | shift 2/3 | `rogii-round13-neg055-draw-2-20260804` / `340028706` | `55226345` | `02:02:09.547` | `1 submissions remaining today` |
| 5 | shift 3/3 | `rogii-round13-neg055-draw-3-20260804` / `340030332` | `55226544` | `02:12:05.530` | `0 submissions remaining today` |

五次有效 submit 均显式带 `-f submission.csv` 且 exit 0，配比严格为 3 shift : 2
control，没有跨臂补位。`[公开]` 02:12Z 只读一次官方 submission 列表，CLI 投影为
`csv(ref,fileName,date,description,status)`，在投影层排除 score 字段；五条 id、时间、
描述均匹配且当时均为 `PENDING`。证据见
`official_registration_evidence_20260804.txt`。从执行收口到用户 14:44Z 通知出分之前，
没有重复读取、等待或轮询判分。

提交确认置信度 `>0.999`。若 Kaggle 官方记录缺失任一 id、映射到不同臂/kernel，
或日后把对象标为 rejected/error，即可证伪“成功进入判分队列”；当前不主动读取后者。

## 4. 分数与最终槽位信号（14:45Z 回分补记）

**本轮位移抽最好分 `6.463`，vs 槽 A `6.437` -> 不替换槽 A。**

**本轮 control 抽最好分 `6.447`，vs 槽 B `6.446` -> 不替换槽 B。**

- 五条 public score 为 control `6.447/6.518`、shift `6.570/6.463/6.510`，
  private score 全部空；
- 五条状态均为 `COMPLETE`；现有槽 A `55151528/6.437/shift`、槽 B
  `55056680/6.446/control` 均未触碰；
- 加样后 control `n=11, mean=6.503636, sd=0.048804`，shift
  `n=16, mean=6.497250, sd=0.032919`；方差比 `2.197959`、双侧
  `p=0.163359`，方差差异证据较 Round 12 减弱；
- 若用户另行授权 08-05 最后五抽，规划为 `5×control`；本回分不构成提交授权；
- 本 session 没有打开或修改最终选择页面，没有 quota probe、C-lockbox 访问或公开发布。

## 5. 异常、边界与证伪条件

不可变 control 和三个新 shift 的精确版本 `pull /1` 各返回一次 403；同对象的
`status`、精确 `output`、完整日志与无版本 `pull` 均成功，故记录为端点级故障，不判
整体访问受阻。routine 候选 V59 也有同型版本化 pull 403，但其 status/output 成功，
并已因可见井硬编码独立 BLOCK。

范围内完成置信度 `>0.999`。可证伪条件：任一 JSON 不能解析；任一云审计不为
`PASS`；本地 carrier bytes 或四项 metadata 与冻结源不同；官方五条登记缺失/错配；
或存在用户通知前/本次授权读取后的额外 score 轮询、C-lockbox、修改 final slots、
公开发布的证据。
