---
id: retire-eval-protocols-v1-v4
title: 评测协议只留 v5，退网 v1~v4 并切默认
scope: evaluation/eval.py, evaluation/evaluate.py, evaluation/video_matrix.py, evaluation/metrics.py, evaluation/protocols/, evaluation/results/locomotion_eval_v3/, tests/test_terrain_geometry.py, tests/test_eval_frame_v2.py, README.md, .codemaker/skills/tool/isaaclab-task-creator/SKILL.md
status: proposed
landing: README.md
next: 等用户审核并回答「待决」三项。通过前不改文件、不搬数据。
close_when: 默认协议为 v5；protocols/ 只剩 v5；相关离线测试全绿；现役代码和文档无 v1~v4 引用；v5 nominal 真跑 15 s 之后各段有数据。
---

## 起因

v5 已是现役，但默认值、README 和 skill 仍指向 v3。2026-12-04 按 README 跑了 v3 nominal：72 个 env 在 step 约 700 因出界触发 `base_contact`，15 s 后三段缺测，结果不可用。v3 外圈 5 m，v5 外圈 30 m。只要 v3 留在默认位，这个坑会重复出现。

## 已读事实

- 写死 v3 的位置：`evaluation/eval.py:50`、`evaluation/evaluate.py:105,180`、`evaluation/video_matrix.py:254`、`README.md:8`、`.codemaker/skills/tool/isaaclab-task-creator/SKILL.md:31`。过时注释：`evaluation/eval.py:315`、`evaluation/metrics.py:110`（「current protocol is v3」）。
- `evaluate.py:21` 的 `PROTOCOLS` 扫 `protocols/*.yaml`，所以 v5 已可选，删文件后 `evaluate` 入口会被 argparse `choices` 拒绝。`eval.py:50` 的 `--protocol` 无 `choices`，对不存在文件的行为未核。
- `protocol_anchors.json` 原与磁盘双向强制，删 yaml 须同步删条目。该表及其三条测试已在 `prune-guard-tests` 中整体删除，本方案不再涉及锚点表。
- 依赖 v3/v4 的测试：
  - `tests/test_terrain_geometry.py:183-195`：v3 与 v2 逐字段对比。
  - `tests/test_terrain_geometry.py:353-363`：`prepare("locomotion_eval_v3")`，断言无 headings 协议 `num_envs==72` 且 `reset_base` 为 uniform。v5 有 headings，不能直接换名。
  - `tests/test_terrain_geometry.py:39,160`：`_V3_EVIDENCE` 读 `evaluation/results/locomotion_eval_v3/provenance-v7-20261104-161257/.../terrain/geometry.json` 做重算核对。
  - `tests/test_eval_frame_v2.py:173-202`：读 v4 的 `suite_expected` 做完整性检查，并断言 v3 无 `suite_expected`；第 77 行为调用点。
- `evaluation/results/` 下只有 `locomotion_eval_v3/` 一个目录。
- `work/eval-terrain-selection.md` 状态 in-progress，scope 与本方案重叠（`eval.py`、`evaluate.py`、`video_matrix.py`、`protocols/`、tests、README），其验证项「v3 不动」（第 88 行）与本方案冲突。

## 方案

1. 默认切 v5：改上述 5 处默认和 2 处过时注释。README 第 8 行同步。
2. 删 `locomotion_eval_v1~v4.yaml`，v5 文件字节不动。
3. 测试：
   - 删 `test_protocol_v3_differs_from_v2_only_where_it_says`，两个被比对象都退网。
   - `prepare("locomotion_eval_v3")` 段见待决 2。
   - `test_eval_frame_v2.py` 的 v4 指纹检查改读 v5。能否通过取决于 v5 `geometry_env` 与 `_FROZEN_ENV` 是否一致，未核，动手时先读。同时删对 v3 的断言和提示文案。
   - `_V3_EVIDENCE` 见待决 1。
4. 不改 `acceptance/records/` 里的 v3 引用，它们是历史记录。不动任何 Run 自己的 `evaluation/` 产物，包括本 Run 里已有的 v3 目录。
5. 与 `work/eval-terrain-selection.md` 合并或排序：动手前确认它已收尾，并查 `git status`，避免覆盖该项的未提交改动。

## 待决

1. `evaluation/results/locomotion_eval_v3/` 怎么处理：
   - a. `git rm`，历史可取回。`_V3_EVIDENCE` 测试随之删除或换夹具。
   - b. 移到本机 `archive/*.zip`（不入库），同上。
   - c. 只把 `geometry.json` 留作测试夹具，需要点名批准新目录，且路径要写进 `ALLOW_NEW_DIRS`。
2. 「无 headings 协议自旋 yaw 0」的覆盖：删掉，或用 v5 去掉 `headings` 的内存副本构造。后者保留覆盖，代价是多一段测试代码。
3. 是否在删除前给当前 HEAD 打 tag（如 `pre-protocol-retire`），作为 v1~v4 的恢复点。

## 风险

- v3 下的全部基线数字作废，v5 下目前只有 robust 的评测，没有 nominal，旧 Run 对比要重跑。
- 默认列从 v3 的全部 9 列变成 v5 的仅 flat，`--terrains all` 才是全部，行为变化要在 README 写清。
- 原「新协议相对前版只许动声明字段」的纪律测试随 v2/v3 对比一起消失，之后升 v6 没有同类检查。是否补一条 v6 对 v5 的同类测试，留到升版时再定。
- 老 Run 的 `provenance.json` 或工具链是否按协议名回读 v3 文件，未核。动手前 `grep` `locomotion/`、`tools/`、`evaluation/` 里读协议文件名的代码。

## 验证

- 已做：只删 v3 yaml、未改锚点表时，`tests/test_eval_frame_v2.py` 因「锚点在表不在盘」失败，改表后通过。锚点表及其测试后续已删，此项不再复跑。
- 按各测试现有方式跑 `tests/test_eval_frame_v2.py`、`tests/test_terrain_geometry.py`、`tests/test_experiment_wiring.py`，全绿。
- 残留检查：对 `evaluation/`、`tests/`、`tools/`、`README.md`、`.codemaker/` 搜 `locomotion_eval_v[1-4]|Locomotion-Eval-v[1-4]`，现役代码和文档应为零。`evaluation/components/recovery.py:8` 的 v1 注释属历史描述，另行裁定。
- 真跑（需用户同意，此前选了暂不重跑）：`.\\eval.cmd --ckpt runs\\2026-12-01_17-40-45_71ba4831\\model_5999.pt --mode nominal --terrains all`，不带 `--protocol`。预期 `eval.json` 的 `protocol` 为 `Locomotion-Eval-v5`，15 s 之后各段 `valid_steps` 大于 0，`early_terminations` 只剩台阶与缝类失败。
