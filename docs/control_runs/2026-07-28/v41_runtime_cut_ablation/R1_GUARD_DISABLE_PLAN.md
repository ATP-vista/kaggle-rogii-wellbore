# R1 guard / lookup 关闭方案（动手前只读定位）

日期：2026-07-28

目标：让公开 3 井走与隐藏井相同的真实模型路径，同时保留全部 `_rt_` 计时插桩。

只读定位发现必须同时关闭三条同井泄漏路径：

1. 配置层 `RUN_GUARDED_OVERLAP_OVERRIDE`：控制末端 `guarded_overlap_override`，并通过
   `ROGII_GOLD_CONTACT_OVERRIDE` 控制 gold profile 后的 contact reapply。
2. selector 主循环中的 `if wid in train_wells`：会加载同名 train 井、覆盖 `TVT_input`，
   并直接用 `tvt_from_contacts` 生成 `sub_2`。
3. gold candidate pool 的 `_gold_contact_candidate`：即使末端 contact override 关闭，
   仍会把同名 train 井产生的 `contact_md_lookup*` 放入候选池。

【我们的改动】：R1 notebook 将上述三条同时 fail-closed；不改模型参数、不改三大循环，
并把运行时报告从旧 `T_200` 改为 `T_292`。metadata 固定为 A1 实际镜像、GPU off、
7 datasets 与 `AmgedAlfaqih/7-091-public`。

验收证据：日志不得出现 `Physical model OK`、`override OK` 或 gold contact lookup 被选中；
`submission.csv` 必须在写死 SHA 断言前落盘，并产出 `runtime_extrapolation.json`。

