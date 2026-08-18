# Arnav control OOF 私有 Kaggle 运行结果

日期：2026-07-25  
Kernel：`jinzhouli/rogii-control-oof-arnav-private` v1  
状态：私有、关网、未公开、未提交比赛；运行状态 `COMPLETE`

## 1. 下载产物

| 文件 | 大小 | SHA-256 |
|---|---:|---|
| `control_oof_arnav.parquet` | 25 MiB | `0ca87e079e7cd40385f40a1d384bc6297e20f685def770328b9c5a75231fb747` |
| `control_oof_arnav_scores.json` | 1.5 KiB | `7a430138d8dd04c0597170615f036ef3e815aba90b885457077e74cf06d61c4e` |

第三方 `joblib` pickle 只在 Kaggle kernel 中由原 notebook 加载；本机没有
`joblib.load` / `torch.load` 任何第三方 pickle。原 notebook 的计算逻辑未改，
只在 `apply_pp` 后增加了 Parquet/JSON dump。

## 2. 用户指定的 `base + d` OOF

以下 773 井汇总来自 Kaggle 侧 dump；本机未扫描 C-lockbox 行的性能。

- `[自测]` 行数：3,783,989
- `[自测]` 井数：773
- `[自测]` `ytrue` NaN：0
- `[自测]` `control_tvt` NaN：0
- `[自测]` float32 Parquet 重算 pooled RMSE：**10.3722395665**
- `[自测]` notebook 原始 float64 `overall_scores["ridge (pp)"]`：
  **10.3722526803**
- `[公开]` Kaggle 页面实际分：**6.504**

原始 Ridge 五折分数确实是独立计算的：

| fold | Ridge RMSE |
|---:|---:|
| 0 | 9.4972796196 |
| 1 | 10.8117867710 |
| 2 | 9.3836205240 |
| 3 | 11.4277221366 |
| 4 | 10.8220355490 |

但 postprocess 后的 `ridge (pp)` **没有真实五折分数**。源码直接执行：

```python
fold_scores["ridge (pp)"] = [ridge_score] * CFG.n_splits
```

所以 JSON 中五个 `10.3722526803` 只是 pooled 分数的五次复制，不能描述成
五个独立 fold。

## 3. 为什么与 6.504 不自洽

置信度：**高**。

`base + d` 是 notebook 前段的 Ridge/PF postprocess 分支，不是最终公开
`submission.csv` 的全栈 OOF。其后源码仍执行：

1. physical/PF selector 与 SP45 projection；
2. learned trajectory；
3. SP45/learned blend；
4. visible-prefix/contact override；
5. model-package correction；
6. PF seed-branch hedge。

因此，本次严格按指定行得到的文件应命名为 **Arnav Ridge(PP) OOF
diagnostic proxy**，不能冒充最终 6.504 stack 的 control OOF。

能推翻这一判断的证据：提供一个按训练井完整重放上述最终六层、严格按井
OOF、逐行带真值的产物，并证明它与这里的 `base + d` 逐行一致，或其
OOF 指标能独立解释页面 6.504。

## 4. C-lockbox 隔离

本机使用 Arrow predicate pushdown 在生成 pandas 性能帧之前排除 180 口
C-lockbox 井。开发集产物：

- `[自测]` 593 井、2,872,073 行；
- `[自测]` pooled RMSE：**10.0597722052**；
- `[自测]` 0 重复 `(well,row_id)`，0 NaN；
- C-lockbox 本机性能数字：**未计算**。

`control_oof_arnav_dev593.parquet` SHA-256：
`a059091e0a33dba4ea9482d401c8f1ec20ba9f255f206bf1a1b544b690460dde`。

## 5. Track B 对齐诊断

固定参数的 bounded noncausal global-U aligner 在全部 593 开发井：

- `[自测]` pooled RMSE：**10.9106605336**
- `[自测]` carry：**15.5787264267**
- `[自测]` bootstrap 改善 95% CI：**[3.2041, 6.2006] ft**
- `[自测]` top-10% wells SSE 占比：**66.43%**
- `[自测]` catastrophic wells（RMSE ≥20 ft）：global-U **37**，
  carry **82**
- `[自测]` 0 fallback，0 失败；366.17 s；峰值约 506.9 MiB
- `[自测][代理]` 与 Arnav `base+d` 误差相关：
  **ρ = 0.2888662041**
- `[自测][代理]` 两者 5 折 cross-fitted 标量 blend：
  **8.4322514299**，相对较优单模型增益 **1.6275207753 ft**
- `[公开][代理]` 与 2026-05-11 thbdh 八列机械均值的误差相关：
  **ρ = 0.2177608027**

结论：当前 Track B **不作为单模型晋级**；小样本优势没有在 593 井绝对分
上保持，长尾仍强。低相关和 cross-fitted blend 增益值得保留为后续组合
假设，但由于最终 6.504 stack OOF 不存在，正式 control ρ 仍是 `NA`，
C-lockbox 保持 `SEALED / ready_to_open=false`。

互补性判断置信度：**中等**。能推翻它的证据：拿到最终 6.504 stack 的
严格 OOF 后出现 `ρ>0.85`，或 matched cross-fitted blend 增益降到
0.10–0.15 ft 噪声区间。
