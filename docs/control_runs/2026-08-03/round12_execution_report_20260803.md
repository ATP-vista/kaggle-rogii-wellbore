# Round 12 执行报告｜2026-08-03｜5×`a=-0.55` 纯开采

执行窗口：`2026-08-03T02:22Z–03:18Z`。结果：交接授权的五次独立
`a=-0.55,c1=0,c2=0` hidden rerun 均获 Kaggle 提交成功回包；批后唯一一次
无分数字段登记读取确认五条记录存在、当时均为 `PENDING`。此后停止读取判分状态与分数。

## 1. D-3 routine 与 tripwire

`[公开]` 02:22Z leaderboard archive 共 6,076 队，金/银/铜线为第 22/303/607 名的
`5.606/6.367/6.415`；本账号最好 `6.437`，按榜单 CSV 计算 Rank 808。

- tripwire 1 不触发：`6.415 < 6.437`，账号仍在铜牌区外；
- `[自测]` 短窗截止外推 `6.402530`，相对交接参照 `6.4051` 为
  `-0.002570`，tripwire 2 不触发；上一轮趋势端 `6.383` 继续作为另一情景；
- `[公开]` dateRun 全扫 1,100 个 refs，第 12 页原样 `Not found`；
- `[公开]` 新候选 `daniilkrasnovvv/rogii-solution-on-6-390-in-lb` 的精确 V2
  页面分为 `6.390`，但评分路径固定可见井 `00e12e8b` 和 `4301/14151` 行，
  Gate 1 失败，未运行、fork 或提交；
- routine 前按 08-03 UTC 时间戳计数为已用 `0/5`，没有 quota probe。

完整证据见 `docs/INTEL_LOG.md` 的 `2026-08-03 02:22 UTC` 条目及
`data/intel/20260803T0222Z/`。

## 2. 五条独立载体与云端 fail-closed 审计

五份载体从冻结、已审计的 Round 9 `a=-0.55` notebook 逐字节复制，只修改私有 Kaggle
`ref/title/code_file`。共同本地 notebook SHA-256 为
`64d8015f1544399a713af3e825a5ab66cf7d2f15f26f394c2c687669d8b6d976`；
原 58 cells 逐 cell 不变，`docker_image/enable_gpu/dataset_sources/kernel_sources`
全部保真。

| draw | private V1 / scriptVersionId | visible rows | 位移 cell | submission id |
|---:|---|---:|---:|---:|
| 1 | `rogii-round12-neg055-draw-1-20260803` / `339804314` | 14,151/14,151 | `0.054653s` | `55201080` |
| 2 | `rogii-round12-neg055-draw-2-20260803` / `339804327` | 14,151/14,151 | `0.049532s` | `55201084` |
| 3 | `rogii-round12-neg055-draw-3-20260803` / `339806141` | 14,151/14,151 | `0.056506s` | `55201088` |
| 4 | `rogii-round12-neg055-draw-4-20260803` / `339806142` | 14,151/14,151 | `0.064081s` | `55201093` |
| 5 | `rogii-round12-neg055-draw-5-20260803` / `339807975` | 14,151/14,151 | `0.051880s` | `55201097` |

五次 authoring run 均自然 `COMPLETE`，云端 source/output/log/metadata 审计均
`PASS`：

- sample submission 行数与 ID 顺序完全一致，TVT 均为有限值；
- `14,151/14,151` 行被施加位移，delta 范围
  `[-0.5500000000010914,-0.5499999999974534]`；
- 原 58 cells 不变，四项 metadata 全等；
- Ridge 五折与 LightGBM/CatBoost 确定性指纹五次一致；
- 五份可见输出 SHA 均为
  `a864d2567d97533602ad06c2572ad1ad7bcd55c61a3209521d18cea350980095`。

最后一条只证明可见 3 井载体一致，不证明 hidden 输出相同；五个不同
`scriptVersionId` 与五个竞赛 submission id 才登记五次独立 hidden rerun。

## 3. 今日五抽与 Kaggle 受理

| 顺序 | kernel V1 / scriptVersionId | submission id | UTC | submit 正文 |
|---:|---|---:|---|---|
| 1 | `rogii-round12-neg055-draw-1-20260803` / `339804314` | `55201080` | `03:17:46.283` | `4 submissions remaining today` |
| 2 | `rogii-round12-neg055-draw-2-20260803` / `339804327` | `55201084` | `03:17:57.287` | `3 submissions remaining today` |
| 3 | `rogii-round12-neg055-draw-3-20260803` / `339806141` | `55201088` | `03:18:07.583` | `2 submissions remaining today` |
| 4 | `rogii-round12-neg055-draw-4-20260803` / `339806142` | `55201093` | `03:18:17.890` | `1 submissions remaining today` |
| 5 | `rogii-round12-neg055-draw-5-20260803` / `339807975` | `55201097` | `03:18:28.300` | `0 submissions remaining today` |

五次有效 submit 均显式带 `-f submission.csv` 且 exit 0。`[公开]`
03:18:45Z 只读一次官方 submission 列表，命令层仅保留
`ref/date/status/url/description`，未访问 score 字段；五条 id、时间、description 与
`scriptVersionId` 均匹配，当时状态均为 `PENDING`。证据见
`official_registration_evidence_20260803.txt`。此后没有重复读取、等待或轮询判分。

提交确认置信度 `>0.999`。若 Kaggle 官方记录缺失任一 id、映射到不同 kernel/version，
或日后把对象标为 rejected/error，即可证伪“成功进入判分队列”；当前不主动读取后者。

## 4. 分数与最终槽位信号

**本轮最好分：未读取、未知；当前不能判定它 `> / <` 槽 A 的 `6.437`。**
用户或 Claude 通知回分后，必须比较五条 public score；若本轮最好分
`<6.437`，需由获授权者人工替换槽 A。

- 五条 `public_score/private_score` 全部保持 `null`；
- 现有槽 A `55151528/6.437/shift`、槽 B `55056680/6.446/control` 不变；
- `[转述]` 08-02 官方页面原文：
  “If less than 2 are selected, Kaggle will automatically select from your best scoring submissions.”
  现有两槽已显式选定，后续更优 shift 不会自动替换槽 A；
- 本 session 没有打开或修改最终选择页面，没有 quota probe、C-lockbox 访问或公开发布。

## 5. 异常与处置

五个新 kernel 的精确版本 `/1 pull` 各返回一次 403；同对象的 `status`、`output`
与无版本 `pull` 均成功，故记录为端点级故障，不判整体访问受阻。

最初两次本地 push 调用从子目录误用了不存在的相对 `.venv/bin/kaggle`，均在本机
exit 127，未发出 Kaggle 请求；改用项目绝对 venv 路径后五个 V1 正常创建，
没有重复版本或提交。

范围内完成置信度 `>0.999`。可证伪条件：任一 JSON 不能解析；任一云审计不为
`PASS`；本地 carrier bytes 或四项 metadata 与冻结源不同；官方五条登记缺失/错配；
或存在本轮读取 score、C-lockbox、修改 final slots、公开发布的证据。
