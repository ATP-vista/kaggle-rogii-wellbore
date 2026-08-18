# Round 9 S1 / S2 probe shells

这两个载体按 `docs/HANDOFF_codex_round9_2026-07-31.md` §3 构建，当前只作本地静态/
可见样例验证：

- `s1_md_ramp/`：每井隐藏段 MD 归一化 ramp，全局去均值后单位 RMS；
- `s2_bend_shrink/`：已知前缀末 `K=min(200,n_known)` 行的直线外推残差，依次对常数
  与 S1 做 Gram–Schmidt 后单位 RMS。

共同边界：

- exact-BYOD 原 58 个 cell 逐 cell 不变，只在末尾追加一个 fail-closed cell；
- metadata 的 `docker_image / enable_gpu / dataset_sources / kernel_sources` 四字段逐项保真；
- 只读 test 的 `MD / TVT_input`，不读任何 `TVT` 真值；
- `c=1.0`，全部提交行作为归一化总体；
- `pushed:false`、`submitted:false`。

每个目录的 `build-manifest.json` 是权威构建记录；没有本文件或本地 smoke test 自动授予的
push / submit 权限。
