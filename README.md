# Lizard2 机器人强化学习

Windows 上先按 [本机路径示例](paths.example.yaml) 填写 `paths.yaml`。其中 `python` 指向已安装 Isaac Lab、Isaac Sim 和 RSL-RL 的解释器。也可以用 `RL_PYTHON` 指定同一个解释器。

1. **定义机体**。在 [圆足机体](robots/lizard2/round_feet/robot.py) 定义资产、身体部位、动作关节顺序、默认缩放/限幅和 PD。
2. **定义实验**。在 [v7 实验](experiments/lizard2/flat_v7.py) 绑定 `ROBOT = lizard2_round_feet`，配置观测、动作、奖励、终止、随机化和 PPO。试新想法直接复制实验文件改参数即可；改机体只改机体模块。
3. **训练**。运行 `.\train.cmd --exp experiments/lizard2/flat_v7.py --viz none`。只训练，不串接评测，训完按下一步手动评测。训练接受工作区改动，每个 Run 在仓根 `runs/`（本机，不入库，首次训练自动创建；`--output-root` 可覆盖）下独立保存生效配置、Git 差异、接口签名、权重和 TensorBoard。
4. **评测和看片**。运行 `.\eval.cmd --ckpt <Run/model_5999.pt>`，默认协议 `locomotion_eval_v5`，指标默认只跑 flat 列，`--terrains all` 才是全部地形列。打开输出目录中的 `metrics/eval.json` 和 `video/` 下的 mp4。历史 v7 权重旁需要保留 `model_5999.pt.interface.json`，命令再加 `--exp experiments/lizard2/flat_v7.py`。2026-11-25 前训练的 Run 的 `provenance.json` 记的是旧路径 `rl_exp/lizard2_v7.py`，回读必须显式传 `--exp`。手动评测可选 `--mode nominal`。

代码目录（`robots/`、`experiments/`、`locomotion/`、`evaluation/`、`tools/`、`blender/`、`tests/`）在仓根。训练输出根已迁到仓根 `runs/`（本机，不入库）。`rl_exp/` 已不存在：旧诊断目录 `rl_exp/out/` 与旧掌足母本 `rl_exp/lizard2_palm_spatial/` 都已压缩归档到本机 `archive/*.zip`（不入库），内容见[退网说明](archive/rl_exp-out-retired-20261202.md)；文档与记录里的 `rl_exp/...` 路径，对应 zip 内同一相对路径，解压到仓根即复原。现存的 Run 都在 `runs/`。

评测执行工作区的实验文件，并在造环境前把训练口径下的推理关键配置（`scene.robot`、`actions`、`observations`、`sim.dt`、`decimation`、`runner.clip_actions`、`runner.obs_groups`、`runner.actor`）与 Run 的 `resolved_cfg.yaml` 比对；有差异或新 Run 缺失 `resolved_cfg.yaml` 时默认拒绝，仅在显式传 `--allow-drift` 时放行并在 `eval.json` / `matrix.json` 记录实际来源（`--exp` 仅指定实验文件，不豁免漂移校验）。有 Run 资产摘要时，指定 `--exp` 仍会校验资产。历史权重无 `provenance.json` / `resolved_cfg.yaml` 时记录配置比对不可用。

精确复读旧 Run 时，在工作区恢复 `provenance.json` 记录的 Git HEAD，应用 `git.diff`，将 Run 中 `source/` 和实验副本按原路径放回。Isaac Lab 有本地改动时，按记录中的框架 HEAD 恢复并应用 `isaaclab.diff`。用 `resolved_cfg.yaml` 查看当时生效的参数。

## 评测产物

- `metrics/eval.json` 保存实际工况、指标、有效样本和缺测。robust 另有扰动和恢复数据。[评测协议](evaluation/protocols/)定义采样和阈值，协议没有总通过阈值时，报告保留未定义。
- 指标默认只跑 flat 列（v5 协议下 30 s 跑得完），`--terrains all` 才是全部地形列。非 flat 列只有出生点附近是该地形，之后走在 30 m 外圈平地上，completion 不能当整段地形成绩。子集行只与同子集行比。
- 视频默认走协议线：与 `eval.json` 同协议、同 mode、同 seed，回放协议整条命令时间线（含转向段），robust 带推力。每个地形列一次回放，3 个相机（side、front、rear_oblique）跟随该列第一个 env，非目标 env 隐藏，产出 3 个整段 mp4（帧数 = 协议时长 x 50 fps）。`video/matrix.json` 索引这些片段。
- 失败片段：`eval.json` 的 `report_only.per_env` 有 `failed` 的 env 时（`first_done < num_steps-1`），另起一次回放，3 个相机跟随 first_done 最小的失败 env（并列取序号小），只录到第 `first_done-1` 步，片段帧数 = `first_done`，文件名带 env 序号和终止项名，回放里 first_done 与 `eval.json` 不一致时 `matrix.json` 标 `not_reproduced`。只录第一个失败 env，不含 never_recovered；单独跑 `video_matrix.py` 没有 `per_env`，不录失败片段。
- 恒速线已退网：`video_matrix.py` 不再有 `--speeds`、`--seconds`、`--eye` 等单段镜头参数，也不再合成 overview。要看超协议速度，另写诊断脚本放 `tools/diagnose/`。clip 画面由 640x360 补边成 640x368（imageio 的 macro_block_size=16），帧数不变。robust 的 clip 在 `matrix.json` 里带 `perturbation`，字段名与 `eval.json` 的 `conditions.perturbation` 相同。扰动与恢复在定量评测中测量。
- 头触地终止对所有地形网格生效（包括倒台阶上坡时头撞台阶竖面）。
- `metrics/` 和 `video/` 各有 `execution.json` 及日志，记录命令、时间和退出状态。看完指标和录像再决定下一步。

对照使用相同的权重、协议、seed、框架和采样口径。

## 工作重心

以迭代机器人为主，修复框架为辅。每天的主线是改一个变量、短训、跑 flat 评测、看一个视频、写一行结论。框架、评测、仓库整理的改动只在阻塞这条主线时才做，做完立即回到训练。

## 实验何时需要人写字

| 情况 | 人工记录 |
|---|---|
| 当天试完，普通失败或放弃 | 零手写文档、零强制提交。配置、代码差异、指标和视频由 Run 自行保存。 |
| 值得搜索的小教训 | 可用一次 Git 提交保留实际改动，提交消息写工况、观察和放弃原因。需要恢复参数时可 revert，以后用 `git log --grep` 找回。 |
| 未完，留给下次或交接 | 在 [work/](work/) 写一张 `<id>.md`，只写下一步、Run 路径和实际阻塞。做完删除，有重大结论时转成验收记录。 |
| 采纳基线或否决一条重要路线 | 在 [acceptance/records/](acceptance/records/) 写一份短记录，只写改了哪个变量、关键指标怎么变与看片观察、Run 与权重位置、决定与适用范围。采纳时给实际运行的源码提交打一个 tag，并确认资产和权重可取且能加载。评测协议、框架、仓库整理等基础设施决策不写记录，留给 Git 提交消息。 |

只写半年后丢了会让人走弯路的决定。代码差异和零散结果留给 Git 与 Run。进度以 `runs/` 里的 Run 数量和指标曲线衡量，不以记录篇数衡量。

## 资产与接口检查

- [隔离候选转换](tools/diagnose/lizard2_two_axis_convert.py)用 `--candidate` 指定 `%TEMP%` 下的 URDF，将 USD 写到同目录；脚本对仓内候选的守卫仍要求 `rl_exp/out/<事项>`，该目录已归档，故仓内路径暂不可用。[圆足 USD 检查](tools/diagnose/lizard2_round_feet_usd.py)核对碰撞、惯量和依赖：`--formal_dir robots/lizard2/round_feet/assets --output <仓外 JSON>` 只读核验正式资产；`--export_dir <候选目录> --repair <新 .usda>` 在隔离副本上修五处主轴惯量。
- 从仓根用 `paths.yaml` 指定的 Python 执行 `python -m pytest -q tests/test_lizard2_round_feet.py tests/test_lizard2_round_feet_probe.py tests/test_experiment_wiring.py`，检查圆足结构和现役实验配置。
- [圆足接口探针](tools/diagnose/lizard2_round_feet_probe.py)接受 `--task Lizard2-Flat-v7 --viz none --out <新目录>`，在已存在的父目录下保存关节、观测、首步和 reset 报告。`Lizard2-Flat-Play-v7` 选择 Play 配置。训评接线使用 `python -m pytest -m sim`。[腿部回放探针](tools/diagnose/lizard2_shank_use_probe.py)提供专项回放。

旧配方、版本、掌足预检和旧 Lizard 的 UE 导出已退网。按[退网清理记录](acceptance/records/2026-11-24-legacy-entrypoint-cleanup.md#恢复口径)核对逐文件的恢复来源和 SHA-256，来源包括 `archive/pre-refactor` tag、本机归档（zip 内 `rl_exp/out/archive/pre-refactor/`，解压到仓根复原）和删除前提交。`rl_exp/out/` 整体已压缩为本机 `archive/*.zip`（不入库），各目录内容见[退网说明](archive/rl_exp-out-retired-20261202.md)。圆足的 Blender 导出脚本、球足生成链及其测试夹具（掌足 URDF 与网格，在 `archive/rl_exp-palm-spatial-retired-20261202.zip`）已退网，只能从 git 历史（删除前提交）与本机归档恢复；`lizard2_two_axis_convert.py` 对仓内候选的守卫仍要求 `rl_exp/out/<事项>`，仓内路径暂不可用，用 `%TEMP%`。
