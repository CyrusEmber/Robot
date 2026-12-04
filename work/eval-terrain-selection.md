---
id: eval-terrain-selection
title: eval 统一套件、选地形、多朝向，训练同步随机朝向
scope: evaluation/suites.py, evaluation/eval.py, evaluation/evaluate.py, evaluation/video_matrix.py, evaluation/protocols/, evaluation/protocol_anchors.json, experiments/lizard2/, README.md, tests/
status: in-progress
landing: README.md
next: 执行中——suites.py 加 v3 → locomotion yaw reset → eval.py --terrains → protocol v5 → video_matrix.py v3 → evaluate.py 转发 → tests。
close_when: v5 下 flat 单列 30 s 无出界终止；各朝向 env 的出生高度与几何核对通过；视频按所选地形出齐；新训练实验的 reset yaw 随机经真跑确认。
---

## 目标

1. 指标侧平地和其他地形走同一条套件路径、同一种格式，没有 plane 特例。平地策略默认只跑 flat 列，30 s 时间线跑得完。
2. 评测和训练都不能只沿 +x 一条路径：每个 env 从不同朝向出发，坡和台阶既测下坡也测上坡。
3. eval 的固定朝向与训练的随机 yaw 同一套定义，复用，不各写一份。
4. 视频与指标共用 `--terrains` 选择；视频默认 plane，显式给了才走套件列。

## 已读源码确认的事实

- 外圈 border 只围整个网格，每格居中放（`terrain_generator.py:272-292`）。沿 +x 可走距离 = 半格 + 外圈 border：16 m 格 13 m，与 flat 约 14 s 终止吻合。
- 外圈高度：`border_height` 默认 1.0（`terrain_generator_cfg.py:65`），板中心 z=-0.5，顶面 z=0，与 flat 格 origin z=0 同高（`mesh_terrains.py:44`）。套件未改过该值。plane 网格自身顶面高度未读，验证里实测。
- 复位 `pose_range` 全 0，yaw 恒为 0（`experiments/lizard2/flat_v7.py:112-115`）。`experiments/`、`locomotion/` 无别处随机 yaw。eval 只关 DR 事件，不动 `reset_base`。
- 命令是基座系 `vx`、`wz`；奖励在 yaw 对齐系下算速度（`locomotion/rewards.py:39-59`），随机初始 yaw 不会让奖励算错。
- 观测已核（`flat_v7.py:57-63`）：`base_lin_vel`、`base_ang_vel`、`projected_gravity`、命令、`joint_pos`、`joint_vel`、`last_action`，全是基座系或关节量，无世界系朝向；`heading_command=False`（`flat_v7.py:79`）。初始 yaw 不影响策略输入。限 flat_v7 系实验；别的实验换观测项就失效，需闸门（见验证）。
- 指标不绑世界 +x：`completion_ratio` 用起止点 XY 位移范数，注释写明方向不敏感（`metrics.py:148,158`）；速度误差用基座系。踢击方向是世界系还是基座系未读，见风险。
- 复位路径已核：
  - 构造期复位：`wrap_env`（`eval.py:663`）内 `RslRlVecEnvWrapper.__init__` 调 `env.reset()`（`vecenv_wrapper.py:95`），`eval.py` 无别的显式 reset。
  - rollout 内自动复位：`wrapper.step()` -> `_reset_idx` -> 事件管理器 reset 模式 -> `reset_base`。`eval.py:392-400` 只包了 `_reset_idx` 做末帧捕获，转调原函数。
  - `apply_eval_mode` 只置空 DR 事件（`dr_controller.py:43-44`），不动 `reset_base`。
  - 所以 `reset_base` 是 eval 里唯一写根姿态的地方，两条复位都走它，yaw 恒 0（IsaacLab `events.py:1789-1791`：位置 = 默认位姿 + `env_origins` + 采样，朝向 = 默认四元数 x yaw 增量）。**训练侧事件会把朝向冲回 0，成立。** 同文件的 `reset_root_state_with_random_orientation` 是全 SO(3) 采样，不能用。
  - 影响面：自动复位只发生在某 env 已 done 之后，该列 `first_done` 之后的帧被掩码，指标不读。冲回 0 不污染指标，但"复位后再补写姿态"覆盖不了自动复位，所以朝向改在事件层给（见方案 eval 第 3 条）。
- env 与列的对应：env i 属第 `floor(i / (num_envs/num_cols))` 列（`terrain_importer.py:348-350`），列内连续成块，列内序号 = `i % envs_per_terrain`。同一列 env 共用一个出生点（`terrain_importer.py:353`）。
- 同列互撞：不会。`filter_collisions` 默认 True（`interactive_scene_cfg.py:101`），仓内无覆盖；PhysX 下每个 env 一个碰撞组，只与自己的组和全局组碰（`cloner_utils.py:445-478`），地形 `collision_group=-1` 为全局组。前提是 PhysX 后端，Newton 不走此路径。
- 坡列高度场中心最高，出生点在中心顶部（`hf_terrains.py:121-146`），所以正置坡每个朝向都是下坡。正置台阶 origin 也在中心顶部，z=(num_steps+1)*step_height（`mesh_terrains.py:146`），同理。
- 倒台阶出生点在坑底：origin z=-(num_steps+1)*step_height（`mesh_terrains.py:246`），等于中间平台顶面（平台中心 z=-total_height-step_height/2，厚 step_height）。倒坡 origin 未读。
- 倒台阶坑底尺寸（按套件参数估算，未实测）：16 m 格、border 1.5、step_width 0.7 得 num_steps=7，中间平台 13-2x7x0.7=3.2 m 见方，`platform_width=4.0` 在非 holes 下只参与算阶数。lizard 体长 3.6 m、足跨 2.8 m：轴向起步尾部悬出平台，足端余量约 0.2 m。
- head_ground：`bind_head_ground_to_terrain` 对所有 generator 地形绑同一路径 `/terrain/mesh`（`suites.py:148`），倒置列无需新路径。该网格含台阶竖面和坑壁，头撞到都计入触地终止；倒台阶上坡时头撞台阶会判终止，与正台阶一致，README 写明。
- 视频现状：`video_matrix.py` 已有 `--terrains`，默认 `plane`（`:364`），suite gear 是单列板；`gear_terrain` 不会改冻结生成器（configclass 构造时 deepcopy，`configclass.py:496`；`tests/test_terrain_geometry.py:275-281` 有断言）。但 `evaluate.py:75-76` 不传该参数；`parse_terrains` 和 `gear_terrain` 绑死 `LIZARD_SUITE_V2_NAMES` 与 `lizard_suite_v2`，v3 新列进不去；`evaluate.py:82` 硬要 9 个 clip 加 1 个网格，多地形会被判失败。
- IsaacLab 已有倒金字塔坡和台阶（`hf_terrains_cfg.py:82`，`mesh_terrains_cfg.py:57`）：台阶越往内越低，中心是坑底，四面上坡。

## 方案：eval

1. 新套件 `lizard_suite_v3`（列序固定）：flat、slope_5deg、slope_10deg、inv_slope_10deg、stairs_10cm、stairs_20cm、inv_stairs_10cm、rough_a、rough_b、gap_20cm、gap_40cm。tile 仍 16 m，几何参数照 v2。倒置列是新增，不改旧列。
2. 可走距离：只加宽整网格外圈 `border_width`，约 30 m，不放大 tile。外圈是平板，网格量几乎不变。取代之前的 40 m tile 加逐列 border 补偿方案。
3. 朝向（改）：不在复位后补写姿态，改在事件层。eval 把 `reset_base` 的 func 换成确定性 yaw 版本：yaw = 列内序号 x 45°，位置、速度范围照旧。构造期复位和 rollout 自动复位走同一函数，不会被冲回 0。yaw 的取值定义放 `locomotion/` 下一处，训练取同区间随机，eval 取 8 个等间隔点。待核：换事件函数是否触发推理配置漂移检查（`configurations(... allow_drift)` 与 `apply_eval_mode` 的先后），闸门不放宽。`reset_root_state_uniform` 对全体 env 共用一个区间采样，给不出列内第 k 个取第 k 个角度，所以不能直接用。
4. 新协议 `locomotion_eval_v5`：时间线、阈值、DR、指标口径逐字照抄 v3，只换套件。v3/v4 冻结不动，不混表。`suite_expected` 按列记 cfg_digest 和 geometry_digest，选子集只核所选列，闸门不放宽。`protocol_anchors.json` 加 v5。
5. `--terrains`（改）：列名逗号分隔，或 `all`，指标默认 `flat`。`evaluate.py` 在 tty 下列出各列让用户确认，回车取默认；非 tty 不阻塞，用默认并打印所选。
   - 传给 `eval.py`：所选原样传。
   - 传给 `video_matrix.py`：用户显式给了 `--terrains`（含 tty 里改选）就原样传；未给（含回车取默认）则不传，视频走自己的默认 plane。
   - `video_matrix.py`：`parse_terrains`、`gear_terrain` 改认 v3 套件列名并用 v3 套件，外圈和列几何与指标一致；plane 仍是 recipe 自带地面。视频单 env，仍走 yaw 0，不做多朝向。
   - `evaluate.py` 的 clip 检查改为：clip 数 = 9 x 所选地形数，网格数 = 所选地形数（`video_matrix.py:97-98` 每地形每 3 个速度一页）。
6. record 的 `suite.terrains`、`num_cols`、`num_envs`、`terrain_completion_mean` 全按实际所选写，不取协议值。
7. README 评测产物段写明：指标默认 flat、视频默认 plane；`all` 才是全部列；非 flat 列只有出生点附近是该地形，之后走在外圈平地上，completion 不能当整段地形成绩；子集行只与同子集行比；头触地终止对所有地形网格生效。

## 方案：训练

- 不改 `flat_v7.py`，它是已有 Run 的基准。新实验文件复制它，只把 `reset_base` 换成同一个 yaw 定义的随机版，区间 (-pi, pi)，其余不动。
- 当前训练在无限平面上各向同性，随机 yaw 对结果影响小，该实验只是为以后在坡、台阶、rough 上训练铺路。本项不授权新训练，也不改训练地形。

## 隐藏风险

- 对称性：正置坡和台阶从中心出发，8 个朝向全是下坡；倒置列 8 个朝向全是上坡。上坡下坡的区分只来自新增倒置列，不来自 yaw。台阶和金字塔四向对称，8 个 yaw 只有轴向和对角两类；rough 才真正各向异性，对比 rough 数值必须用同一组 yaw。flat 上 8 个 env 在 DR 之外是重复样本。
- 倒台阶坑底 3.2 m 小于体长 3.6 m，倒坡 10 度平台只有 2 m：起步时机体已压在坑壁或斜面上，出生高度可能穿模，必须实测（验证 3）。
- 踢击方向：`recovery_mod.make_kick_directions` / `apply_kick` 若是世界系，不同 yaw 下相对机体的方向不同，同列 8 个 env 的受力就不可比；未读，改代码前先核。
- 九列沿 y 相邻，转弯侧移约 7 m（按圆弧估）逼近半格 8 m，`all` 下可能走进邻列。flat 单列无此问题。
- 反向列增加后 `num_cols`、env 数变，DR 和 kick 方向按 env 索引生成，同列数值随之变，不与 v3 比。
- rough 抽全局 numpy 流，子集会改变抽取起点，需在 `terrain_split_probe` 的生成钩子里按列重播 `SUITE_SEED`，使每列与选择无关。
- 视频走套件列：3 m/s 10 s 走 30 m，v3 外圈 30 m 加半格 8 m 约 38 m，放得下；v2 外圈 5 m 放不下，所以 gear 必须改用 v3。视频 `all` = 11 地形 x 9 clip = 99 clip，耗时待定。
- 性能未测：外圈加宽的网格量和显存、`all` 的生成耗时，先实测再定。
- 测试：`tests/test_terrain_geometry.py:266` 把视频 gear 钉在 `LIZARD_SUITE_V2_NAMES`，`:198-301` 需同步；`_prepare_env` 用 exec 抽取，命名空间也要补。

## 待定

1. 已定（用户）：`--terrains` 也传给 `video_matrix.py`，默认 plane，以支持别的地形。取代原先视频固定 plane、不随 `--terrains` 变的决定。视频只用于看片，不进指标。
2. `all` 给视频是否展开全部 11 列（99 clip），还是视频只收具体列名。
3. 倒置列取哪几档（暂定坡 10 deg、台阶 10 cm）。

## 不选的做法

- 40 m 或 100 m tile：栅格 6 到 39 倍，台阶阶数和坡峰高随 size 变，等于换地形。
- 拆成两个 episode：改指标起点，与 v3 口径不可比。
- 中途传送回出生点：污染位移、有效掩码和策略历史。
- 复位后补写根姿态：覆盖不了 rollout 内自动复位，且要处理物理状态刷新。
- 指标侧的 plane 特例（默认或可选）：与统一格式冲突。plane 只留给视频，视频不进指标。

## 验证

1. v3 不动：`--protocol locomotion_eval_v3` 的 `eval.json` 与改前逐位相同。
   - 本条的验收证据 `runs/diagnose/verify-v3-unchanged/` 已于 2026-12-04 按用户决定删除（见 `work/new-dir-gate-and-eval-output.md`），不可找回。
2. v5 flat 单列 30 s：`first_done` 全等于 `num_steps`，转弯和停车段有效样本非零。
3. 各 yaw 的 env 出生高度一致，起步无穿模；倒台阶、倒坡出生在坑底，足端离坑壁有余量。
4. 子集不变性：`rough_b` 单选与 `all` 中的 `rough_b` 几何摘要相同。
5. 朝向：构造期复位后各 env yaw 等于 `列内序号 x 45°`；强制某 env 提前 done 触发自动复位后，其 yaw 仍等于该值，不回 0。
6. 互撞：同列 8 个 env 同点同时起步，无 env 间接触力；各 env 轨迹与单 env 单跑在 DR 关闭时一致。
7. 视频：`evaluate.py --terrains rough_b` 时 `video_matrix.py` 收到同参，产出 9 个 clip、1 个网格；不给 `--terrains` 时视频仍是 plane；两个地形时 18 个 clip、2 个网格，clip 检查不报错。
8. 破坏测试：v5 缺指纹拒跑；子集篡改所选列 cfg 必拒；record 的 `suite.terrains` 修前报全列、修后报实际列；yaw 全 0 时与不加朝向的结果可区分；`evaluate.py` 不转发 `--terrains` 时视频测试必须失败。
9. 训练：新实验文件短跑一步，确认各 env 的初始 yaw 分布覆盖区间。
10. 实测 `all` 的生成耗时和显存，读 `eval.log`。
