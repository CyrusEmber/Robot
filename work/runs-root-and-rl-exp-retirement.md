---
id: runs-root-and-rl-exp-retirement
title: 训练输出根迁到仓根 runs/，rl_exp/out 与 palm 压缩归档，rl_exp 整体退网
scope: locomotion, .gitignore, .gitattributes, README.md, AGENTS.md, .codemaker/skills, work, archive, tests, tools/diagnose
status: open
landing: locomotion/train.py, .gitignore, .gitattributes, README.md, AGENTS.md, archive/rl_exp-out-retired-20261202.md, .codemaker/skills/tool, tests/test_experiment_wiring.py, tests/test_lizard2_round_feet.py, tests/test_lizard2_round_feet_probe.py, tools/diagnose/lizard2_round_feet_probe.py, work/lizard2-round-feet.md, work/lizard2-leg-drive-calibration.md
next: 步骤 0–9 与脚本迁移已提交推送（b7044a9、835be2c、b54801a、6056489）。方案 B 已获批、执行并推送（68325e8）：palm 已入 archive/rl_exp-palm-spatial-retired-20261202.zip 并删原件，rl_exp/ 已消失；生成链、导出脚本、URDF 用例已删，probe 自带 FEET；test_v7_experiment.py 已改名 test_experiment_wiring.py；全套 pytest 53 passed。接口签名两个用例经破坏验证（%TEMP%\rf_mut\sig_before.json）互有独有检出：req_list_len、obs_ids_list 只被 test_signature_rejects_same_width_reorder 抓，sig_width、obs_func_prefix 只被 legacy sidecar 用例抓，不是重复，不合并不删；另有 req_missing_key、req_unexpected、obs_names_none 三个变异体无任何用例变红，是既有覆盖缺口，另立事项，不在本方案内补。传感器预设两处按函数分属 bind_head_ground_to_terrain 与 flat_v7 默认值，不重叠，保留。剩：提交本计划文档、核对 close_when、清 %TEMP%\rf_mut。
close_when: 新上下文核验 runs/ 为 train 默认根、rl_exp/ 整体不存在、介绍文档覆盖三个 zip 的全部内容、pytest -q tests 全绿（53 passed，1 条 sim 用例按配置排除；退网前 60 passed 含已删的 6 条 URDF 用例与 1 条字节钉）、两个在办 work 已指向介绍文档、AGENTS.md 含大改动先出 work 的红线；有缺口不关闭。
evidence: acceptance/records/2026-11-27-layout-migration.md, acceptance/records/2026-11-24-legacy-entrypoint-cleanup.md
---

## 目标

train 输出放仓根 `runs/`；eval 默认写在 ckpt 旁（`evaluation/eval.py:69`、`evaluation/evaluate.py:50`），随 Run 落位，不另设。`rl_exp/out/` 压进仓内 zip 后删除；zip 不入库，入库一份介绍文档，说明 zip 里有什么、各管什么。~~`rl_exp/lizard2_palm_spatial/` 与圆足导出链 5 个脚本原样保留，见下节。~~ 此句已作废：用户 2026-12-02 判定 palm 过时，经方案 B（见下）palm 入 zip 退网，生成链、导出脚本与 URDF 用例一并删除，`rl_exp/` 整体消失。

## 方案变更：5 个脚本与 palm 不能退网（2026-12-02 核实；已被下文方案 B 取代，仅留作决策记录）

> 2026-12-02 更新：本节「不能退网」的前提是 palm 与生成链仍有活消费者。用户判定 palm 过时后，方案 B 把这条链连同消费者一并退网：生成链、两个 Blender 脚本、6 条 URDF 用例、builder 字节钉已删，`lizard2_round_feet_probe.py` 自带 `FEET`，palm 入 `archive/rl_exp-palm-spatial-retired-20261202.zip`。下表是退网前的依赖实测，不再代表现状。

原「已定」第 3 条（脚本放入 zip 并退网）撤销。证据（grep 与读源码实测）：

| 对象 | 活消费者 |
|---|---|
| `tools/diagnose/lizard2_round_feet.py` | `tests/test_lizard2_round_feet.py:19` 导入 `SOURCE`、`build_tree`、`locate`、`validate_tree`，第 22 行导入时即 `locate(_SOURCE)`，第 197–254 行多处 `ET.parse(SOURCE)`；`lizard2_round_feet_probe.py:21` 导入 `FEET`；`blender/scripts/lizard2_round_feet_export.py:26` 导入多项 |
| palm URDF（即该测试的 `SOURCE`） | 上一行的测试夹具；退网后测试在导入或首次解析时失败 |
| `blender/scripts/lizard2_round_feet_export.py`、`lizard2_round_feet_candidate.py` | `tests/test_lizard2_round_feet.py:31,34` 做 AST 解析和 sha256 比对（`MOVED_BUILDER_SHA`）；export 在第 29 行导入 candidate |
| `tools/diagnose/lizard2_round_support_geometry.py` | `lizard2_leg_drive_baseline.py:432,665`、`lizard2_support_combinations.py:122` 导入；baseline 以正式资产路径调用 `support.run`，不依赖其 `rl_exp/out` 默认值 |
| `tools/diagnose/lizard2_two_axis_convert.py` | `lizard2_round_feet_usd.py:341` 的绑定列表（仅 `--export_dir` 模式；`bind` 对缺失文件的行为我没读，未验证）；`README.md:37` 链接 |

另：`lizard2_support_combinations.py:446,452` 的默认值指向已不存在的路径，是既有悬空引用，与本次迁移无关，不在本方案内修。

**关键设计**：`candidate.py` 的字节被 `MOVED_BUILDER_SHA` 与测试绑定，改它的 `rl_exp/out` 路径守卫会连带破坏测试。所以 5 个脚本与 palm 一律不改。归档后它们的输出守卫暂时不可满足，恢复路径是把 zip 解压回仓根，`rl_exp/out/` 即复原，脚本无需改动。

## 已定（用户 2026-12-02）

1. 归档 zip 放仓内 `archive/`，不入库（gitignore）。
2. 入库 `archive/rl_exp-out-retired-20261202.md`：给人看的介绍，按目录说明内容和功能，不是完整性校验清单，不记 sha256。
3. 两个 Run 留在 `runs/`，不移回。

## 已先动手、未经审核的改动（已提交，见 b7044a9）

`locomotion/train.py:23` 默认根改 `runs/`；`.gitignore` 加 `/runs/`；两个 Run 已移入 `runs/`；`README.md` 第 7、10 行与 3 个 `SKILL.md`（pretrain-check、task-creator、train-probe）的路径串已改。已提交推送，全套 pytest 通过。

## 待做（步骤 0–9 已全部完成并推送；下列原文保留作记录）

0. **只读前置核验与基线**：第二个 Run 的 `provenance.json`（此前只看了第一个）；`out/` 下 json 与两个 Run 记录里搜 `rl_exp`，有命中则不改旧记录；列出 `out/` 顶层各目录并统计文件数与总字节，数据很大先告知；先跑一遍 `pytest -q tests/test_lizard2_round_feet.py tests/test_lizard2_leg_drive_baseline.py tests/test_lizard2_leg_drive_protocol.py`，记录当前通过与失败作基线，退网前已失败的不算回归。
1. **建 zip**：`archive/rl_exp-out-retired-20261202.zip`，含整个 `rl_exp/out/`（含 `archive/pre-refactor` 与两个旧 zip），zip 内保持原仓库相对路径。
2. **写介绍** `archive/rl_exp-out-retired-20261202.md`：头部写日期、zip 文件名、退网前 HEAD 提交、解压方式（解压到仓根即复原原路径）。正文每个顶层目录一行：内容、功能、被哪个 work 或验收记录引用。已知的有 `archive/pre-refactor`（退网树本地归档）、`lizard2_round_feet`（圆足骨架与导出候选）、两份上游 `.blend`。其余目录写之前先看内容，不凭名字猜功能；不逐文件列。
3. **验 zip**：`testzip` 通过，zip 内文件数与总字节等于原件。副本里少放一个文件，确认比对变红；副本放 `%TEMP%`，跑完删。过了才进下一步。
4. **删原件**：磁盘上删 `rl_exp/out/`（未入库，无 git 操作）。`rl_exp/lizard2_palm_spatial/`、5 个脚本、`.gitattributes` 均不动。
5. **`.gitignore`**：加 `/archive/*.zip`。保留 `rl_exp/out/` 行，否则 zip 解压恢复后 `out/` 会变成未跟踪文件。`git check-ignore -v` 确认 zip 被忽略、介绍文档不被忽略。
6. **文档与在办事项**：
   - `README.md` 第 10 行改写：`rl_exp/` 只剩 `lizard2_palm_spatial/`，它是 `tools/diagnose/lizard2_round_feet.py` 与其测试的上游源件，不可退网；第 41 行指向 zip 与介绍文档；加一行总对照：旧 `rl_exp/out/...` 现在位于 zip 内同相对路径。`isaaclab-asset-pipeline/SKILL.md:69` 同步。
   - `work/lizard2-round-feet.md`、`work/lizard2-leg-drive-calibration.md` 里的 `rl_exp/out/...` 引用：各加一句指向介绍文档。这两项是在办事项，不能留悬空。
   - 验收记录是历史散文，不改，zip 内路径不变仍可定位。
7. **验证**：重跑步骤 0 的 pytest，结果须与基线一致；`.\train.cmd --exp experiments/lizard2/flat_v7.py --num-envs 4 --max-iterations 1 --viz none`，确认 Run 落 `runs/`，冒烟产物跑完即删；grep 仓内无新增的 `rl_exp/out` 活引用（5 个脚本的输出路径守卫、历史记录、`evaluation/results` 的 record.json、`setup.bat` 的 rl_exp.pth 旧名除外）。
8. **最后改 `AGENTS.md`**：
   - 第 7 行的 `rl_exp/out/` 规则改为：训练 Run 在 `runs/`，诊断产物在 `runs/diagnose/<事项>/`，二者不入库；`rl_exp/out/` 已归档，只读不新增；临时文件仍只用 `%TEMP%`；保留失败现场不按日期自动删。
   - 新增红线：改动大的方案必须先在 `work/` 出 `<id>.md` 交用户审核，通过前不改文件、不搬数据。大 = 满足任一：跨多个文件或目录；搬移、归档、删除数据或目录；改默认路径、CLI 或 API；退网代码或入库源件。单文件、无 API 变化的小改动沿用原豁免。
9. **提交分三次**，只 add 明确归属的文件，可单独回退：① runs 根与文档（含已改部分）；② 归档介绍文档、`.gitignore`、两个在办 work；③ `AGENTS.md`。回滚是回退对应提交，加解压 zip。

## 补充方案：测试专属脚本迁入 tests，测试按主题精简（2026-12-02；脚本迁移已提交 b54801a，随后被方案 B 取代而整体退网）

> 实际结果：两个 Blender 脚本先迁入 `tests/round_feet_provenance/`（b54801a），随后方案 B 判定其不能端到端运行而删除（68325e8）；probe 校验 5 条已拆入 `tests/test_lizard2_round_feet_probe.py` 且保留；URDF builder 6 条与字节钉随生成链删除。下文是迁移当时的判断，表中「留」「本轮不动」均已作废。

**迁移判据**：只被测试引用才迁；有工具或其他脚本消费者的留原位。

| 对象 | 结论 | 依据 |
|---|---|---|
| `blender/scripts/lizard2_round_feet_candidate.py`、`lizard2_round_feet_export.py` | 迁入 `tests/round_feet_provenance/` | 仅 `tests/test_lizard2_round_feet.py:31,34` 比字节；export 同目录导入 candidate，随迁成立 |
| `tools/diagnose/lizard2_round_feet.py` | 留 | probe、export、测试共用，probe 又被 leg_drive_protocol 与 shank_use_probe 用 |
| `tools/diagnose/lizard2_round_support_geometry.py` | 留 | leg_drive_baseline、support_combinations 活用 |
| `tools/diagnose/lizard2_two_axis_convert.py` | 留 | `lizard2_round_feet_usd.py:341` 绑定列表（缺文件记入 `binding_failures`）、`README.md:37` |
| palm URDF | 本轮不动，`rl_exp/` 仍剩它 | `validate_tree` 硬断言 26 个活动关节，换不成小夹具；搬家须同步 `.gitattributes:28,30`；`locate()` 回退目录在 `rl_exp/out` 内。想让 rl_exp 消失另出 work |

**迁移做法**：两脚本在 `ROOT = Path(__file__).resolve().parents[2]`，`tests/round_feet_provenance/` 深度与 `blender/scripts/` 相同，仓根不变、字节不变，`MOVED_BUILDER_SHA` 不改。文件名非 `test_*`，pytest 不收集。测试里的 `scripts` 路径常量改一处；`work/lizard2-round-feet.md` 的 landing 与文件表同步。用 `git mv` 保留历史。

**迁移前置（步骤 0 追加）**：grep 旧 Run、`rl_exp/out` 的 json 与验收记录里有无按路径绑定 `blender/scripts/lizard2_round_feet_*`；有命中则迁移后旧产物重审会红，须先告知再定。

**测试分类（61 条 `def test_`）**

| 类别 | 文件（条数） | 守什么 |
|---|---|---|
| 评测契约 | `eval_frame_v2`(8)、`eval_record`(4)、`recovery_parity`(1)、`terrain_map`(8)、`terrain_geometry`(9) | 套件锁与协议指纹、记录摘要、恢复时间、列切分、地形哈希、录像矩阵 |
| 训评接线 | `v7_experiment`(11) | 实验绑定、接口签名、漂移校验、train 失败退出、find_python、换机体 |
| 架构边界 | `dependency_direction`(1) | core 不导入 evaluation 与 tools |
| 腿驱动校准 | `leg_drive_baseline`(4)、`leg_drive_protocol`(1) | 固定根基线与协议离线检查 |
| 圆足 | `round_feet`(14) | 混 5 个主题，下拆 |

`test_lizard2_round_feet.py` 拆分：
- builder 字节钉 1 条：随脚本，放 `tests/round_feet_provenance/`。
- probe 校验函数 5 条（`check_columns`、`check_reset_rows`、`check_interface`）：拆为 `tests/test_lizard2_round_feet_probe.py`。
- URDF builder 6 条（2026-12-02 实数，原写 7 条有误）：已搬入 `tests/test_lizard2_round_feet_urdf.py`，代码原样，未合并；elbow 相关 4 条是否并 2 条，待破坏验证后另定。
- usd 审计退出码 1 条：保留。
- 活任务传感器预设 1 条：与 `test_terrain_geometry.py:378-458`、`test_v7_experiment.py:455` 查同一 `head_ground_contact`，疑似重叠；这两处我没读全文，合并前先读，不预设结论。

**精简验证口径**：合并或删除任何用例前，先对被测函数做破坏（改坏一处逻辑），记录变红的用例集合；合并后同样破坏，变红集合必须一致。只看全绿不算数。步骤 0 的基线 pytest 先跑，退网前已失败的不算回归。

**对原步骤的影响**：步骤 4、6 中「5 个脚本不动」改为「3 个不动，2 个 Blender 脚本迁入 tests」；`close_when` 的「5 个脚本相关测试」同步改。

## 方案 B：删 palm 与过时生成链，收束测试（2026-12-02，用户已批准，已执行并推送 68325e8）

**判断**：palm 是旧单轴掌足母本，正式资产 `robots/lizard2/round_feet/assets` 已自成一体，现役训评不引用。它只喂 `tools/diagnose/lizard2_round_feet.py` 的生成链（`SOURCE`、`build_tree`、`validate_tree`、`preview`、`generate`、`locate`、`ARCHIVE`）。这条链的消费者本身已是死的：

| 消费者 | 现状（grep 实测） |
|---|---|
| `tests/round_feet_provenance/lizard2_round_feet_export.py` | 导入 `SOURCE, FEET, build_tree, locate, validate_tree`；它引用的两份上游 blend 打包前就不存在，输出守卫又要求 `rl_exp/out`，已不能端到端运行 |
| `tests/test_lizard2_round_feet_urdf.py`（6 条） | 仅为这条链而存在，夹具即 palm |
| `tests/test_lizard2_round_feet.py` 的 builder 字节钉 | 只为守上一行脚本的字节 |
| `tools/diagnose/lizard2_round_feet_probe.py:21` | 只导入 `FEET`，可在 probe 内自带 |

**做法**（每步可回退，旧内容留在 git 历史与新 zip）
1. 把 `rl_exp/lizard2_palm_spatial/`（含 37 个 obj 与 URDF）打入新 zip `archive/rl_exp-palm-spatial-retired-20261202.zip`，核对文件数与 CRC 后删原件；介绍文档 `archive/rl_exp-out-retired-20261202.md` 加一节说明它是什么、为何退网。
2. 删 `tools/diagnose/lizard2_round_feet.py`、`tests/round_feet_provenance/`、`tests/test_lizard2_round_feet_urdf.py`，删 `tests/test_lizard2_round_feet.py` 里的 builder 字节钉；`FEET` 常量并入 probe。
3. 删 `.gitattributes:27-30` 的 palm 规则。
4. 文档同步：`README.md` 第 10、37、41 行与 pytest 命令；`isaaclab-asset-pipeline/SKILL.md` 里“唯一导出入口”那句（该入口随之退网，改为指向 git 历史）；`work/lizard2-round-feet.md` 的 landing 与文件表。验收记录是历史，不改。
5. `rl_exp/` 目录消失。

**测试收束**
- `tests/test_v7_experiment.py` 改名 `tests/test_experiment_wiring.py`（`git mv`），README 命令同步。名字是迁移前 `rl_exp/locomotion/tests/` 的遗留；现在 `experiments/` 只有一个实验，内容主要是 experiment_eval 接线、接口签名、漂移校验、train 失败退出、find_python、换机体。
- ~~重复：两个签名用例拟合并~~ 破坏验证推翻了这个判断：`test_signature_rejects_same_width_reorder` 与 `test_signature_matches_legacy_v7_sidecar_and_rejects_renamed_joint_obs` 互有独有检出（见 `next`），不是重复，保留。传感器预设：`test_live_task_resolves_native_presets` 查 `flat_v7` 默认值（`history_length == 4`、`play=False`），`test_terrain_geometry.py` 两个用例查 `bind_head_ground_to_terrain` 的 plane 与 generator 路径，函数层不同，保留。
- 验收口径：合并或删除前对被测函数做破坏，记录变红的用例集合，合并后同样破坏，集合须一致。圆足 probe 校验的基线是 `%TEMP%\rf_mut\before2.json`，签名的是 `sig_before.json`，均在清理 `%TEMP%\rf_mut` 时一并删除。

**未验证**：我没读完 `test_terrain_geometry.py` 全文；probe 校验函数若还被其他脚本导入，须先 grep 再删；导出脚本的验收记录是否要求保留脚本字节，我没逐份核。

**风险**：生成链与导出脚本此后只能从 git 历史恢复；palm 网格只在 zip 里，zip 是唯一副本。

## 风险

- zip 是 `out/` 证据的唯一副本，丢失或损坏则永久丢失，介绍文档不能还原内容。删原件前必须过步骤 3；建议你另拷一份到仓外，不强制。
- zip 被 gitignore，`git clean -fdx` 会清掉它，与 `out/` 现状同风险。
- 「rl_exp 消失」已达成（方案 B）：palm 的唯一离线副本是 `archive/rl_exp-palm-spatial-retired-20261202.zip`，原文件另在 git 历史里（68325e8 之前）可取；生成链与导出脚本也只在 git 历史。
- `runs/diagnose/<事项>/` 是新约定，原先没有；想放别处只改步骤 8 一处。
- 5 个旧脚本的 `rl_exp/out` 输出守卫仍在（`lizard2_round_support_geometry.py`、`lizard2_two_axis_convert.py` 等），归档后仓内路径不可用，解压 zip 可恢复；`lizard2_support_combinations.py:446,452` 是既有悬空默认值，不在本方案内修。

## 待决问题

1. ~~接受「rl_exp 只剩 palm，只读保留」吗？~~ 已决：用户判定 palm 过时，走方案 B，`rl_exp/` 已消失。
