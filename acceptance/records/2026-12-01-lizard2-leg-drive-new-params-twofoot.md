# lizard2 腿部驱动参数更新与两足验证

- **日期**：2026-12-01
- **事项**：`work/lizard2-leg-drive-calibration.md`
- **工具入口**：`tools/diagnose/lizard2_shank_use_probe.py --drive_probe two_foot`
- **结果**：`rl_exp/out/lizard2_two_foot_20261201_01/twofoot_newparams/result.json`
- **checkpoint**：`E:\IsaacLab\logs\rsl_rl\lizard2_v7\2026-11-03_17-07-29\model_5999.pt`（sha256: ab6b30ad775b036b829bf28e13c284cc03735921cd4f81b8cae60d66d0f46aef）

---

## 参数变更

变更文件：`robots/lizard2/round_feet/robot.py`

| 轴类 | 参数 | 旧值 | 新值 | 依据 |
|---|---|---|---|---|
| swing ×4 | Kp | 39.5 / 42.4 | 244.0 | Kp×clip=146 N·m > 受载需求 32.8 N·m；饱和阈值 220/244=0.90>clip 0.6 |
| swing ×4 | Kd | 12.6 / 13.5 | 22.0 | ζ=0.7，Kd×10=220≤cap |
| abduct ×4 | Kp | 683–708 | 350.0 | 饱和阈值 220/350=0.629>clip 0.6；PD 全程线性 |
| abduct ×4 | Kd | 60.5–63.2 | 43.77 / 43.77 | ζ=1，2·√(350×1.368)≈43.77 |
| 全腿 16 轴 | effort_limit_sim | 180 N·m | 220 N·m | abduct 受载 162–169 N·m 接近旧上限；新值留余量 |

旧 `effort_limit_sim` 逐关节覆盖结构已合并为统一默认值 220 N·m。

工具变更：`tools/diagnose/lizard2_shank_use_probe.py`
- `two_foot_probe` 从 4 env 对比结构（v7 vs candidate×2）改为 2 env，直接使用 robot.py 配方值，无倍率覆盖
- 删除 `--two_foot_candidate`、`--two_foot_abduct_scale` CLI 参数
- `tools/diagnose/lizard2_support_combinations.py:338` 饱和率分母从 180 同步为 220

---

## 两足验证结果

工况：对角两足支撑（lf+rr / rf+rl），CoM trim 到支撑连线，0.9 s 窗口（settle 0.6 s + hold 0.3 s）。

| 指标 | lf+rr | rf+rl | 旧 v7 对比 |
|---|---|---|---|
| fall_time_s | null（未倒） | null（未倒） | ~1.74 s |
| abduct 峰值 % | 55–69% | 55–69% | 90–94% |
| abduct 饱和占比 | 0.0 | 0.0 | 非零 |
| swing 峰值 N·m | 27–35 | 32–34 | 饱和（超 clip） |
| swing 饱和占比 | 0.0 | 0.0 | 非零 |
| 腹部接触力 N | 0.0 | 0.0 | 非零 |
| 倾角峰值 deg | 4.88 | 5.15 | — |
| support_pair_loaded_fraction | 0.886 | 0.901 | — |

逐轴峰值（支撑侧）：

| 关节 | 峰值 N·m | % cap |
|---|---|---|
| lf_shoulder_swing | 27.4 | 12.5% |
| lf_shoulder_abduct | 121.8 | 55.4% |
| lf_elbow | 61.7 | 28.0% |
| rr_hip_swing | 34.9 | 15.9% |
| rr_hip_abduct | 151.6 | 68.9% |
| rr_knee | 59.6 | 27.1% |
| rf_shoulder_swing | 33.4 | 15.2% |
| rf_shoulder_abduct | 121.8 | 55.4% |
| rf_elbow | 61.5 | 28.0% |
| rl_hip_swing | 31.8 | 14.5% |
| rl_hip_abduct | 152.2 | 69.2% |
| rl_knee | 54.0 | 24.5% |

---

## 结论与限制

- 三项修改（swing Kp/Kd、abduct Kp/Kd、effort_limit 220）联合有效：两足窗口内全程无倒地、无饱和、无腹部接触。
- abduct 仍是两足支撑主力轴，峰值 55–69% cap，余量充足。
- swing 从驱不动（旧 Kp×clip=23.7 N·m < 受载 32.8 N·m）变为有效输出（峰值 27–35 N·m）。
- trim 为中性平衡，非稳定：drift 仍存在（lateral_drift 0.047–0.059 m），开环滚转发散机制未解决，属策略层问题，不在本项范围。
- 力矩为 PD 估算（`Kp×e − Kd×dq`），非 solver 实测；饱和判定以估算对比 effort_limit，不是 PhysX 读回。
- 本轮 checkpoint 为旧 v7，新参数需重训后才能评估步态收益。

---

## 待做

1. 写入训练配方事项，以新参数重训
2. twist/elbow/knee 候选仍为 v7 默认，悬空矩阵未重跑（旧矩阵基于旧 Kp）——标未判
3. 两足稳定性（开环滚转发散）交策略/奖励事项
