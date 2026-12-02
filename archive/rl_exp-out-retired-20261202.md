# rl_exp/out 退网说明（2026-12-02）

`rl_exp/out/` 是旧的本机输出根（不入库）。2026-12-02 随训练输出根迁到仓根 `runs/` 压缩归档，原目录删除。本文说明三个 zip 里有什么、各管什么，不是完整性清单，不记摘要。

- 退网前 HEAD：`78cafbe`
- 归档包（本机，不入库，在 `archive/`）：
  - `rl_exp-out-retired-20261202.zip`：`out/` 除 `archive/pre-refactor` 外的全部，741 文件，约 192 MB（含两个旧 zip）。
  - `rl_exp-out-pre-refactor-20261202.zip`：`out/archive/pre-refactor`，6128 文件，约 5.28 GB（压缩后 1.29 GB）。
  - `rl_exp-palm-spatial-retired-20261202.zip`：`rl_exp/lizard2_palm_spatial/`，37 文件，约 6.3 MB，说明见文末。
- 解压：三个都解压到仓根，包内路径是 `rl_exp/...`，复原即原位置。
- 打包后核对过：`testzip` 通过，文件名、字节数、CRC32 与原件逐个一致。

## 先看这个：已知限制

- 圆足导出脚本 `lizard2_round_feet_export.py:32,33`（已退网，只在 git 历史）引用的两份上游 blend，打包前磁盘上就不存在：
  - `rl_exp/out/lizard2_two_axis_20261029/candidate01/lizard2_two_axis.blend`
  - `rl_exp/out/lizard2_e_spatial_20261015/palm_spatial.blend`
  - 所以该脚本在归档前已不能端到端重跑，解压 zip 也不会复原它们。
- zip 内只有 `lizard2_round_feet/skeleton02/lizard2_round_feet.blend`。
- zip 不入库，是这些证据的唯一副本。`git clean -fdx` 会清掉它。

## 小包 `rl_exp-out-retired-20261202.zip`

下表按目录名与文件名归纳，未逐文件读内容。

| 目录 | 内容 | 关联 |
|---|---|---|
| `lizard2_round_feet/` | 圆足候选各阶段：`candidate01`（URDF/USD 候选）、`skeleton02`（骨架 blend 与构建报告）、`export03`、`export04`（导出与审计）、`interface04`、`interface05` | `work/lizard2-round-feet.md`、`acceptance/records/2026-10-30-lizard2-round-feet-plan-review.md` |
| `lizard2_round_support/` | 圆足支撑几何：`prepare01`–`prepare03`、`video01`、`video02`、`viewer03` | `tools/diagnose/lizard2_round_support_geometry.py` 的默认输出曾指向此 |
| `lizard2_shank_tilt/` | 小腿相关探针：接触、漂移（500/1500/3000）、地面与悬空驱动、落地几何、策略基线与 swing/twist 增益、位姿 FK、可达性、USD 轴、小腿使用，另有 `.log` | work 中无引用 |
| `lizard2_leg_drive_20261127_01/` | 腿驱动校准：悬空 104 例矩阵 `suspended_matrix.json`（s0–s3 四片）、对角两足 `twofoot_*` | `work/lizard2-leg-drive-calibration.md` 引用 |
| `lizard2_swing_pd_20261106_01/` | swing PD 候选的 propulsion、retry 报告与采样 | work 中无引用 |
| `lizard2_two_foot_20261117_05` 至 `_15`（共 6 个）、`lizard2_two_foot_20261201_01/` | 两足探针单次产物（`.json`、`.npz`），`20261201_01` 含 `twofoot_newparams` | `acceptance/records/2026-12-01-lizard2-leg-drive-new-params-twofoot.md` 记的是同一事项，未逐一核对目录对应 |
| `lizard2_v7_interface/` | v7 接口检查 `run01`–`run05`（`runner.json`、`train.log`、`train/`） | — |
| `eval-column-coupling/`、`runs/eval-column-coupling/` | 评测列耦合探针（`probe-2026102x/03x`、`probe-controlled-initial-*` 等） | `work/eval-column-coupling.md` |
| `archive/`（两个旧 zip） | 2026-10-28 的 `eval-column-coupling` 记录依赖包与探针包 | `work/eval-column-coupling.md` |
| `v7_refactor_eval/`、`v7_refactor_smoke/`、`v7_refactor_legacy_review_db3a64f2/`、`v7_play_review/`、`v7_lean_checks/` | v7 重构的新旧评测对照（`old`、`new`、`smoke_reload`）、冒烟、旧版评审、play 复核、圆足与小腿的 lean 检查 | 未核对对应记录 |
| `legacy-entrypoint-cleanup/` | 2026-11-24 退网前后的 `before`、`after`、`play`、`sim` 对照 | `acceptance/records/2026-11-24-legacy-entrypoint-cleanup.md` |
| `train_review_fault/` | 训练故障复核的日志与一个 Run 目录 | — |
| `train/` | 空目录，旧训练输出根 | 训练输出已迁 `runs/` |

## 大包 `rl_exp-out-pre-refactor-20261202.zip`

`archive/pre-refactor/` 是 2026-11-24 退网的旧树的本地归档，内含 `ablation_harness/`、`rl_exp/`（含旧 blender 样本和 `tools/`）、`work/`、`manifest.json`、`manifest-part2.json` 与 `ucode.elf`。`manifest*.json` 记录每个文件的原路径、sha256 和 git blob。恢复口径见 `acceptance/records/2026-11-24-legacy-entrypoint-cleanup.md#恢复口径`。多个 work 用 `rl_exp/out/archive/pre-refactor/...` 路径引用其中的旧 work 与旧脚本，解压后这些路径仍成立。

## 掌足母本包 `rl_exp-palm-spatial-retired-20261202.zip`

`rl_exp/lizard2_palm_spatial/` 的归档，原先入库，2026-12-02 随 `rl_exp/` 一并移除，共 37 个文件、6,330,674 字节：1 个 `lizard2_palm_spatial.urdf` 加 36 个 `.obj` 网格（`meshes/collision` 与 `meshes/visual` 各 18 个）。解压到仓根即复原 `rl_exp/lizard2_palm_spatial/`。

- 它是旧单轴掌足机体的母本，包含 wrist/ankle 脚板网格。正式资产 `robots/lizard2/round_feet/assets` 自成一体，现役训评不引用它。
- 它只喂圆足球足生成链（`tools/diagnose/lizard2_round_feet.py`、圆足 Blender 导出脚本、6 条 URDF builder 用例）。这条链已于同日退网，脚本只在 git 历史（删除前提交）里。
- 打包后核对过：`testzip` 通过，37 个文件的大小与 CRC32 与原件逐个一致；少放一个文件的副本比对变红。
- zip 不入库。原文件在 git 历史里仍可取，zip 是离线副本。
