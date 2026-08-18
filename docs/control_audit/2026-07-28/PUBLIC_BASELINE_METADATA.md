# 公开底座 metadata 基准表（T2，2026-07-28）

范围：只读取证；未 push、未运行、未提交；未触碰 C-lockbox。数字与在线页面事实标为 `[公开]`，本地文件比较标为 `[自测]`。

## 结论

1. `[公开]` V41 精确页面 `scriptVersionId=337958590` 显示 `Version 41 of 80`，运行时间 `15m 29s`；精确 Input 页为 7 个 Dataset + `AmgedAlfaqih/7-091-public`。
2. `[公开]` V41 精确 notebook 明文 metadata 为 `cpu_only: true`、`kaggle_accelerator_enabled: false`，正文也写明 accelerator explicitly disabled。因此原版 `enable_gpu=false`；A1 的 `enable_gpu=false` **不是偏离**。
3. `[公开]` 精确旧版本 `pull` 返回 `403 Forbidden`；依项目规则复核后 `status=KernelWorkerStatus.COMPLETE`、`output` 端点成功，因此属于旧版本 GetKernel 单端点限制，不是整体访问受阻。CLI `output` 实现忽略 `/version`，下载内容含 `dynq1310`，故未冒充 V41 日志；V41 指纹改从登录态精确 Logs 页提取。
4. `[公开]` 补充取证通过 Kaggle 页面自身官方 `kernelsService.listKernelVersions` 客户端直接取得 V41 记录：`run.id=337958590`、`versionNumber=41`、viewer URL 含同一个 `scriptVersionId=337958590`。记录明确给出 `usedCustomDockerImage=false`，实际运行镜像为 `gcr.io/kaggle-images/python@sha256:dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9`。因此 V41 **不是** `37c64f7d…` BYOD；当前 V80 的 BYOD metadata 不能倒推 V41。
5. `[公开]` V41 的 `pinningType=unpinned`，说明作者没有钉自定义镜像；`dafd4ce…` 是该次 V41 run 的实际 Kaggle 默认镜像。A1 上传 metadata 的 `docker_image=null` 同样请求默认镜像，因此二者在 docker 语义和实际环境上均一致。
6. `[公开]` 精确 V41 Input 页显示的 7 个 Dataset 顺序与 A1 上传 metadata 一致。内部 commit-settings 回包包含相同 7 个 Dataset，但序列化顺序不同；挂载路径均按独立 `mountSlug` 标识，未发现顺序改变运行含义。故记录为“成员与 UI 顺序一致；内部回包顺序差异，无已知语义差异”，不隐去这一结构差别。

## 四字段基准表

| 公开底座 | 精确版本证据 | docker_image | enable_gpu | dataset_sources | kernel_sources |
|---|---|---|---:|---|---|
| prvsiyan V41 | `[公开]` `scriptVersionId=337958590`, Version 41/80；内部版本记录 `run.id=337958590` | `gcr.io/kaggle-images/python@sha256:dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9`；`usedCustomDockerImage=false`, `pinningType=unpinned` | `false` | 7 项，见下 | `AmgedAlfaqih/7-091-public` |
| evgendvorkin V60 | `[公开]` `scriptVersionId=338140271`, Version 60/62 | **精确字段受阻**；仅辅助记录当前 V62 为 `gcr.io/kaggle-private-byod/python@sha256:00377cd1b3d470a605bc5b0ceca79969e369644e9b36802242a1c70e627372f9`，不得回填成 V60 | `true`（页面 `GPU T4 x2`） | 同 7 项，见下 | `[]` |
| leonidzaporozhets V1 | `[公开]` 既有 2026-07-25 官方 pull metadata | `gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461` | `true` | 同 7 项，见下 | `[]` |

7 个 Dataset（V41/V60/leonid 三者一致）：

1. `phongnguyn23021656/koolbox-offline`
2. `nina2025/rogii-03`
3. `pilkwang/rogii-model-package`
4. `thbdh5765/rogii-v10-fresh-artifacts`
5. `fleongg/rogii-claude-models-pub`
6. `needless090/rogii-tabicl-mirror`
7. `ravaghi/wellbore-geology-prediction-artifacts`

## V41 与 A1 四字段 diff

A1 文件：`docs/control_runs/2026-07-27/v41_devisualized_dynq0261_review/kernel_upload_v1/kernel-metadata.json`。

| 字段 | V41 原版 | A1 | 判定 |
|---|---|---|---|
| `docker_image` | 未钉自定义镜像；V41 实际 default=`dafd4ce…`，`usedCustomDockerImage=false` | 字段缺失 / `null`，即请求 Kaggle default；既有云端 default 记录也是 `dafd4ce…` | 一致；`37c64f7d…` BYOD 假说被精确 V41 记录否定 |
| `enable_gpu` | `false` | `false` | 一致 |
| `dataset_sources` | 精确 Input UI 为上述 7 项；内部 commit 回包成员相同但排序不同 | 上述 7 项 | 成员及 UI 顺序一致；内部回包序列化顺序不同，未发现语义差异 |
| `kernel_sources` | `AmgedAlfaqih/7-091-public` | `AmgedAlfaqih/7-091-public` | 一致 |

因此，T2 精确字段判定为：A1 与 V41 在四字段上没有有效偏离。V41 为 CPU、无网、未钉自定义镜像，实际运行在 Kaggle default `dafd4ce…`；A1 的 `docker_image=null` 也是 default。`37c64f7d…` 属于同 notebook 后续 V80 的 BYOD 配置，不能回填给 V41。

这也直接否定“V41 原版与 A1 的 `0.062 ft` 差异由 docker 字段不同造成”。如果两次运行存在指纹差异，根因必须另查，不能再把 V41 当作 BYOD 对照。

## V41 原版指纹

完整定向摘录见 `v41_exact_v41/V41_FINGERPRINT_EXCERPT.log`。5 行 sp45 值：

| w_sp45 | mean_tvt | std_tvt | rmse_vs_sp45 | p95_abs_vs_sp45 |
|---:|---:|---:|---:|---:|
| 0.50 | 11905.284064 | 277.226137 | 2.862188 | 6.201026 |
| 0.52 | 11905.234707 | 277.278599 | 2.747700 | 5.952985 |
| 0.55 | 11905.160672 | 277.357345 | 2.575969 | 5.580923 |
| 0.58 | 11905.086637 | 277.436156 | 2.404238 | 5.208862 |
| 0.60 | 11905.037281 | 277.488732 | 2.289750 | 4.960821 |

另外：Ridge folds=`9.7208 / 10.7276 / 9.1033 / 11.6101 / 10.8230`，Overall=`10.4344`；`lightgbm-1=10.7668`，`catboost-1=10.5750`；selector=`0/3/2`，z_span=`100.020/176.490/144.810`；guard override 三井 RMSE=`0.0101/0.0090/0.0079`，`overridden=3 skipped=0`；model-package gate=`26.701 > 25.000`。

## 证据路径

- `v41_exact_v41/V41_FINGERPRINT_EXCERPT.log`：登录态精确 V41 Logs 页定向摘录。
- `v41_exact_v41/KAGGLE_INTERNAL_VERSION_RECORD.json`：Kaggle 页面官方 `listKernelVersions` 返回的精确 V41 运行/镜像/commit-settings 定向归档。
- `v41_exact_v41/output/`：CLI `output` 端点复核下载；因 CLI 忽略旧版本号、内容含 `dynq1310`，明确不作为 V41 证据。
- `v41_latest_v80_aux/kernel-metadata.json`：同 notebook 当前 V80 metadata；仅证明 V80 已改为 `37c64f7d…` BYOD，**不得**用于 V41。
- `v60_latest_v62_aux/kernel-metadata.json`：同 notebook 当前 V62 metadata，仅用于 V60 docker 辅助证据。
- `../2026-07-25/leonidzaporozhets__new-strategy-score-6-213/kernel-metadata.json`：leonid 官方 metadata。
- `../2026-07-26/v41_prvsiyan/rogii-public-frontier-blend-research-visuals-v41.ipynb`：V41 精确 notebook，含 CPU/accelerator metadata。

## 置信度与证伪条件

- V41 `enable_gpu=false`、7 Dataset、1 kernel source：置信度 `0.999`。精确页面、notebook metadata 与内部版本记录三者一致。
- V41 未用 custom docker 且实际镜像为 default `dafd4ce…`：置信度 `0.999`。可证伪证据：Kaggle 对同一 `run.id=337958590` 返回另一 `usedCustomDockerImage` 或 `runInfo.dockerImageDigest`；当前官方记录明确为 `false` / `dafd4ce…`。
- V60 `enable_gpu=true`、7 Dataset、无 kernel source：置信度 `0.99`。V60 docker 未确认；当前 V62 digest 不能证实 V60。
