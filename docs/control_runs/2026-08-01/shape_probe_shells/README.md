# Round 10 shape-probe carriers

日期：2026-08-01 UTC

本目录保存挂在冻结 `a=-0.55` 基座上的两个形状探测载体。两者均以
`jinzhouli/rogii-arnav-control-byod-pin-20260728a` V1 为底座，保留原 58 个 cells，
只追加一个向量化事后处理 cell；`docker_image / enable_gpu / dataset_sources /
kernel_sources` 四项 metadata 与底座一致。

## S1：MD ramp

- `[自测]` 参数：`a=-0.55`、`c=+1.0`；先施加 `a`，再施加 `c*u_S1`。
- `[自测]` `u_S1` 在 kernel 内对全部提交行全局去均值、归一到单位 RMS。
- `[自测]` 可见样例 `14,151/14,151` 行通过 row/order、finite、center、RMS、
  all-row application、`allclose(out-base, -0.55+u, rtol=0, atol=1e-12)` 和
  `<120s` fail-closed 门槛。
- 3 个独立私有 V1 使用完全相同的 notebook bytes，但各有独立 ref/run 与
  `scriptVersionId`；draw 2/3 的本地载体位于 `independent_draw_2/3/`。
- 私有 Kaggle refs：`jinzhouli/rogii-round10-s1-neg055-probe-20260801`、
  `jinzhouli/rogii-round10-s1-neg055-draw-2-20260801`、
  `jinzhouli/rogii-round10-s1-neg055-draw-3-20260801`。
- 云端审计与提交记录见同日 ledger；分数读取明确延期。

## S2：bend shrink

- `[自测]` 参数：`a=-0.55`、`c=+1.0`；同样先施加 `a`，再施加 `c*u_S2`。
- `[自测]` `u_S2` 在全部提交行上去均值、单位 RMS，并对常数方向与 S1 正交。
- `[自测]` 可见样例 `14,151/14,151` 行通过全部冻结门槛。
- **状态冻结：`pushed:false / submitted:false`。** 本轮只构建，不推送、不提交。

置信度：本地可见样例结构与数值门槛 `>0.999`；S1 云端与竞赛受理以同日 audit/ledger
为准。任何原 58 个 cell 漂移、四项 metadata 不等、全行断言失败、S2 被平台创建版本，
或今日 score 字段被提前填入，均可证伪相应结论。
