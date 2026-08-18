# V60 只读审计：`evgendvorkin/roggi-physics-lb-7-872-v48@V60`

日期：2026-07-27 03:23 UTC  
边界：只读审计；未 push、未运行、未提交、未探额度、未触碰 C-lockbox。

## 结论

**BLOCK，不运行。** 页面真实 `Public Score / Best Score` 为 `[公开] 6.419 V60`，但源码
新增层 `Q0522` 明确绑定3井样例输出和井 `00e12e8b`，按字面无法在约200口隐藏井上
通过自己的 fail-closed。它还含明确手调常数，且尾部纯视觉代码被重复拼接两遍。

因此 V60 不能作为“直接可跑的更低分底座”。只生成了一个标为【我们的改动】的本地
去可视化审阅副本，保留 Q0522 原样以暴露阻断，不把它伪装成隐藏兼容版本。

## 页面、许可与来源

- 精确版本：`V60`，scriptVersionId=`338140271`。
- `[公开]` 页面：Public Score=`6.419`，Best Score=`6.419 V60`。
- 页面运行：`12m 36s · GPU T4 x2`；日志摘要=`756.1 second run - successful`。
- 许可：Apache-2.0。
- 页面正文未见 `Copied from private`；这只能证明当前页面未展示该标记，不能证明完整
  代码谱系没有私人中间版本。
- notebook SHA-256：
  `35b9aabf264bc7157dd39c02fc63ac830d1e831fcb0c2935ea38b6b93a96c7b9`。

## 输入依赖与离线可访问性

metadata 为关网 notebook，挂竞赛数据和7个 Dataset；本次对7个 `datasets files` 端点
逐一只读检查，均 exit 0：

1. `phongnguyn23021656/koolbox-offline`
2. `nina2025/rogii-03`
3. `pilkwang/rogii-model-package`
4. `thbdh5765/rogii-v10-fresh-artifacts`
5. `fleongg/rogii-claude-models-pub`
6. `needless090/rogii-tabicl-mirror`
7. `ravaghi/wellbore-geology-prediction-artifacts`

“当前可访问”不等于未来不可变；提交前仍须再核依赖与 exact version。源码实际主路径使用
koolbox、ridge artifact、learned models 和 model package；另挂的 `rogii-03`、v10、
tabicl 未在当前启用路径中出现明确读取，属于冗余输入，宜在后续审阅时进一步收缩。

沿用已逐项核过的同一7依赖许可证口径：`pilkwang/rogii-model-package`、
`thbdh5765/rogii-v10-fresh-artifacts`、`fleongg/rogii-claude-models-pub` 为 CC0-1.0；
`ravaghi/wellbore-geology-prediction-artifacts` 为 Apache-2.0；koolbox 离线包、
`nina2025/rogii-03` 与 tabicl mirror 的 Dataset license 未确认。opaque pickle/模型的训练来源
仍只能由公开说明和 manifest 间接判断，静态审计不能密码学证明。

## 与 arnav 的同源性和差异 cell

既有规范化比对：匹配5654行，覆盖 arnav `98.7598%`、覆盖 V60 `89.7603%`；不是独立
blend 引擎。逐 code-cell 最近匹配显示，绝大多数差异只是末尾换行或注释删减。实质差异：

1. **Control/Runtime/installer（V60 raw 1/3/5）**：预测开关与 arnav 相同，主要删除说明
   注释；没有新引擎。
2. **Projection/save cells（raw 44/48）**：主体计算与 arnav 相同，主要删除解释注释；
   不构成独立增量。
3. **Q0522（raw 85）**：新增手工后处理。硬编码：
   - `_EX_EXTRA_SHIFT = 0.522`
   - `_EX_EXPECTED_TOTAL_SHIFT = 2.522`
   - `_EX_EXPECTED_BASE_SHA = b192d3...d4a`
   - `_EX_EXPECTED_STATS['rows'] = 14151`
   - `_EX_EXPECTED_WELL = 00e12e8b`
   - `_EX_EXPECTED_ROWS = 4301`
   - 要求 branch source shift 恰为 `2.0ft`

   它只给该样例井4301行再加 `0.522ft`，并在任何 SHA/统计/井号/行数偏离时抛
   `RuntimeError`。这是样例井定向的 public-LB 手调常数，不是隐藏动态规则。
4. **Final summary（raw 89）**：只汇总 Q0522 输出，不改变预测。
5. **Visual appendix（raw 93）**：25,724字符，而且同一大段视觉 appendix 在单 cell
   内完整重复两遍；包含多轮 `groupby('well')`、subplot、plot/scatter/bar/text/savefig。
   纯报告但有明显隐藏规模运行时风险。

## 合规与隐藏兼容性

- 许可/关网/公开依赖表面条件通过。
- 明文 scoring 路径未发现读取隐藏测试真值、人工隐藏标签、竞赛外地质真值或截止后资源。
  `Q0522` 的 public-LB/样例井手调本身不等于已确认的 Kaggle 规则违规；这里的 BLOCK 是
  本项目“隐藏兼容、无手调常数、可复现”的提交门槛，而不是对作者作违规指控。
- 合规置信度0.85；主要不确定性仍是第三方二进制 artifact 的内部训练来源和 license 不明的
  软件/预测镜像。若其 manifest/来源显示含隐藏真值、人工隐藏标签或非公开资源，合规判断失效。
- `Q0522` 的可见样例井定向硬编码不满足本项目“隐藏规模兼容、无手调常数”的底座门槛；
  即使 Kaggle 页面显示6.419，也不能忽略源码与隐藏约200井之间的直接矛盾。
- 页面6.419与上述 fail-closed 如何同时成立，当前无法从公开页面证明。可能的反证只能是：
  获得精确 V60 隐藏重跑源码/日志，证明 scoring 路径跳过或动态改写了 raw85，或证明隐藏
  输入确实仍满足14151行/单井常数。现有证据均未提供这些条件。

## 运行时风险与处理

已生成本地【我们的改动】去可视化审阅副本，删除 raw 52/54/59/71/91/93；完整 diff：
`docs/control_runs/2026-07-27/v60_devisualized_review/v60_devisualized_source.diff`。
该副本仍保留 Q0522，所以仍是 **BLOCK / review-only**，不会运行。

本次没有私有运行，因此 `F`、`c`、`F+200c` 均为 `NA`；按新硬门槛，没有这些值就不具备
提交资格。

## 置信度与反证

- V60 页面/许可/依赖当前可访问：置信度0.99。
- 与 arnav 高度同源、无 blend 价值：置信度0.99。
- Q0522 是样例井定向手调且按字面不兼容隐藏约200井：置信度0.99。
- “页面6.419对应何种实际隐藏执行路径”：无法确认。

若精确隐藏重跑日志证明 raw85 在隐藏评分中未执行，或其输入仍逐项满足硬编码契约，则
“按字面会 fail-closed”的判断应撤回；在此之前不运行。
