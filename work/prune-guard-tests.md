---
id: prune-guard-tests
title: 清理守「尺子」的测试，减少迭代阻力
scope: tests/test_eval_frame_v2.py, evaluation/protocol_anchors.json, tests/test_terrain_geometry.py, work/retire-eval-protocols-v1-v4.md, work/eval-terrain-selection.md, README.md
status: proposed
landing: README.md
next: 折中档已定（A 档 + v3 相关 + v5 指纹自比），B 档不动。等用户确认与 retire-eval-protocols-v1-v4 的排序。通过前不删测试、不改锚点表。
close_when: 所选测试已删；剩余离线 pytest 全绿，且直接运行 tests/test_eval_frame_v2.py 也通过；锚点表文件已删；现役代码和现役 work/ 文档无 protocol_anchors 引用。
---

## 起因

测试 72 条，约 50 条守评测和仓库规矩，没有一条测机器人走得稳不稳。退网 v3 时锚点表测试和 v3 对 v2 对比测试逼着改了一圈，成本落在迭代之外。

## 已读事实

- `acceptance/records/2026-10-30-gate-hit-history.md`：37 条旧闸门里只有 2 条有真实命中，且都不在现 `tests/`。其余为「未知」，该记录明说不能凭未知退役。所以删除要看消费者和代价，不能只看没命中。
- 消费者：`terrain_map` 经 `terrain_split_probe` 被 `evaluation/eval.py:610,679`、`evaluation/suites.py:246` 使用；`recovery_times` 被 `evaluation/eval.py:563` 使用；`_protocol_video_problem` 被 `evaluation/evaluate.py:165` 使用。
- `tests/test_lizard2_leg_drive_*.py` 是 `work/lizard2-leg-drive-calibration.md`（status in_progress）的 landing 文件。
- `protocol_anchors.json` 只被 `tests/test_eval_frame_v2.py` 读，没有运行时消费者。
- `pytest.ini` 默认 `-m "not sim"`。

## 分档

A. 删（折中档，已定。守的机制只剩一份冻结协议，没有运行时消费者）：
- `tests/test_eval_frame_v2.py` 的 `test_protocol_anchors_match_the_files_they_pin`、`test_every_protocol_is_anchored`、`test_an_unanchored_protocol_file_is_refused`，以及 `main()` 里 79-81 行的三处调用。`_uncovered` 辅助函数和 `tempfile` 导入随之变死代码，一并删。
- `evaluation/protocol_anchors.json`。
- `test_the_shipped_v5_protocol_is_fingerprinted_and_matches` 只删「声明比自己」半段（`compare` 加两处 `start_refusal`）。留 `suite_expected` 非空、digest 长度、`geometry_env` 覆盖 `suite_lock.ENV_FIELDS` 这半段：它能抓「新增判定字段但 v5 没补声明」，那种情况 `unknown` 永不拒跑，静默放行。
- v3 相关三项（`test_protocol_v3_differs_from_v2_only_where_it_says`、`_V3_EVIDENCE`、`prepare("locomotion_eval_v3")` 段）归 `work/retire-eval-protocols-v1-v4.md`，本方案不重复删，只排序。
- 代价：v5 阈值被悄改时不再有闸门。v5 文件头是否写了冻结未核，动手前先读。改动在 git diff 里可见，但可见不等于有人看。

B. 留（已定。有运行时消费者或事项在办，没有挡过迭代的成本证据）：
- `tests/test_terrain_map.py`（8 条）：守地形拆分记录，被 eval 路径使用。
- `tests/test_recovery_parity.py`：守向量化 `recovery_times` 与朴素实现一致，robust 评测使用。
- `tests/test_lizard2_leg_drive_baseline.py`、`tests/test_lizard2_leg_drive_protocol.py`：守诊断工具，事项未关。事项关闭时一并删。

C. 保留：
- `test_check_new_dirs.py`：AGENTS 要求的提交闸门。
- `test_experiment_wiring.py`、`test_locomotion_terms.py`、`test_experiment_urdf.py`、`test_lizard2_round_feet*.py`：守训练接线、奖励终止项和机体，直接服务迭代。
- `test_eval_record.py`、`test_eval_output_dir.py`、`test_per_env_records.py`、`test_protocol_video_check.py`、`test_shared_protocol_helpers.py`、`test_video_replay_wiring.py`、`test_terrain_geometry.py`、`test_dependency_direction.py`：各守一条现役评测或视频路径，今天刚经真跑核对，删了会失去回归保护。

## 待决

1. 与 `work/retire-eval-protocols-v1-v4.md` 的先后：两份都改 `tests/test_eval_frame_v2.py` 和锚点表。盘上 `evaluation/protocols/` 已只剩 v5，该方案状态却仍是 proposed，动手前先查 `git status` 确认是否已有未提交改动。建议先做 retire，再做本方案；或合并成一份。
2. `work/eval-terrain-selection.md` 仍 in-progress，scope 含锚点表。是否等其收尾再删表。

已定（不再待决）：B 档全留；套件锁三态测试和 v5 指纹完整性半段保留；`leg_drive` 两个等事项关闭时再删。

## 风险

- 删测试不可逆性低（git 可取回），但每删一条就少一道回归保护。评测代码以后再动时，缺陷要靠真跑才发现。
- `tests/test_eval_frame_v2.py` 删函数后要同步删 `main()` 里三处调用点，否则直接运行会报 NameError。
- `main()` 里四条 `fall_flags` 帧契约断言不是 `test_` 函数，pytest 不收集，是该文件最贴近指标的断言，不删。
- 引用锚点表的 `acceptance/records/` 是历史，不改。`work/retire-eval-protocols-v1-v4.md`、`work/eval-terrain-selection.md` 是现役计划，删表后须同步改其中的锚点表条目。

## 验证

- 动手前：读 `evaluation/protocols/locomotion_eval_v5.yaml` 文件头，确认写了冻结；跑 `git status` 确认 retire 方案和 eval-terrain-selection 没有未提交改动。
- 删前跑 `python -m pytest -q tests` 记基线通过数，删后通过数应等于基线减去已删条数（3 条整函数；v5 指纹那条只删半段，条数不变）。
- 删后直接运行 `python tests\test_eval_frame_v2.py`，应打印 `ALL_EVAL_FRAME_V2_TESTS_PASSED`。pytest 不收集 `main()` 里的帧契约断言，只跑 pytest 看不出调用点漏删。
- 删 `protocol_anchors.json` 后应无「锚点」相关失败，也无读不到文件的报错。
- 残留检查：对 `tests/`、`evaluation/`、`tools/`、`README.md`、`.codemaker/`、现役 `work/` 搜 `protocol_anchors`，应为零；`acceptance/records/` 是历史，不计。`tempfile` 导入与 `_uncovered` 删后无引用。
- 未验证：各测试单独耗时，没量过，不以耗时作删除依据。
