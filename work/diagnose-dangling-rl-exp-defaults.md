---
id: diagnose-dangling-rl-exp-defaults
title: tools/diagnose 里指向已退网 rl_exp 的悬空默认值
scope: tools/diagnose
status: open
landing: tools/diagnose/lizard2_support_combinations.py, tools/diagnose/lizard2_round_support_geometry.py, tools/diagnose/lizard2_two_axis_convert.py
next: 执行者先确认这三个脚本是否还有使用需求；有则把默认值改指现役资产或改为必填参数，无则退网；改前先出方案，涉及 CLI 默认值变化。
close_when: 新上下文 grep tools/diagnose 无指向 rl_exp 的默认值或守卫（或已逐项说明保留理由），且对改过的脚本做过 --help 或离线调用确认不再默认指向不存在的路径。
evidence: acceptance/records/2026-12-02-runs-root-and-rl-exp-retirement.md, archive/rl_exp-out-retired-20261202.md
---

## 来源

`runs-root-and-rl-exp-retirement` 关闭时遗留。`rl_exp/` 整体消失后，下列默认值与守卫指向不存在的路径。`lizard2_support_combinations.py` 的两处在退网前就已悬空，后两个脚本是退网后才不可满足。

## 现状（2026-12-02 读源码与 grep 实测）

| 位置 | 内容 | 状态 |
|---|---|---|
| `tools/diagnose/lizard2_support_combinations.py:446` | `--urdf` 默认 `rl_exp/lizard2_round_feet/lizard2_round_feet.urdf` | 悬空，退网前已不存在；该脚本在 `work/lizard2-leg-drive-calibration.md:69` 记为草稿，未接线、未运行 |
| 同文件 `:452` | `--recipe` 默认 `rl_exp/versions/lizard2/main/v7/main_params.yaml` | 悬空，旧配方体系已退网 |
| `tools/diagnose/lizard2_round_support_geometry.py:34,35` | `DEFAULT_URDF`、`DEFAULT_OUT` 指 `rl_exp/out/...` | 路径已归档进 zip；`lizard2_leg_drive_baseline.py` 以正式资产路径调用 `support.run`，不依赖这两个默认值（退网前 grep 所得，本轮未重核） |
| `tools/diagnose/lizard2_two_axis_convert.py:19,20` | 仓内候选 URDF 必须在 `rl_exp/out/<item>` 下，否则 `parser.error` | 守卫不可满足，仓内路径不可用，只能用 `%TEMP%`；README 已写明 |

## 限制

- 本文没有验证这三个脚本现在是否还能运行，也没有核对现役资产的 URDF 实际路径，改默认值前先定位 `robots/lizard2/round_feet/assets` 下的文件。
- `lizard2_two_axis_convert.py` 被 `lizard2_round_feet_usd.py:341` 的绑定列表和 README 引用，退网前先 grep 消费者，局部无命中不能证明可删。
- 不要为救默认值而把 `rl_exp/out` 目录重建回来；恢复路径是解压 zip，见介绍文档。

## 关闭条件

见 `close_when`。若判定这些脚本不再需要，退网并在验收记录里写明恢复来源（git 历史）。
