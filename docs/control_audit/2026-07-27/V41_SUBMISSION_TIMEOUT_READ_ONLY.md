# V41 竞赛提交超时只读查证

日期：2026-07-27 02:55–03:00 UTC  
对象：2026-07-26 13:09:36 UTC 的 V41 提交；Notebook
`jinzhouli/rogii-v41-original-dynq0261-20260726@v1`  
边界：只读；未重新提交、未修改代码、未触碰 C-lockbox。

## 结论

登录态 Submissions 页面把该条记录明确标为 **`Error / Notebook Timeout`**。
`COMPLETE` 只是该次 submission/scoring 生命周期已经终止，不代表成功产生分数；
页面没有 public score，所以它没有改变队伍最好分 `6.559`。

Kaggle 详情框原文：

> Notebook Timeout
>
> Your submission notebook exceeded the allowed runtime. Review the competition's
> Code Requirements page for the time limits. Note that the hidden dataset can be
> larger/smaller/different than the public dataset.

列表原文为 `Error`、`Notebook Timeout · 14h ago`。页面没有给出 Python traceback、
具体超时 cell 或任何 `DYNQ0261:` 异常文本。

同页另有一条**不同记录**：`Notebook Running · 5h ago · probe`。榜单相应显示
`This is your best entry, but your most recent submission is still being scored...`；
不能把这条仍在运行的 probe 与 13:09 的 timeout 混为一条。本次查证没有创建它。

## DYNQ0261 fail-closed 排查

DYNQ0261 cell 对用户点名的五种异常分别同步抛出：

| 检查 | 源码错误文本 |
|---|---|
| branch report 缺失 | `DYNQ0261: PF branch report is missing` |
| 列不匹配 | `DYNQ0261: branch report missing columns [...]` |
| `abs(shift)<0.01` / 非有限 | `DYNQ0261: invalid applied shift for <well>: <shift>` |
| 行数或井号不符 | `DYNQ0261: branch/sample row mismatch for <well>: report=... sample=...` |
| mask 重叠 | `DYNQ0261: overlapping applied branch masks` |

这些检查只是 CSV 读取、列/行比较和布尔 mask，命中时会立即 `RuntimeError`；正常
Kaggle 表现应是 notebook exception/error，而不是“exceeded the allowed runtime”。
当前网页没有其中任何一条。因此：

- **已确认**：评分失败的 Kaggle 原因码是 notebook runtime timeout。
- **高置信度（0.95）**：没有证据支持 DYNQ0261 fail-closed 是这次失败原因；从错误
  类型看也不相符。
- **较可能但未确认**：隐藏重跑在到达靠后的 DYNQ0261 transaction 前，或在其后续
  单元完成前，就被 9 小时上限终止。Kaggle 未公开隐藏重跑逐-cell日志，无法定位
  最后一条已执行 cell。

反证条件：若 Kaggle 后续公开该隐藏重跑日志并出现上述任一 `DYNQ0261:`
`RuntimeError`，或官方确认 timeout 标签会用于即时 Python exception，则应撤回
“DYN fail-closed 未触发”的判断。

## 为什么与原作者 6.439 仍有表面矛盾

- `[公开]` 精确 V41 authoring 页面运行约 `929.2s`；`[自测]` 我们的三井私有复现
  最大日志时间 `1007.42s`，CPU、关网。
- 竞赛 discussion 中有同类“公开三井约15分钟、隐藏评分9小时后 timeout”的报告；
  回复者把原因解释为隐藏集约200井导致的规模放大。该讨论是参赛者经验，**不是
  组织方官方结论**，只能旁证时间规模风险。
- 原作者精确页面曾产生 `6.439`，说明至少有一次对应公开版本/当时运行环境成功
  完成评分；当前证据不足以确定为何我们的同源重跑超时。可能涉及隐藏井规模与
  井长分布、运行环境负载或挂载依赖的时点状态，但这些都尚无直接证据。

所以最终定性应保持两层：**本次失败原因已确认是 runtime timeout；导致同源版本
一次成功、一次超时的上游差异仍未确认。**

## 当日网页状态

- 登录态剩余次数原文：`You have 5 submissions remaining today. This resets in 21 hours.`
  读取后点击 Cancel，没有提交。
- 榜单：5766队；页面显示本队 `6.559`、第1054、Entries=8；原始 CSV 的同分
  score-rank 为1053。
- 今日公开前沿停止点：`evgendvorkin/roggi-physics-lb-7-872-v48@V60` 页面真实分
  `6.419`，但与 arnav 的代码行覆盖 `98.7598%`，属于同源更低分，只能作为 A 槽
  替换候选，没有 blend 价值；未运行、未提交。
