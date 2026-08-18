# A1 V41 去可视化版验收

标签：**【我们的改动】**  
状态：本地已构建、待用户审阅；未 push、未运行、未提交。

## 变更边界

原始 V41 notebook SHA：
`f7008bdbc77e7dd5e55967fe3c4a72ac70a49e6c8b7de2787b682475a08672af`。

删除6个 raw cell：29、30、33、39、51、55。它们分别是绘图函数、绘图调用、默认关闭的
DYN 后逐井 full-stack 报告和14,989字符 visual appendix。DYNQ0261、最终 audit、artifact
fail-closed 与轻量 summary 的 source SHA 均保持原样。

派生 notebook SHA：
`b35245ed78b5b277a4859937e845c7dfd4678e1f188d88c6ec1c4f1898a69dcd`。

完整 source diff：`v41_devisualized_source.diff`，SHA：
`334544813560662ab4380090321070d8205950a4e6523b0ad4d21fd88a558ab9`。

## 3井 submission 字节验收

原始私有3井运行在 visual appendix **之前**的 final audit 已记录：
`submission.csv` SHA-256=
`3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01`。

原始 visual appendix 的 manifest 又记录其前后 SHA 均为同一值。派生版没有修改任何写入
`submission.csv` 的 cell，只删除不写 submission 的纯视觉/报告 cell；因此按 exact-source
同一性与原始 pre/post-visual SHA，3井字节结果被静态证明为同一 SHA。

由于“建好等审”的边界，本次没有 push/私有重跑。若用户要求云端再执行，必须先加入全部
逐井循环计时并报告 `F`、`c`、`F+200c`；在运行前不把 runtime gate 标为通过。

## 运行时门槛

本次未私有运行：`F=NA`、`c=NA`、`F+200c=NA`，所以当前只具备审阅资格，**不具备提交
资格**。任何后续私有运行都必须先按 `AGENTS.md` §9 完成逐井分项计时和2倍安全余量门槛。
