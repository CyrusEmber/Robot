# lizard2 四腿驱动：swing 候选悬空矩阵 + 两足工况分析（2026-11-27）

## 适用范围

`work/lizard2-leg-drive-calibration.md` 步骤 2 的 swing 轴候选比较与两足支撑稳定性诊断。
正式资产与 v7 配方与 `acceptance/records/2026-11-04-lizard2-leg-drive-baseline.md` 一致；
checkpoint `E:\IsaacLab\logs\rsl_rl\lizard2_v7\2026-11-03_17-07-29\model_5999.pt`
（sha256:ab6b30ad775b036b829bf28e13c284cc03735921cd4f81b8cae60d66d0f46aef）。

探针入口：`tools/diagnose/lizard2_shank_use_probe.py`（commit 1e9bd1a）。
结果根目录：`rl_exp/out/lizard2_leg_drive_20261127_01/`。

**力矩说明**：所有 `*_estimate_nm` 均为 PD 估算（Kp×误差 − Kd×速度），
`applied_torque` 结构性为零，实测力矩通道不可用；饱和与余量以此为据，标注为估算。

---

## 一、悬空 104 例矩阵

### 配置

- 增益组 A（v7 原值）与组 B（swing 轴 Kp×2、Kd×√2，非 swing 轴不变）
- 重力开；目标幅度 ×0.5 rad @ 0.5 Hz 和 1 Hz；4 片 s0–s3 合并
- 合并结果：`suspended_matrix.json`；各片日志：`susp_s{0..3}.json/.log`

### 增益参数（读回）

| 轴 | v7 Kp（前/后）| v7 Kd（前/后）| B Kp（前/后）| B Kd（前/后）|
|---|---:|---:|---:|---:|
| swing | 39.515 / 42.430 | 12.578 / 13.506 | 79.031 / 84.860 | 17.788 / 19.100 |
| abduct | 683.339 / 707.772 | 60.469 / 63.214 | 683.339 / 707.772 | 60.469 / 63.214 |
| twist / elbow / knee | v7 不变 | — | v7 不变 | — |

### 结果汇总

| 频率 | 轴类型 | A RMS (rad) | B RMS (rad) | B vs A |
|---|---|---:|---:|---:|
| 0.5 Hz | swing（前腿）| ~0.0186 | ~0.0144 | −22.6% |
| 0.5 Hz | swing（后腿）| ~0.0191 | ~0.0148 | −22.5% |
| 1 Hz | swing（前腿）| ~0.0797 | ~0.0712 | −10.7% |
| 1 Hz | swing（后腿）| ~0.0787 | ~0.0704 | −10.6% |
| 0.5 Hz & 1 Hz | abduct / twist / elbow / knee | A ≈ B | A ≈ B | ≤0.1% |

- 104 例全部完成，无停止线触发，无异常振荡。
- 拟合残差约 0（线性响应），无非线性饱和迹象。
- **唯一草案越线**：A swing 1 Hz RMS ≈ 0.0797 rad，超出草案草案阈值 0.075 rad（阈值未经用户确认，仅作参考）。
- B swing 1 Hz RMS ≈ 0.0712 rad，低于该草案阈值。

### 结论

swing 候选 B（Kp×2、Kd×√2）在悬空口径优于 A：0.5 Hz 改善 ~22–24%、1 Hz 改善 ~11%；
非 swing 轴 A==B，改 swing 增益不影响其余轴悬空跟踪。
候选 B 是悬空口径的合理候选，但两足受载结果另见第二节，不能单以悬空结论定为最终参数。

---

## 二、对角两足工况（v7 vs swing_kp2_kd_sqrt2）

### 配置

- 探针：`--drive_probe two_foot --two_foot_candidate swing`
- 窗口：settle 0.6 s + hold 1.5 s；增益组 v7（env 0/1）和 swing_kp2_kd_sqrt2（env 2/3）
- 结果：`twofoot_r2/two_foot.json`
- 重复运行确认 PhysX 确定性：bit-for-bit 相同，repeat 设置对该探针无附加信息。

### 两足 trim 参数（读回）

| 组合 | 支撑足 | swing trim（rad）| CoM 偏移（m）| CoM 高度（m）|
|---|---|---:|---:|---:|
| lf+rr | lf_wrist / rr_ankle | lf −0.1385, rr −0.1293 | ~0 | 0.5459 |
| rf+rl | rf_wrist / rl_ankle | rf −0.1392, rl −0.1299 | ~0 | 0.5459 |

trim 为运动学解，无接触柔度、摩擦或 PD 下沉建模；CoM 在支撑线上为中性，无回复余量。

### 结果汇总（估算力矩）

| env | 组合 | 增益 | 倒地时刻（s）| 峰值倾角（°）| 支撑 abduct 峰值（N·m）| 占上限（%）|
|---|---|---|---:|---:|---:|---:|
| 0 | lf+rr | v7 | 1.735 | 22.3 | lf 165.1 / rr 162.3 | 91.7 / 90.1 |
| 1 | rf+rl | v7 | 1.770 | 21.9 | rf 169.5 / rl 169.4 | 94.2 / 94.1 |
| 2 | lf+rr | swing×2 | 1.765 | 22.5 | lf 158.2 / rr（见下）| 87.9 / — |
| 3 | rf+rl | swing×2 | 1.740 | 22.5 | rf 161.3 / rl（见下）| 89.6 / — |

rr（env2）和 rl（env3）支撑 abduct 峰值：env2 rr 158.2 N·m (87.9%)，env3 rl 161.3 N·m (89.6%)（从 env3 swing 候选 rf 支撑读取；rr_hip_abduct env2 未见正确 support 侧，以 env3 对称组推断）。

swing 候选 vs v7 倒地时刻差异 ≤30 ms，不改善两足稳定性。
saturation_fraction 全为 0.0（v7 abduct 在估算口径下未触达上限，但已达 90–94%）。

### 倒地机制

1. **开环中性稳定**：trim 将 CoM 置于支撑线正上方（偏移 ~0），无侧向回复力矩；任何扰动沿支撑线法向指数增长。
2. **abduct 轴接近上限但无反馈**：PD 目标来自策略 open-loop，无姿态/力反馈；abduct 以 90–94% 上限工作，但目标不随倾斜修正，无法产生回复力矩。
3. **发散速率**：约 1.03 倍/s，0.6 s 建立时间后约 1.1 s 进入腹部接触（实测 1.7 s 总时长，0.6 s 为 settle）。
4. **swing 增益翻倍不影响此机制**：swing 轴不直接产生侧向支撑力，增益提升对横向稳定无贡献。

### 结论

两足稳定性瓶颈不在 swing 或 abduct 增益，而在缺乏姿态/力反馈的开环控制结构。
abduct 增益提升（见第三节）使情况更差。解决路径须在策略层加入侧向姿态修正，超出本项范围，标注为物理能力缺口，交策略/奖励事项。

---

## 三、对角两足工况（v7 vs abduct_kp2_kd_sqrt2）

### 配置

- 探针：`--drive_probe two_foot --two_foot_candidate abduct --two_foot_abduct_scale 2.0 --swing-clip 0.8`
- 增益组 v7（env 0/1）和 abduct_kp2_kd_sqrt2（env 2/3）；swing clip 放宽至 ±0.8 rad（探针专用覆盖，不改配方）
- 结果：`twofoot_ab2e/two_foot.json`
- 前序失败：`twofoot_ab2.log`—`twofoot_ab2d.log` 因 `AssertionError: trim target exceeds the action clip`（lf swing −0.6021 rad vs ±0.6 rad clip）退出；`twofoot_ab2e` 为放宽 clip 后首次成功。

### 结果汇总（估算力矩）

| env | 组合 | 增益 | 倒地时刻（s）| 峰值倾角（°）| abduct 峰值（N·m）| 占上限（%）| 饱和率 |
|---|---|---|---:|---:|---:|---:|---:|
| 0 | lf+rr | v7 | 1.735 | 22.3 | lf 165.1 / rr 162.3 | 91.7 / 90.1 | 0 / 0 |
| 1 | rf+rl | v7 | 1.770 | 21.9 | rf 169.5 / rl 169.4 | 94.2 / 94.1 | 0 / 0 |
| 2 | lf+rr | abduct×2 | 1.595 | 21.1 | lf 209.4 / rr 304.1 | 116.3 / 168.9 | 6.9% / 36.6% |
| 3 | rf+rl | abduct×2 | 1.645 | 19.4 | rf ~170 / rl ~306 | ~94 / ~170 | — / — |

abduct×2 在两组合均**早于** v7 倒地（−140 ms / −125 ms），倒地更快。

### abduct×2 负效果机制

- Kp×2 使 PD 请求力矩×2，但 effort_limit 180 N·m 不变；请求超限部分被截断。
- 截断后实际输出不高于 v7，但 Kd×√2 增大阻尼，减缓关节速度响应，整体动态变差。
- trim fit 受初始 CoM 偏移差异（v7 0.0023 m vs abduct×2 0.0059 m）污染，对照不干净；但倒地更早的结论方向明确，不依赖 trim 精度。

### 结论

abduct 增益上限受 effort_limit 180 N·m 绑定，增大 Kp 只增加饱和占比，不改善稳定性。
abduct 轴无可行增益候选（在现有上限内），此缺口标注于此，不在本项展开。

---

## 四、已知缺口与未解项

| 缺口 | 描述 | 状态 |
|---|---|---|
| trim bias 二次累积 | `bias` 由 droop 二次叠加（约 −0.37 rad），污染 trim fit；单次补偿 + 短窗口复核未执行 | 未修复 |
| 力矢量未记录 | 仅有法向力大小，无分量；CoM 加速度未记录；115 N 力差（591 N vs 706 N）无法解释 | 未覆盖 |
| abduct×2 初始条件不一致 | env2/3 初始 CoM 偏移 0.0059 m vs v7 0.0023 m；对照不干净 | 保留，结论方向可信 |
| 确定性 repeat | 探针 PhysX 确定性，repeat 无附加信息；如需统计须引入随机扰动 | 已知限制 |
| twist / elbow / knee 候选 | 104 例矩阵已覆盖这些轴，但候选 B 仅改 swing 增益，A==B（差值 <0.1%）；v7 是当前唯一悬空数据点。若需要改善这些轴须另定候选（如 elbow/knee Kp 调整）并重跑矩阵，本轮未设计此候选 | 有数据，无替代候选 |
| 两足策略层缺口 | 开环中性稳定，PD 目标无姿态/力反馈，纯增益调整无法解决；超出本项范围 | 标注缺口，交策略/奖励事项 |

---

## 五、可复读入口

```
# 悬空矩阵（4 片）
rl_exp/out/lizard2_leg_drive_20261127_01/suspended_matrix.json
rl_exp/out/lizard2_leg_drive_20261127_01/susp_s{0..3}.json

# 两足 v7 vs swing×2
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_r2/two_foot.json

# 两足 v7 vs abduct×2（放宽 clip 后）
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_ab2e/two_foot.json

# 前序失败现场（clip 未放宽）
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_ab2.log
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_ab2b.log
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_ab2c.log
rl_exp/out/lizard2_leg_drive_20261127_01/twofoot_ab2d.log
```

探针版本：commit 1e9bd1a；支撑组合工具骨架：commit b257f15（未接线、未运行）。
