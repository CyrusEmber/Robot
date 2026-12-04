---
id: eval-video-protocol-align
title: 视频与 eval 同协议同流程，失败 env 三相机一次回放
scope: evaluation/video_matrix.py, evaluation/evaluate.py, evaluation/eval.py, README.md, tests/
status: review
landing: README.md
next: 已按审核意见修订：失败片段末帧改录到 first_done-1、failed 口径落字、三相机一次 update 读三路、相机数按地形列定死并拆两次回放、_prepare_env 落点与拆分写死、隐藏非目标 env、in_recipe_box 拆出。用户已让开工（2026-12-04）。方案 1 代码已落：`eval.py` 的 `_rollout` 在 first_done 同点记终止项，`_per_env_records` 拼 `report_only.per_env`；`tests/test_per_env_records.py` 锁 `failed` 口径，破坏测试（口径改成 `< num_steps`）已验证会失败，相关离线测试 14 项通过；已真跑 eval（Run 下 `evaluation/2026-12-04_14-44-22_robust_b861064c`）：`per_env` 已落盘，failed 共 5 个与 `early_terminations` 一致，failed 的终止项全是 `base_contact`，其余为 `time_out`，聚合值与 `8fe08edb` 逐位相同。first_done 最小为 env 4 与 env 7 并列 633，第一个失败 env = env 4。探针逐 env 结果（failed 为 env 2/4/5/6/7，env 6 = 621）与真 eval（failed 为 env 1/4/5/6/7）不同，探针不能当 eval 的逐 env 基线，“渲染不改 first_done”只在探针路径成立，需在视频回放里对 `per_env` 实测；`get_term` 读点终止项自洽，仍待视频回放核对；方案 2、3、5、6、7 已落地并各真跑一次：协议线整段 3 路各 1500 帧，失败片段 env 4 的 3 路各 633 帧，`not_reproduced` 为 false，转向段首尾帧与失败片段末两帧已看图（见验证 3、4）。仍待定：imageio 补边（640x360 补成 640x368）按 README 接受，未改代码。恒速线已删，无需真跑。代码与 md 均未提交。2026-12-04 “恒速线退网”一节（见文末）用户已让执行（“执行”），代码已删：`video_matrix.py` 恒速线函数与 `--speeds`、`--seconds`、`--eye`、`--lookat`、`--follow`、`--num_envs`、`custom` 视角、`compose_grids` 全部移除，`run_protocol` 改名 `run`；测试改为 `test_video_matrix_views_and_follow`，新增 `tests/test_video_replay_wiring.py`（破坏测试已验证），离线测试 28 项通过；README 已同步；验证 5 已补记 `perturbation`，真跑核对已过（robust flat，seed 123，失败片段 3 路与整段最后一路的 `perturbation` 与 `eval.json` 逐键相同）；front 与 rear_oblique 失败末两帧已看，俯卧贴地，不是重生画面；验证 8 显存已改条文，不另测。验证 2 已做一对：同 seed 两次 eval（`ced508c1`、`9d317068`）的 `per_env` 逐 env 相同，仅一对、同机，未核两次之间的 git diff；整段三路与失败片段三路的 `perturbation` 已在抽取共用函数后的真跑 `_tmp_video_proto4` 逐路核过（见验证 5）；出生点不在画面内，“未回到出生点”未用图证实。3 相机探针与 0 相机基线已读，结果写入验证 1：探针两臂之间逐 env first_done 与终止项相同（但与真 eval 的 `per_env` 逐 env 不同，不外推），每步耗时约 2.1 倍；隐藏非目标 env 已过（抽帧图只见单个机器人，first_done 不变）；用户已定拆两次回放、不跑 6 相机；`get_term` 读点：视频回放按同一读法取得的终止项（env 4 为 `base_contact`，整段 env 0 为 `time_out`）与 `per_env` 一致，只在 robust flat 这一组、一次成立；3 相机显存不另测，见验证 8。lean review 修复（2026-12-04）：①`_protocol_video_problem` 现在拒绝 `not_reproduced` 为真的失败片段，`tests/test_protocol_video_check.py` 加用例，关掉检查时用例会失败（已验证）；②`replay` 不再重复调 `configurations`，`config_check` 取自 `prepare_env` 并写入 `experiment_source`，`test_video_replay_wiring.py` 加断言，破坏测试已验证；③删除无消费者的 manifest `line`、`criterion`、`MultiCameraCapture.names`、`_resolve_terrains` 的布尔返回值，`--dry_run` 帮助改写，dry_run 已真跑输出正常；④失败片段文件名规则收成 `video_matrix.failure_stem`；⑤出生 yaw、推力、`perturbation` 记录抽到 `experiment_eval.spawn_yaws`、`recovery_push`、`perturbation_reference`，eval.py 与 video_matrix.py 共用，新增 `tests/test_shared_protocol_helpers.py`，破坏测试已验证，离线测试 31 项通过。抽取改了 eval 真实路径，已重跑 eval（Run 下 `evaluation/2026-12-04_16-47-06_robust_7820b984`）与 `9d317068` 人工对读：`per_env` 八个 env 的 spawn_yaw、first_done、failed、终止项逐项相同（first_done 1499、660、1499、1499、633、644、634、633），global 段 success、fall、lin_mae、ang_mae、energy、completion 相同，`perturbation` 里 kick_mps=4.0、direction_seed=123、num_steps=600、direction_frame=spawn_body 在位（t 字段未单独核）。限制：只对读了 global 段和 per_env，segments 其余段未逐位核；一次运行。视频侧抽取后已重跑真视频（`_tmp_video_proto4`，`--eval-json` 取自 `7820b984`）：整段三路各 1500 帧、失败片段 env 4 三路各 633 帧、`not_reproduced` 为 false、六个 clip 的 `perturbation` 与 `eval.json` 键值相同，但这一轮没有重新抽帧看图。
close_when: 视频按协议时间线录全含转向；只录第一个失败 env，三视角一次回放；失败片段帧数 = eval.json `per_env` 的 first_done、末帧为第 first_done-1 步且不是重生画面；复现性与三相机可行性（耗时、显存）有实测结论，6 相机不测。
---

## 起因

视频没录到转向；视频与 eval 不同流程；失败不留片段，终止项也没人知道是哪个触发。

## 已读事实

- `video_matrix.py:235` 写死 `apply_eval_mode(cfg, "nominal")`，无 `--mode`、`--protocol`；`:251` 命令只有一条恒定 vx，协议 `command_timeline` 的 6 段（含 wz=±0.5）没用上。
- `evaluate.py:122-124` 只转发 `--terrains`，不传 mode、protocol；`:134` 的 clip 检查是 9 x 地形数。
- 视频单 env、默认地面 plane；eval 是每列 8 env、套件 flat 列、8 个朝向。
- 恒速档 0.5/1.5/3 来自 `video_matrix.py` 自己的 `--speeds` 默认值，与协议互不引用。协议最高 1.5。
- 3 m/s 在训练指令范围内（`command_box_mps` 为 [0, 3]），`in_recipe_box` 应为 true；只是超出协议。此前我写成 false 是错的。
- `eval.py:404-457` rollout 有逐 env `first_done`，`eval.json` 只落聚合 `early_terminations`；`base_contact` / `head_ground_contact` / `time_out` 谁触发没记。
- `VideoRecorder` 只持一个 `_capture`；底层 `IsaacsimKitPerspectiveVideo` 以 `camera_prim_path` 为参数，每实例自建 render product，所以多相机不是硬限制。
- 复现证据：robust flat 同参数两次评测（`8fe08edb`、`41a8bfb8`）聚合值逐位相同（success 0.943572461605072、lin_mae 0.14267438650131226、early 5、never_recovered 0.625），期间 `git_rev_lizard` 已变。这只是聚合值，不是逐 env 证明。

## 已定（用户）

1. 视频默认 nominal，robust 用 `--mode` 打开，两者都支持。
2. 视频走协议线：读协议 `command_timeline` 与 `episode_length_s`，env 数、seed、朝向、地面与 eval 同一路径，走套件列。
3. 【已作废，2026-12-04】原为“恒速线保留”。用户改定恒速线退网，`video_matrix.py` 的恒速线代码、`--speeds`、`--seconds`、`--eye`、`--lookat`、`--follow`、`--num_envs`、`custom` 视角、`compose_grids` 均已删除，见文末“恒速线退网”一节。
4. 失败只录第一个失败 env，三视角。first_done 最小者，并列取序号小。
5. 不考虑 eval 自己开相机。
6. 三个视角用三个相机在同一次回放里录，不分三次回放。

## 方案

1. **eval.json 加逐 env 记录（前置）**：`report_only.per_env`，每 env 记序号、出生 yaw、first_done 步、`failed` 布尔、触发的终止项名。
   - `failed` = `first_done < num_steps-1`，与 `eval.py:596` early 同口径；`first_done == num_steps` 是未终止哨兵（`eval.py:404`）。
   - 终止项取法：读点与 `eval.py:453` 的 done 检测相同，读终止管理器。`get_term(name)` 在 auto-reset 后是否仍是本步值未核，探针先验证；不成立就改在 `_reset_with_capture`（`eval.py:421`）里、reset 之前读。
   - 已核：`report_only` 只有 `eval.py` 写、`evaluate.py:115` 读，`record.py`、`test_eval_record.py`、`protocol_anchors.json` 都没有键校验，加 `per_env` 不撞校验。不改指标口径，协议不升版；动手前仍跑 `tests/test_eval_record.py` 确认。
2. **协议线整段**：`video_matrix.py` 加 `--protocol`、`--mode`，`CommandPlayer` 播整条时间线；robust 复用 eval 的 push 与 kick 方向函数。
   - 相机数与地形列：每个地形列一次回放，每次回放 3 个相机跟随该列代表 env（该列第一个 env），产出 3 个 mp4，整段 clip 数 = 3 x 地形数，与 6 的检查一致。不做 3 x 列数个相机同挂。
   - 拆两次回放（用户已定，2026-12-04）：`evaluate.py` 先跑 metrics 再跑 video，视频启动时 `per_env` 已在盘上。整段回放一次，3 个相机跟随该列代表 env；有失败时另起一次失败回放，3 个相机跟随第一个失败 env。每次回放 3 个相机，不做 6 相机同挂，不跑 6 相机探针。理由：3 相机已实测约为 0 相机每步耗时的 2 倍，6 相机未测；合并回放要同时让代表 env 与失败 env 可见，与单机器人要求冲突（失败 env 恰是代表 env 时除外）。失败回放多一次 env 构造和一次回放耗时，只在有失败时发生。
   - 入口范围：失败片段只在 `evaluate.py` 入口生效；单独跑 `video_matrix` 没有 `per_env`，不录失败片段，帮助文本写明。
3. **失败片段**：`evaluate.py` 在 eval 跑完后读 `per_env`，有失败才录：同 mode、同 seed、同 env 数，3 个相机跟随第一个失败 env，产出 3 个 mp4，文件名带 env 序号和终止项名。
   - 失败口径：`per_env.failed` = `first_done < num_steps-1`，与 `eval.py:596` 的 early 同口径；`first_done == num_steps` 是未终止哨兵（`eval.py:404`）。只录终止 env。robust 的 never_recovered（不终止但没恢复）不录，`matrix.json` 与 README 明写，免得被当成录了全部摔倒。
   - 末帧：`wrapper.step()` 内部已 auto-reset，first_done 步之后 `env.render()` 看到的是重生画面（`eval.py:409-415` 为此 hook `_reset_idx`，`video_matrix.py:260-262` 同理）。定死：只渲 0 到 `first_done-1` 步，clip 帧数 = first_done，不渲 first_done 步本身。
   - 跟随朝向：失败 env 取它自己的出生 yaw（`per_env` 已记），不沿用 `video_matrix.py:264` 只读 env 0 的写法。
   - 回放里该 env 的 first_done 与 eval.json 不一致时，片段保留，`matrix.json` 标 `not_reproduced`。
4. `matrix.json` 记失败 env 总数，并注明只录了第一个。
5. **env 构造复用**：`eval.py` 的 `_prepare_env`（`:292`）依赖模块级 `args_cli`，且 `eval.py` 顶层就执行 `parse_args()`（`:62`）和 `AppLauncher` 导入，不能直接 import。抽成两处共用的函数，不复制一份。
   - 落点：搬到 `evaluation/experiment_eval.py` 或新的轻量模块，不留在 `eval.py`。
   - 参数化：它读的十来个 `args_cli` 字段（`experiment_files`、`checkpoint`、`allow_drift`、`checkpoint_sha256`、`terrains`、`envs_per_terrain`、`device`、`seed`、`mode` 等）改成显式参数。`_spawn_headings`（`:192`，`:331`、`:789` 都用）一起搬。
   - 拆分：后半段含套件指纹与锁校验（`:349-351` 起），拆成“构造 cfg”和“锁校验”两步，回放只调前者；`eval.py` 两步都调，顺序不变。
   - 复现前提：回放与 eval 的构造顺序一致（`make_env`、`load_policy`、`_make_policy`），且渲染不消耗 torch RNG；验证 1 的 0 相机对 3 相机对比一并检验。
6. `evaluate.py` clip 检查：
   - 协议线整段 = 3 x 地形数，每个 clip 帧数 = 1500（30 s x 50 fps）。
   - 失败片段 = 3（有失败）或 0；每个 clip 帧数 = `first_done`（不含 first_done 步本身），文件名里的 env 序号和终止项名与 `per_env` 一致。
   - 暖机空白帧计入帧数，但单独计数写进 `matrix.json`，不算录制失败；空白帧超过暖机阈值（探针实测后定）才判失败。
   - `matrix.json` 记失败 env 总数与 `failed` 口径，注明只录了第一个、不含 never_recovered。
   - 恒速线仍 9 x 地形数，字段与改前一致。
7. README 视频段同步。

## 隐藏风险

- **同 seed 能否复现失败无逐 env 证据。** `per_env` 落地前只能比聚合值。
- **失败片段末端不能留尾巴。** 失败 env 在 first_done 步被自动复位，之后的画面是重生。此前写的 first_done 后 1 s 会录进重生；“录到 first_done 为止”也会渲到重生那一步，所以定为只渲 0 到 `first_done-1` 步，clip 帧数 = `first_done`（见方案 3）。
- **三相机不能复用 `IsaacsimKitPerspectiveVideo` 三个实例。** `render_rgb_array` 每次调用先执行 `omni.kit.app.get_app().update()`（`isaacsim_kit_perspective_video.py:31`），三个实例 = 每步 3 次 app update，耗时约 3 倍且可能扰动时序。定法：每步只 update 一次，再依次读三个 annotator，需要子类或自写取帧，不改 IsaacLab 源码。
- **相机 prim 要自己建。** 额外相机 prim 须先创建，`set_camera_view` 假定 prim 已存在（`:37-41`）。
- **暖机空白帧。** annotator 惰性 attach（`:34-50`），首帧返回全零，三路各有暖机空白帧；clip 帧数检查与验证里的空白帧计数要把它算进去，不能当成录制失败。
- **三相机是否扰动物理、是否可行未测。** 每步取帧的耗时、显存，靠探针实测。
- **视频开相机，eval 不开。** 渲染是否改变 first_done，靠探针对比 0 相机与 3 相机。
- **同列 8 env 同点出生，画面里 8 个机器人起步重叠。** 定法：回放时隐藏非目标 env，只改 USD visibility，不碰物理、不改 env 数。隐藏手段是否影响渲染 RNG 或取帧，探针一并核；抽帧图必须看到单个机器人。
- **flat nominal 无失败，失败录像在 nominal 下空转。** 验证必须用 robust 跑一次。
- **env 构造抽函数是对 `eval.py` 的重构，** 回归风险要用评测聚合值逐位对比来挡。
- 与 `new-dir-gate-and-eval-output` 的关系：目录名带 mode 后，`video/` 随评测目录一起命名，不另建目录。

## 验证

1. 探针（`%TEMP%` 下单文件，跑完清理）：0 相机臂必须走 eval 的真实启动参数（`--viz none`），否则比的是两套渲染配置而不是相机数。0 相机、3 相机各跑一次 robust flat（6 相机已定不测），逐 env 对比 first_done 与终止项；记录每步耗时、空白帧数、抽帧图。同探针核两点：隐藏非目标 env 后抽帧图里只见单个机器人且不改 first_done；`get_term(name)` 在 auto-reset 后读到的是否本步值（决定终止项读点，见方案 1）。
   - **3 相机探针结果（2026-12-04，robust flat，seed 123，8 env，1500 步，`%TEMP%` 下 `_tmp_probe_cam3.json`）**：3 路相机均建成，每路 360x640x3，`blank` 均为 0（暖机空白帧是否计入未核）。first_done 为 1499、1499、650、1499、628、626、621、628；env 2、4、5、6、7 终止项为 `base_contact`，共 5 个，与 `8fe08edb`、`41a8bfb8` 的 early 5 数量一致；env 0、1、3 为 `time_out`，first_done = num_steps-1，按口径不算 failed。耗时 0.0896 s/步，墙钟 134.35 s。**0 相机基线（同参数，用户提供）**：5 个 env 提前终止，终止项全是 `base_contact`，无 `head_ground_contact`，均在第 600 步（12 s 推力）后 21~50 步倒下。first_done：env 6 = 621、env 5 = 626、env 4 = 628、env 7 = 628、env 2 = 650；env 0、1、3 = 1499（`time_out`）。早终止数 5 与 eval.json 一致。探针口径下第一个失败 env = env 6（first_done 最小）；真 eval 的 `per_env`（Run 下 `evaluation/2026-12-04_14-44-22_robust_b861064c`）failed 为 env 1/4/5/6/7，first_done 最小为 env 4 与 env 7 并列 633，第一个失败 env = env 4，与探针逐 env 不同，探针不能当 eval 的逐 env 基线，以 `per_env` 为准。耗时 62.4 s，约 0.042 s/步。**对比**：逐 env first_done 与终止项，0 相机与 3 相机完全相同，两个探针臂之间渲染未改 first_done（单 seed、单次，0 相机臂是否走 `--viz none` 未核）；但探针与真 eval 的逐 env 结果不同（真 eval failed 为 env 1/4/5/6/7，first_done 633~660），探针路径与 eval 路径的差异原因未查，所以这条结论不能外推到视频回放，视频回放要对照 `per_env` 另测；每步耗时 0.0896 对 0.042，约 2.1 倍，增量约 0.048 s/步，墙钟 134.35 s 对 62.4 s。**不隐藏时的抽帧图**：cam0 见两个机器人重叠、cam2 见别的机器人肢体，只有 cam1 是单个机器人（当次探针未做隐藏）。**隐藏非目标 env 复测**（`--hide`，USD `MakeInvisible` 作用于 `/World/envs/env_1` 到 `env_7`，`hidden` = [1..7]，其余参数同上，前缀 `_tmp_probe_cam3_hide`）：first_done 与终止项和 0 相机基线、不隐藏的 3 相机逐项相同，隐藏未改 first_done；0.0848 s/步（不隐藏为 0.0896，差值未重复测，不下结论）；3 张抽帧图均只见单个机器人，无其他机器人肢体，隐藏有效。抽帧构图偏近，cam0 头部被裁，不影响本项判定。**未完成**：`get_term` 读点与 3 相机显存未测（6 相机已定不测）。
2. 同 seed 重跑两次 robust flat，逐 env 对比 `per_env` 的 first_done、`failed`、终止项，写出结论。聚合值逐位相同（`8fe08edb`、`41a8bfb8`）只是旁证，不能据此写“可复现”；`per_env` 落地前不下复现结论。
   - **真跑结果（2026-12-04，v5 robust flat，seed 123，8 env，Run 下 `evaluation/2026-12-04_15-06-30_robust_ced508c1` 与 `evaluation/2026-12-04_16-18-11_robust_9d317068`，人工对读两份 eval.json 第 100 到 219 行）**：八个 env 的 spawn_yaw、first_done、failed、终止项逐项相同。first_done 依次 1499、660、1499、1499、633、644、634、633；failed 为 env 1/4/5/6/7，终止项全是 `base_contact`，其余为 `time_out`；`early_terminations` 都是 5；控制台打印的 success 0.944、lin_mae 0.143 也相同。**结论**：这一对同 seed 运行 `per_env` 逐 env 相同，该条件下可复现。**限制**：只有一对，同机同 GPU，同 seed；聚合值只看了控制台三位小数，没逐位读；两次之间我没改 `eval.py`，但没用 git diff 核对，并行会话是否改过未查；不覆盖其他 seed、其他列、nominal。
3. 协议线整段帧数 = 30 s x 50 fps = 1500，真看转向段一帧。
   - **真跑结果（2026-12-04，v5 robust flat，seed 123，`--eval-json` 取自 Run 下 `evaluation/2026-12-04_15-06-30_robust_ced508c1`，产物在 `%TEMP%` 下 `_tmp_video_proto`，人工看图）**：整段 3 个 clip（side、front、rear_oblique）各 1500 帧，mp4 读回帧数 1500，`blank_frames` 均为 0，回放 env 0 的 first_done = 1499、终止项 `time_out`。抽第 850 帧（17 s，落在 15-20 s 的 vx=1 wz=0.5 段）：机器人站立，镜头很近、构图被裁，**单帧看不出转向**，转向段未被眼见证实，只证明了帧数与时间线长度。构图需调（side 视角过近）。根因是新建相机用了 USD 默认镜头（50 mm 焦距、20.955 mm 光圈，约 23 度视角），`multi_camera.py` 已改为 18 mm 焦距；宽焦距重跑产物在 `%TEMP%` 下 `_tmp_video_proto2`，已重抽复核（宽焦距重跑 `_tmp_video_proto2`，整段 3 个 clip 各 1500 帧，`blank_frames` 均为 0，人工看图）：rear_oblique 第 760 帧（15.2 s）与第 990 帧（19.8 s）都在 15-20 s 的 wz=0.5 段内，整只机器人和地面入镜；相机偏移固定在出生朝向系，两帧里机器人头部朝向从画面右上变到画面左侧，朝向明显改变，转向眼见成立。限制：只看了 rear_oblique 一路、env 0、单 seed 单次；转角未量化（按 0.5 rad/s x 约 4.6 s 约 2.3 rad，未与画面逐项核对）；wz=-0.5 段未看；side、front 未看。另：首轮真跑日志里 imageio 报 macro_block_size 警告，每路帧从 640x360 补边成 640x368，帧数不变，但 clip 画面高度不是 360；是否改 `macro_block_size=1` 或接受补边待定，不影响帧数检查。
4. 失败片段帧数 = `first_done`，末帧对应第 `first_done-1` 步，不含 first_done 步本身；逐帧抽末两帧确认不是重生画面（机器人未回到出生点、未回到站立姿态）。`per_env` 与片段一一对应：env 序号、终止项名、帧数三项都对得上。
   - **真跑结果（2026-12-04，同上产物 `%TEMP%` 下 `_tmp_video_proto`，人工看图）**：失败片段 3 个 clip（side、front、rear_oblique）均为 env 4、终止项 `base_contact`、633 帧，等于 `per_env` 的 first_done；mp4 读回 side 为 633 帧；回放里 env 4 的 first_done = 633，`not_reproduced` 为 false，env 序号、终止项名、帧数三项与 `per_env` 对得上。抽 side 的第 632、633 帧（索引 n-2、n-1）：两帧几乎相同，都是机器人低伏贴地的近景，没有站立姿态，不像重生画面。**限制**：只抽了 side 一路；镜头过近，看不到地面和出生点，“未回到出生点”未能用图证实；front、rear_oblique 的末帧未看；只有一个失败 env、单 seed 单次。**宽焦距重跑复核（`%TEMP%` 下 `_tmp_video_proto2`，人工看图）**：失败片段 3 个 clip 均为 env 4、`base_contact`、633 帧，`not_reproduced` 为 false，与 `per_env` 对得上。抽 side 的索引 631、632（第 632、633 帧）：两帧几乎相同，全身入镜，机器人俯卧贴地、头部触地，地面可见，不是站立姿态，不像重生画面。**限制**：只看了 side 一路；出生点不在画面内，“未回到出生点”仍未用图证实；front、rear_oblique 的末两帧已看（退网后真跑 `_tmp_video_proto3`，索引 631、632，人工看图）：两路都是机器人俯卧贴地，两帧几乎相同，无站立姿态，不是重生画面，三路末帧结论一致；这一轮 side 没重抽，沿用上一轮结论；mp4 读回帧数只在首轮产物上核过，宽焦距产物只有 manifest 的帧数；单 seed、单次；imageio 补边（640x360 到 640x368）仍在。
5. `matrix.json` 的 mode、protocol 与 `eval.json` 逐项相同；robust 的每个 clip 带 `perturbation`（t、kick_mps、direction_seed、num_steps，spawn headings 时另有 direction_frame），与 `eval.json` 的 `conditions.perturbation` 逐键相同。已落代码（2026-12-04，`replay` 里生成）。真跑核对（`%TEMP%` 下 `_tmp_video_proto3`，robust flat，seed 123，`--eval-json` 取自 `ced508c1`，人工对读）：任务通知只显示了输出末尾，可见的整段最后一路和失败片段 3 路，`perturbation` 均为 t=12.0、kick_mps=4.0、direction_seed=123、num_steps=600、direction_frame=spawn_body，与 `eval.json` 的 `conditions.perturbation` 逐键相同。`run()` 对 `eval.json` 的 protocol、mode、seed 做了比对，不符会直接退出，本次通过。**抽取共用函数后复核（2026-12-04，`%TEMP%` 下 `_tmp_video_proto4`，`--eval-json` 取自 `7820b984`，读 matrix.json 逐路打印）**：整段 side、front、rear_oblique 三路各 1500 帧，`blank_frames` 均为 0，回放 first_done 均为 1499；失败片段三路均为 env 4、633 帧、`blank_frames` 为 0、`not_reproduced` 为 false；六个 clip 的 `perturbation` 均为 t=12.0、kick_mps=4.0、direction_seed=123、num_steps=600、direction_frame=spawn_body，与 `eval.json` 的 `conditions.perturbation` 键值相同（`eval.json` 侧的 t 字段此前只对读过 `ced508c1` 的值）。限制：只跑了 robust flat 一组、一次；nominal 的 clip 里 `perturbation` 为 null 只是代码推断，未真跑；这一轮没有重新抽帧看图，看图结论仍来自抽取前的产物。
6. `per_env` 自洽：`failed` 为真的 env 数 = 聚合 `early_terminations`；各终止项名计数之和 = `failed` 数；`failed` 为假的 env 其 first_done 必为 num_steps 或 num_steps-1。
   - **真跑结果（2026-12-04，v5 robust flat，seed 123，8 env，Run 下 `evaluation/2026-12-04_14-44-22_robust_b861064c`，人工读 eval.json，不是自动检查）**：三项都成立。`failed` 为真的 env 为 1、4、5、6、7，共 5 个，等于 `early_terminations` 5；终止项名计数 `base_contact` 5，等于 `failed` 数，无 `head_ground_contact`；`failed` 为假的 env 0、2、3，first_done 均为 1499 = num_steps-1，终止项 `time_out`。first_done：env 1 = 660、env 4 = 633、env 5 = 644、env 6 = 634、env 7 = 633；第一个失败 env = env 4（与 env 7 并列取序号小）。聚合 success 0.943572461605072、lin_mae 0.14267438650131226、never_recovered 0.625 与 `8fe08edb` 一致。**限制**：这只证明 `per_env` 内部自洽，不证明 `get_term` 在 auto-reset 后读到的是本步值，该点仍待视频回放对照；同 seed 只跑了一次，验证 2 的重跑对比未做，不下复现结论。
6a. 破坏测试：去掉 `per_env` 写入，失败片段检查必须失败；video 不传 mode，robust 无推力的检查必须失败；把 `failed` 口径改成 `first_done < num_steps`，用例 6 必须失败（会把最后一步 time_out 算进去）；失败片段多渲 first_done 步，用例 4 必须失败（末帧变成重生画面）。
7. 回归：抽函数前后 `eval.json` 聚合值逐位相同（`per_env` 是新增键，不在逐位比对范围，比对时排除）。恒速线项已作废（2026-12-04 恒速线退网，代码已删，无可比对），改为退网后验证：被删符号全仓零引用、离线测试 28 项通过、`replay` 调 `prepare_env` 的用例做过破坏测试（`mode` 写死 nominal 时失败）。
   - **搬 `_prepare_env`、`_spawn_headings` 到 `experiment_eval.prepare_env`、`spawn_headings` 后的真跑（2026-12-04，v5 robust flat，seed 123，Run 下 `evaluation/2026-12-04_15-06-30_robust_ced508c1`，人工读 eval.json，与搬迁前的 `2026-12-04_14-44-22_robust_b861064c` 对比）**：global 六项、segments 六段、`early_terminations` 5 逐位相同；`per_env` 八个 env 的 first_done、`failed`、终止项全部相同（env 1/4/5/6/7 failed，first_done 660、633、644、634、633）。两次之间 `git_rev_lizard` 已变（`8b85667b7e77` 到 `9eecb923985b`，并行会话提交），代码差异不止本次搬迁。**限制**：只覆盖 eval 路径，一对运行；恒速线的 clip 数和 `matrix.json` 字段只有离线测试（11 项通过），未真跑；`tests/test_terrain_geometry.py` 里 `--speeds` 默认值断言已改为显式传 `--speeds 0.5,1.5,3`。同 seed 两次 `per_env` 逐 env 相同，可作验证 2 的一对证据，但中间代码有变，不单独下复现结论。
8. 实测 3 相机的每步耗时和显存，读日志；与 0 相机基线对比。6 相机不测（待定 1 已定拆两次回放）。每步耗时已测（0.0896、0.0848 对 0.042 s/步）。显存不另测（用户已授权按推荐方案，2026-12-04）：3 相机在 8 GB 的 RTX 3060 Ti 上探针、协议线真跑多次均未 OOM，以此作为够用的证据；未记录显存峰值，换更小显存的机器要重核。

## 待定

1. 已定（用户，2026-12-04）：整段与失败片段拆成两次回放，每次 3 相机，不做 6 相机合并回放，不跑 6 相机探针。
2. 若多相机同挂不可行，回退为每视角一次回放。3 相机探针：能建出 3 个相机、blank 为 0、0.0896 s/步；对比 0 相机基线（0.042 s/步），逐 env first_done 与终止项相同，两个探针臂之间渲染未扰动 first_done（单 seed 单次），但探针与真 eval 的逐 env 结果不同（见验证 1），该结论不外推到视频回放，视频回放要对照 `per_env` 另测；每步耗时约 2.1 倍。3 相机同挂在功能上可行，耗时翻倍是否可接受由用户定；隐藏非目标 env 已过（`hidden` = [1..7]，抽帧图只见单个机器人，first_done 不变，0.0848 s/步）；6 相机不测，合并回放已否决（见待定 1）。3 相机同挂显存不另测（见验证 8），多次真跑未 OOM，不回退。
3. 【已作废，2026-12-04】恒速线 `in_recipe_box` 修正：恒速线退网，`in_recipe_box` 随 `video_matrix.py` 的恒速线代码一起删除，不再需要修正。

## 恒速线退网（2026-12-04，用户已让执行，代码已删；真跑核对与同批未验项见 `next`）

起因：用户提出恒速线可以删。协议线已覆盖时间线、转向、推力、失败片段；恒速线的 `--speeds` 入口、plane 单 env 单机位、nominal 路径与 eval 不同源，留着是第二套录像逻辑。此提议推翻已定第 3 条，并使待定 3 作废。

删除清单（`evaluation/video_matrix.py`，符号取自当前文件；参数表未读，动手前先读 `build_parser`、`selected_views` 再定）：
- 函数：`record_cell`、`cells`、`compose_grids`、`parse_speeds`、`parse_terrains`、`gear_terrain`、`in_recipe_box`。常量 `PLANE`、`DEFAULT_EYE`、`DEFAULT_LOOKAT`、`DEFAULT_CAMERA_PRIM` 中只被恒速线用的一并删。
- `run()` 的分流删除，`run` 直接走协议线；`--speeds` 删除。
- 参数（用户已定，2026-12-04）：删 `--speeds`、`--seconds`、`--num_envs`、`--follow`、`--lookat`、`--eye`；`selected_views` 的 `custom` 视角随 `--eye` 删，只留 `DEFAULT_VIEWS` 三路，换机位改该常量。依据（读 `build_parser` 与引用点）：`--seconds`、`--num_envs`、`--follow` 只服务 `record_cell`，协议线取协议时长、协议 env 数并始终跟随；`--lookat` 协议线写死 (0, 0, 0.2)；`--eye` 无调用方，`evaluate.py` 不传。此前写的 `--camera` 是误写，parser 里没有这个参数。保留 `--views`、`--protocol`、`--mode`、`--terrains`、`--eval-json`、`--out_dir`、`--allow-drift`、`--dry_run`、`--seed`、`--checkpoint`、`--exp`。`main()` 里对 `--seconds`、`--num_envs` 的校验一并删；`--dry_run` 的输出在删后重核。
- `main()` 里 `configurations(play=True)`、`checkpoint_snapshot`、`expected_signature`、`base_env_cfg` 只喂 `record_cell`，协议线走 `prepare_env`，一并删。
- 保留：`follow_view`、`DEFAULT_VIEWS`、`replay`、`first_failed`、`run_protocol`。

测试处置（`tests/test_terrain_geometry.py`）：
- `test_video_matrix_gears_resolve_against_the_suite`（:198）：删恒速线调度、`parse_*`、`gear_terrain`、`in_recipe_box`、`cells` 的断言；保留 `follow_view` 两条断言和“模块顶层不导入模拟器”那条，改名后留在原文件。
- `test_video_matrix_resolves_dynamic_sensor_presets`（:380）：靠 `record_cell` 构造环境，随之删。它守的 head_ground_contact 绑定由 `prepare_env` 承担，`test_eval_resolves_dynamic_sensor_presets` 已走同一函数，但那条测的是 eval 侧；视频侧经 `replay` 调 `prepare_env` 没有测试，需新增一条：patch 掉环境构造，确认 `replay` 调了 `prepare_env`，且传入 mode、seed、terrains。
- `test_video_matrix_failure_exit_status`（:306）：stub 掉 `run`，不受影响，保留。
- `tests/test_experiment_wiring.py:56` 对 `video_matrix.py` 有调用方检查，动手前读它，确认不依赖被删符号。

文档：README 第 21~22 行去掉恒速线句。`work/eval-terrain-selection.md` 与 `acceptance/records/` 是历史记录，不改。

作废项：已定第 3 条；待定 3（`in_recipe_box` 随函数一起消失）；验证 7 里恒速线的 clip 数与 `matrix.json` 字段项，以及其中关于 `--speeds` 默认值断言的说明；方案 2 里“恒速线仍 9 x 地形数”一句。

代价与影响：
- 3 m/s（超协议速度）不再有现成录像入口；要看超协议速度，得另写诊断脚本放 `tools/diagnose/`。
- 不再有带标签的 overview 合成片；协议线本来就没有，README 已同步过。
- 旧命令带 `--speeds` 会被 argparse 拒绝，不是静默忽略。

退网后的验证：
1. 删后全仓 grep，被删符号零引用（`acceptance/records/` 历史记录除外，不改）。
2. 离线测试：`tests/test_terrain_geometry.py`、`tests/test_protocol_video_check.py`、`tests/test_per_env_records.py`、`tests/test_experiment_wiring.py`、`tests/test_dependency_direction.py`。
3. 新增的“`replay` 调 `prepare_env`”用例做破坏测试：把调用里的 `mode` 改掉，用例必须失败。
4. 真跑一次协议线（robust flat，seed 123，带 `--eval-json`）：整段 3 路各 1500 帧、失败片段 env 4 的 3 路各 633 帧、`not_reproduced` 为 false，与删前一致。产物落 `%TEMP%`，跑完清理。

同批处理的未验项（与删除无关，先在这里定）：
- 验证 2：再跑一次同 seed eval，逐 env 对 `per_env`。
- front、rear_oblique 的失败末帧各抽两帧看图。
- 验证 5：`matrix.json` 现在只记 protocol、mode、seed，没有 push 参数，条文与实现对不上，二选一：补记 push（t、kick_mps、direction_seed），或改条文。倾向补记，因为 eval.json 的 `perturbation` 本来就有这几个字段，能直接逐项对。
- 验证 8 显存：3 相机在 8 GB 的 3060 Ti 上跑通即视为够用，改条文，不另测。
- 探针与真 eval 逐 env 不同的原因：不追。视频回放自身的 first_done 与 `per_env` 一致（`not_reproduced` 为 false），已足够。
- imageio 补边到 640x368：接受，写进 README。

已定（用户，2026-12-04，授权按推荐方案更新）：1. 3 m/s 超协议速度的录像入口丢掉，要看时另写诊断脚本放 `tools/diagnose/`；2. 验证 5 选补记 push，`matrix.json` 记 t、kick_mps、direction_seed、num_steps，与 eval.json 的 `perturbation` 逐项对；3. `--eye` 与 `custom` 视角一并删（见上方参数条）。用户随后回复“执行”，本节已按此执行，删除清单与测试处置见上，结果见 `next` 与验证 5、7。
