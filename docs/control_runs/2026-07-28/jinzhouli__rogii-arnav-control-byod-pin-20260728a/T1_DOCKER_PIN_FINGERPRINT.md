# T1 docker 钉版指纹测试（零提交）

时间：2026-07-27 16:34 UTC（北京时间 2026-07-28）。

## 运行与保真证据

- private slug：`jinzhouli/rogii-arnav-control-byod-pin-20260728a`
- 自然终态：`KernelWorkerStatus.COMPLETE`
- notebook SHA-256：`d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90`，与 arnav 归档逐字节相同（45 code cells）
- 云端终态后拉回的实际 `docker_image`：`gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461`
- 云端拉回同时确认：`enable_gpu=true`、`enable_internet=false`、8 个 datasets（含 `yuki16/rogii-model-package`）、`kernel_sources=[]`、`machine_shape=NvidiaTeslaT4`
- 未改 notebook 源码；未提交竞赛；未触碰 C-lockbox。

## `[自测]` 5 行 pre-guard sp45 指纹

| w_sp45 | mean_tvt | std_tvt | rmse_vs_sp45 | p95_abs_vs_sp45 |
|---:|---:|---:|---:|---:|
| 0.50 | 11905.141882 | 277.512356 | 2.691828 | 5.542586 |
| 0.52 | 11905.092280 | 277.557639 | 2.584155 | 5.320883 |
| 0.55 | 11905.017877 | 277.625613 | 2.422645 | 4.988327 |
| 0.58 | 11904.943474 | 277.693643 | 2.261136 | 4.655772 |
| 0.60 | 11904.893872 | 277.739029 | 2.153463 | 4.434069 |

与 arnav 原版相比，5 行均未逐位命中；w0.60 的 `rmse_vs_sp45` 比 arnav 高 `0.069045`。与旧 default control 相比，数值确实改变；w0.60 的 `rmse_vs_sp45` 从 `2.445964` 降至 `2.153463`（变化 `-0.292501`）。

## 应保持不变的指纹

- `Loaded lightgbm-1 ... 10.7668`：相同
- `Loaded catboost-1 ... 10.5750`：相同
- Ridge folds：`9.4973 / 10.8118 / 9.3836 / 11.4277 / 10.8220`：相同
- Ridge Overall：`10.4197`（Mean `10.3885 ± 0.8064`）：相同
- selector code `0/3/2`，z_span `100.020 / 176.490 / 144.810`：相同
- guard override RMSE `0.0101 / 0.0090 / 0.0079`，`overridden=3 skipped=0`：相同
- model package gate `26.701 > 25.000`：相同

运行时间行有轻微差异，不属于数值指纹。

## 预注册判定

**偏移未命中**：docker 明显相关，但仍有残留变量；docker 单因素不足以复现 arnav 原版。按 handoff 预注册规则，T3 不执行，不提交，等待用户指示后再定位残留变量。

T2 随后取得 V41 精确版本记录：V41 为未钉版 default `dafd4ce...40b9`，且 A1 四字段与 V41 全部一致。因此本次“改为 BYOD 后数值改变”只能证明镜像会影响 PF/sp45 路径，**不能**解释 V41 与 A1 的 `0.062`；原先“V41/A1 的 0.062 来自 docker 差异”已被精确 metadata 证伪。把 A1 钉到本次 BYOD digest 会偏离 V41 原版。

置信度：`0.99`（对“5 行未命中、T3 不触发”）。能推翻本判断的证据：同一已确认云端 metadata 和同一 notebook SHA 的自然运行，5 行全部逐位复现 arnav 基准，并证明本次日志或云端字段并非对应这个版本。

## 证据路径

- 云端终态 metadata：`cloud_source_postrun_v1/kernel-metadata.json`
- 云端终态源码：`cloud_source_postrun_v1/rogii-arnav-control-byod-pin-20260728a.ipynb`
- JSON-stream 日志：`kaggle_output_v1/rogii-arnav-control-byod-pin-20260728a.log`
