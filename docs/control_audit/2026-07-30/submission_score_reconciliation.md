# Submission score reconciliation

日期：2026-07-30  
执行者：Codex Round 7  
范围：只读 Kaggle 提交历史、本地 artifact 字节与纯算术复核。零提交、零 quota
probe、零 cloud push/run/fork、零 C-lockbox 身份或标签访问。

## 结论

**评分文件 ↔ 本地 14,151 行 artifact 的对应关系为 `NOT ESTIMABLE`。**

Round 7 handoff 的 C-1 停止条件已经触发，且发现了更上游的口径错误：

1. Kaggle 登录态提交页与官方 API 均证明，exact-BYOD 的 7 个已回分 submission
   全部指向同一个 kernel version `338352660`，却得到 7 个不同 public score；
   A1-noGold 的 3 个 submission 也全部指向同一个 version `338744159`，却得到
   3 个不同分数。因此“8 抽配置全部不同”被排除，隐藏重跑中确有随机源。
2. 官方 API 对这些已回分对象报告的 `total_bytes` 约为 `31.20 MB`，而本地
   visible-sample `submission.csv` 恰为 `464,612 bytes / 14,151 rows`。本比赛是
   Code Competition，评分时会用隐藏输入重跑 notebook；本地三井输出不是被评分的
   隐藏重跑文件。
3. Kaggle 提交页/API 不提供每次隐藏重跑 `submission.csv` 的下载或 SHA-256。
   因而本地 SHA `b192…`、`3aa7…`、`fdf4…` 只能标识可见三井运行，不能赋给任一
   public score。
4. `docs/11_round2_verdict_and_p0_gold_is_noop_2026-07-30.md` §6.2–§6.5 把隐藏
   public score 配给本地三井文件的位移 `a=2.000/2.261`，该配对不成立。二次式的
   `c`、`MSE0`、`a*`、预测 `5.9872/5.8285` 均不是过定性检验结果，当前全部撤回。

因此 C-2 的 `a∈{5.0,7.5}` 只可在本地三井样例上机械生成，不能成为隐藏评分
submission。交接规定 C-1 阻断其他一切；本轮没有构建、push、run 或 submit C-2。

## 一手提交记录

来源：

- `[公开]` Kaggle 官方 API 快照：
  `data/intel/20260730T0939Z/submission_source_version_evidence.json`
- `[公开]` 登录态 Kaggle Submissions 页面；页面逐条显示 kernel version 与 score。
- `[自测]` 本地 output artifact 的 SHA、字节数与逐行 diff。

`scored SHA` 均为 Kaggle 未暴露，故严格写 `NOT ESTIMABLE`。`visible SHA / a`
只描述该 kernel 的三井可见运行，不描述评分隐藏重跑。

| submission_id | UTC | kernel version | public | API total_bytes | scored SHA | visible SHA | visible a | 同曲线检验 |
|---:|---|---:|---:|---:|---|---|---:|---|
| 54978689 | 2026-07-25 15:20:49.123 | `337884406` | 6.566 | 31,202,471 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55034461 | 2026-07-27 17:09:13.293 | `338352660` | 6.524 | 31,203,577 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55056680 | 2026-07-28 13:52:52.097 | `338352660` | 6.446 | 31,203,174 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55057061 | 2026-07-28 14:08:10.760 | `338352660` | 6.565 | 31,202,839 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55057064 | 2026-07-28 14:08:20.310 | `338352660` | 6.577 | 31,203,153 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55057068 | 2026-07-28 14:08:28.683 | `338352660` | 6.503 | 31,203,011 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55070895 | 2026-07-29 03:26:32.160 | `338352660` | 6.472 | 31,203,767 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55070897 | 2026-07-29 03:26:39.320 | `338352660` | 6.560 | 31,203,038 | NOT ESTIMABLE | `b192d3f3…ded4a` | 2.000 | NOT ESTIMABLE |
| 55019367 | 2026-07-27 05:31:22.167 | `338214483` | 6.501 | 31,200,852 | NOT ESTIMABLE | `3aa70259…1d01` | 2.261 | NOT ESTIMABLE |
| 55073374 | 2026-07-29 05:58:01.280 | `338744159` | 7.446 | 31,201,501 | NOT ESTIMABLE | `3aa70259…1d01` | 2.261 | NOT ESTIMABLE |
| 55073377 | 2026-07-29 05:58:07.690 | `338744159` | 7.504 | 31,200,595 | NOT ESTIMABLE | `3aa70259…1d01` | 2.261 | NOT ESTIMABLE |
| 55073379 | 2026-07-29 05:58:14.330 | `338744159` | 7.533 | 31,200,736 | NOT ESTIMABLE | `3aa70259…1d01` | 2.261 | NOT ESTIMABLE |

## 本地三井 artifact 审计

四个本地运行的 `submission_before_branch_hedge.csv` 都逐字节相同：

```text
rows       14,151
bytes      visible final = 464,612
prebranch  fdf4a8175b6ec6a70c9b78fd6916ac3c317e43f7e9c08bbca87cd02314801ca9
```

相对 prebranch 的本地可见文件：

| visible run | final SHA-256 | changed | unchanged | well | constant shift |
|---|---|---:|---:|---|---:|
| control `337884406` | `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a` | 4,301 | 9,850 | `00e12e8b` | +2.000 |
| BYOD `338352660` | `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a` | 4,301 | 9,850 | `00e12e8b` | +2.000 |
| A1 `338214483` | `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01` | 4,301 | 9,850 | `00e12e8b` | +2.261 |
| noGold `338744159` | `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01` | 4,301 | 9,850 | `00e12e8b` | +2.261 |

这张表证明 visible artifact 的一维关系；它同时证明这些 bytes 不能解释隐藏分数：
同一个 visible `a=2.000` 对应 8 个分数，同一个 visible `a=2.261` 对应
`6.501/7.446/7.504/7.533`。

## “反解 a”的严格状态

实际隐藏评分文件的 `a` 或更高维位移向量均不可见，所以真实 `a` 为
`NOT ESTIMABLE`。若强行沿用已撤回的二次式，较小根会是：

| submission_id | public | 强制较小根 |
|---:|---:|---:|
| 54978689 | 6.566 | 2.000000 |
| 55034461 | 6.524 | 2.167480 |
| 55056680 | 6.446 | 2.490320 |
| 55057061 | 6.565 | 2.003940 |
| 55057064 | 6.577 | 1.956801 |
| 55057068 | 6.503 | 2.252815 |
| 55070895 | 6.472 | 2.380873 |
| 55070897 | 6.560 | 2.023676 |
| 55019367 | 6.501 | 2.261000 |
| 55073374 | 7.446 | -0.920995 |
| 55073377 | 7.504 | -1.089030 |
| 55073379 | 7.533 | -1.172304 |

这些数是“把 score 塞进旧曲线后由曲线定义出来的根”，不是从评分文件测出的位移；
用它们再宣称“全部点共曲线”是循环论证，不能作为第三点或过定性验证。

## 决策

- exact-BYOD 七次同 version 的分数确实不同，所以“同配置重抽期望严格为 0”被反驳。
- 随机性通过的是隐藏重跑的完整 pipeline；它是否只来自 post-guard branch、涉及多少井、
  是否仍是一维平移，当前均 `NOT ESTIMABLE`。
- `σ_LB≈0.05` 仍是这个 exact version 的经验分布描述，但不能再用 visible 三井 SHA
  解释其机制。
- C-2 shift family：**STOP / NOT BUILT**。必须先取得能在隐藏输入上生成相同 baseline
  的合法、运行时合规路径；静态嵌入 14,151 行 visible CSV 会产生错误的隐藏 submission。

置信度：`>0.999`（kernel version/score 来自登录态页面与官方 API；本地字节审计可复现）。  
证伪条件：Kaggle 提供每个 submission 的实际隐藏 `submission.csv`，并证明其 ID/行数、
SHA 与 464,612-byte 的本地三井文件一致；或提供平台文档证明 Code Competition 的
上述 `total_bytes` 与隐藏评分文件完全无关且评分实际使用本地三井 bytes。
