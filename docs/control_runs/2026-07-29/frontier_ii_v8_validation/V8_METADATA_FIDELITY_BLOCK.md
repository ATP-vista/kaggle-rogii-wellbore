# Frontier-II V8 metadata 保真记录：阻断已解除（2026-07-29）

范围：精确公开版本 `prvsiyan/rogii-public-score-frontier-ii-visuals@V8`，
`scriptVersionId=338353575`。

此前停止是正确的：普通 CLI 返回的是当前 V20 metadata，不能倒灌给 V8。用户随后明确
允许读取精确 V8 元数据；本轮通过登录态页面官方
`kernelsService.listKernelVersions({kernelId:126680965})` 取得版本记录，原始规范化证据在
`exact_metadata/KAGGLE_INTERNAL_VERSION_RECORD.json`。

## 精确四字段

| 字段 | V8 精确值 | 状态 |
|---|---|---|
| `docker_image` | `gcr.io/kaggle-images/python@sha256:c370a5ff133d162d17c2dca332b50f3e85c0b0ed1471ee18e98e3009eee80b08` | 已确认 |
| `enable_gpu` | `false`；accelerator=`none` | 已确认 |
| `dataset_sources` | `phongnguyn23021656/koolbox-offline`; `nina2025/rogii-03`; `thbdh5765/rogii-v10-fresh-artifacts`; `fleongg/rogii-claude-models-pub`; `needless090/rogii-tabicl-mirror`; `ravaghi/wellbore-geology-prediction-artifacts` | 已确认 6 项 |
| `kernel_sources` | `packagemanager/pm-125564438-at-07-07-2026-07-28-00` | 已确认 |

附加官方字段：`pinning_type=unpinned`、`used_custom_docker_image=false`、internet=false、
runtime=`500.8493253s`、succeeded=true。此前记录中的
`AmgedAlfaqih/7-091-public` 来源识别错误，已由精确 commit settings 与 Input UI 共同纠正。

## 解阻后的执行状态

- exact V8 private fidelity run：`COMPLETE`，云端 metadata 四字段保真；
- Frontier r1/r2 warmed-repeat：报告、日志、输出、云端 source/metadata 均已回拉；终态
  `ERROR` 来自报告写入后的显式预期停止；
- 两次 paired ratio：`0.637192 / 0.649195`，均满足 handoff 的 `<=1.0`；
- 零 Kaggle 竞赛提交，C-lockbox 未触碰。

完整结论见 `ROUND4_REPORT.md`。原阻断判断的置信度仍为 `0.999`：在精确 docker 未取得前
不应运行；解阻后四字段的置信度为 `0.999`。可证伪条件是 Kaggle 官方 record 被修订或
云端回拉 metadata 与上述值不符；当前三件私有运行的回拉 metadata 均未出现该反证。
