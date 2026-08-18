# GOLDPROBE recursive scope label

状态：**EXPLORATORY**

本标签递归适用于本目录下已有与后续引用的全部 GOLDPROBE artifact，包括两个 run 的
build manifest、kernel source/metadata、cloud output、truth parquet、CSV、JSON、log、
analysis 与汇总报告。为保持历史证据 bytes，不重写旧 artifact；本 sidecar 是其权威
scope 标注。

固定 scope：

```text
C-CONTAMINATED
TRUTH-ACCESSIBLE
ARTIFACT-HOLDOUT-UNPROVEN
ARM-A SOURCE
PRE-BRANCH ONLY
MODEL-PATH-ONLY / DISJOINT-FROM-LB-PATH
```

含义：

- 从全 773 井抽样，没有先应用 dev593 allowlist，不能作 C-confirmatory 证据；
- truth 在预测前对同一解释器/working directory 可访问；
- 外部 pretrained artifact 的训练 roster 不可审计为 clean holdout；
- 源件是 ARM-A control，不是 exact A1；
- 执行停在 branch/DYN 前；
- 测量的是模型实际进入输出的 model path，与 guard 全覆盖的本地 visible-LB path
  不同，不能互相外推。

禁止打开 C 名单追溯污染身份。旧 manifest 中 `c_lockbox_access: none` 只描述当时没有
显式读取名单，不再等价于“未混入 C”。
