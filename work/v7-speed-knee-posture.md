---
id: v7-speed-knee-posture
title: v7 随速度增大后腿膝屈曲加深与关节贴限位核查
scope: tools/diagnose, evaluation, experiments/lizard2
status: open
landing: tools/diagnose/lizard2_shank_use_probe.py（现有探针，未改动）；是否把关节统计放进 eval 待定
next: 先核实训练命令速度范围；再用探针按支撑相/摆动相拆分膝角与 PD 力矩估计；之后再决定是否动奖励、限位或 clip。
close_when: 速度范围已核实；支撑相与摆动相的膝角、贴限位占比和力矩估计已取得并写入 acceptance/records；对「该体态对蜥蜴是否合理」有带证据的判定或明确标为无法判定；用户确认后续动作。有缺口不关闭。
evidence: acceptance/records/2026-11-04-lizard2-shank-tilt-reach.md, acceptance/records/2026-09-29-varanid-joint-range-of-motion-evidence.md, acceptance/records/2026-11-04-lizard2-leg-drive-baseline.md
---

## 问题

用户看 eval 录像和指标：速度越高，后腿大腿与小腿的夹角越小。要回答三件事：

1. 这对蜥蜴是不是合理体态。
2. 高速时膝是否顶到限位。
3. 垂直于地面是否更省力，以及这对策略意味着什么。

## 对象

- Run：`runs/2026-12-01_17-40-45_71ba4831/model_5999.pt`，`Lizard2-Flat-Play-v7`，nominal。
- 限位：后腿膝 URDF ±1.2 rad，`soft_joint_pos_limit_factor=0.95`，软限位约 1.14 rad；swing/abduct ±0.6，twist ±0.5236，前肘 ±1.0。

## 已测读数（2026-12-04，临时探针，输出已从 %TEMP% 清理，未留存）

口径：单 checkpoint，4 环境，seed 123，500 步（10 s），恒速命令，`resets=0`，`--landing_samples` 逐物理子步关节角。没核对机器人实际速度是否达到命令值。

后腿 rl 膝：

| 命令速度 m/s | 膝角 均值 / p95 / 最大 rad | 大腿-小腿内夹角 p5 / p50 / p95 | 超软限位占比 |
|---|---|---|---|
| 0.5 | 0.29 / 0.41 / 0.48 | 95.8° / 83.5° / 76.2° | 0% |
| 1.0 | 0.34 / 0.52 / 0.54 | 89.6° / 80.4° / 70.1° | 0% |
| 1.5 | 0.47 / 0.69 / 0.74 | 84.4° / 72.3° / 60.1° | 0% |
| 3.0 | 0.77 / 1.10 / 1.12 | 73.8° / 57.6° / 36.7° | 0% |

- 夹角由 URDF 轴和原点按平面链近似算出，忽略髋三轴姿态，只作趋势。膝角 1.2 rad 对应约 31.1°。
- rr 膝趋势一致：3 m/s 最大 1.056 rad，夹角 p95 约 41.9°。
- 夹角随速度单调变小，是膝屈曲加深造成的，不是被限位挡住。3 m/s 的 p95 与最大值已逼近软限位，更高速度未测。

贴限位的关节（超软限位占比）：

- 后腿 `hip_swing`：0.5 m/s 约 96%，1.0 m/s 约 41–55%，1.5 m/s 约 27–39%，3.0 m/s 约 20–32%。
- `lf_shoulder_swing`：约 58%（0.5–1.5 m/s），3.0 m/s 升到 79.5%。
- 3.0 m/s 另有 `rl/rr_hip_twist` 约 5–10%、`rf_shoulder_twist` 约 10%。
- 前肢肘均值从 0.5 m/s 的 -0.79 变为 3.0 m/s 的 +0.21，符号翻转。
- swing 的 action clip 与 URDF 限位同为 0.6，分不清是限位挡住还是目标被 clip 截断。2026-11-04 记录里放宽 clip 到 1.2 的探测显示位置仍贴近 0.6。

## 现状与缺口

- `eval.json` 没有关节角、关节力矩。`evaluation/eval.py` 的 `_snapshot` 每步只存线速度、角速度、倾角、根位置、`energy`、`clearance`；`joint_pos` 只在 `metrics.step_energy` 里估能耗后丢弃。`energy_per_m_j` 只有全局一个值，没按速度段拆分。
- v7 奖励 6 项：`track_ang_vel_z_exp`、`lin_vel_z_l2`、`dof_torques_l2`（权重 -1e-5）、`action_rate_l2`、`track_lin_vel_xy_miki`、`belly_contact_force`。没有关节限位惩罚，没有默认姿态正则，几乎没有省力压力。姿态由速度跟踪奖励主导。
- 生物依据：仓库无巨蜥膝角或被动 ROM 数据，见 `acceptance/records/2026-09-29-varanid-joint-range-of-motion-evidence.md`。只有活体使用范围的文献，不能当限位。是否「像蜥蜴」不能用现有证据判定。
- 物理判断（未实测）：静态站立时腿越垂直，地面反力线离关节越近，力臂越短，关节力矩越小。按单腿承重约 176 N、小腿长 0.38 m、倾斜 45° 粗算，膝力矩约 47 N·m，上限 220 N·m 够用。跑动需要水平反力和屈曲缓冲，腿不能一直垂直；蜥蜴外展体态也不能照搬直立省力结论。
- 未核定：我之前说「训练命令最高 3 m/s」没有核实；eval 协议最高只到 1.5 m/s，3 m/s 可能是分布外读数。
- 未区分支撑相与摆动相。膝在支撑相是否伸直、摆动相是否屈曲，现有数据回答不了。
- 没直接测接触，也没测实际 PD 力矩，只有 `step_energy` 的估算口径。

## 下一步

1. 读 `experiments/lizard2/flat_v7.py` 的命令速度范围，确认 3 m/s 是否在训练分布内。
2. 在 `tools/diagnose/` 扩展探针：按足端高度 < 0.10 m 的站立相代理拆分膝角、各腿 PD 力矩估计和贴限位占比，速度取 0.5、1.0、1.5、3.0，必要时补 2.0。同 checkpoint、seed、环境数；一次性数据放 `%TEMP%`，要留证据的写进 `acceptance/records/`。
3. 依据结果再选：不动；加默认姿态或关节限位正则；放宽后腿 swing 限位并重训。任何奖励、限位、clip、资产改动都须先经用户确认，不从单个 checkpoint 的读数直接归因。
4. 是否把分速度段能耗或关节统计放进 eval：这会改 `eval.json` 和协议，属于大改动，要另开方案。当前只在探针里做，不阻塞训练。

## 边界

- 本项不改 eval、奖励、机体或训练配置，也不批准重训。
- 结论只对上述 checkpoint 和口径成立。
