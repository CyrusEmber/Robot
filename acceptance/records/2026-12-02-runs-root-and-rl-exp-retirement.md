# 训练输出根迁到 runs/，rl_exp 整体退网验收

- 日期：2026-12-02
- 范围：`locomotion/train.py`、`.gitignore`、`.gitattributes`、`README.md`、`AGENTS.md`、`.codemaker/skills`、`archive/`、`tests/`、`tools/diagnose`、`work/`
- 结论：训练输出根已迁到仓根 `runs/`；`rl_exp/out/` 与 `rl_exp/lizard2_palm_spatial/` 已压缩归档到本机 `archive/*.zip`，`rl_exp/` 整体不存在。关闭时留下两项既有缺口，已各立 work。

## 提交

| 提交 | 内容 |
|---|---|
| `b7044a9` | `train.py` 默认根改 `runs/`，`.gitignore` 加 `/runs/`，两个 Run 移入，README 与 3 个 SKILL 路径串同步 |
| `835be2c`、`b54801a`、`6056489` | 归档介绍文档、`.gitignore`、在办 work 指针、测试专属脚本迁入 tests、AGENTS.md 红线（内容未逐笔回读） |
| `68325e8` | 方案 B：palm 入 zip 并删原件，生成链、导出脚本、6 条 URDF 用例与 builder 字节钉已删，`test_v7_experiment.py` 改名 `test_experiment_wiring.py` |
| `7c99746` | 计划文档入库 |

## 决策

- 用户 2026-12-02 判定 palm 过时，原定“palm 与 5 个脚本不能退网”的方案作废，改走方案 B。
- 归档 zip 放仓内 `archive/`，不入库；入库的只有介绍文档 `archive/rl_exp-out-retired-20261202.md`，不记 sha256。
- 两个 Run 留在 `runs/`。eval 默认写在 ckpt 旁，不另设根。
- AGENTS.md 新增红线：改动大的方案先在 `work/` 出 `<id>.md` 审核，通过前不改文件、不搬数据。

## 验证（均为 2026-12-02 关闭审查时实测）

- `rl_exp/` 无文件（glob）；`locomotion/train.py:23` 默认根 `runs/`。
- `E:/IsaacLab/env_isaaclab/Scripts/python.exe -m pytest -q tests`：53 passed，1 deselected（sim 用例按配置排除），2 subtests passed。退网前为 60 passed，差额是已删的 6 条 URDF 用例与 1 条字节钉。
- `git check-ignore -v`：`archive/*.zip`、`runs/` 被忽略，介绍 `.md` 不被忽略。
- 介绍文档记的退网前 HEAD `78cafbe`：存在，是当前 HEAD 的祖先。
- 三个 zip 均在 `archive/`；`%TEMP%\rf_mut` 已清。
- 接口签名两个用例经破坏验证互有独有检出：`req_list_len`、`obs_ids_list` 只被 `test_signature_rejects_same_width_reorder` 抓，`sig_width`、`obs_func_prefix` 只被 legacy sidecar 用例抓。不是重复，保留。
- 传感器预设两处用例分属 `bind_head_ground_to_terrain` 与 `flat_v7` 默认值，不重叠，保留。
- 关闭审查另发现并修了 `isaaclab-task-creator/SKILL.md` 两处旧路径 `rl_exp/<exp>.py`，改为 `experiments/<exp>.py`。

## 未做与限制

- 未重跑 `testzip`、zip 内文件数与 CRC，只信打包当时的核对记录；介绍文档里的 741、6128 文件数未复核。
- 介绍文档按目录名与文件名归纳，未逐文件读内容。“work 中无引用”等断言未复核，“覆盖全部内容”只在目录级成立。
- 冒烟训练 `train.cmd --max-iterations 1` 关闭时未重跑，依赖步骤 7 的原记录。
- 全仓 `rl_exp` grep 超 300 条被截断，验收记录里本就大量引用；“无新增活引用”只证实了 skill 一处。
- 三个 zip 是唯一离线副本，且在被忽略的 `archive/` 下，`git clean -fdx` 会清掉。palm 与生成链另在 git 历史（`68325e8` 之前）可取。大包 5.28 GB 是否另拷仓外，由用户决定。
- `tools/diagnose` 的 `rl_exp/out` 守卫与默认值悬空，见 `work/diagnose-dangling-rl-exp-defaults.md`。
- 三个无用例变红的变异体 `req_missing_key`、`req_unexpected`、`obs_names_none`，见 `work/interface-signature-mutant-gaps.md`。

## 恢复

回滚是回退对应提交，再把 zip 解压到仓根。zip 内路径保持原仓库相对路径，解压即复原。
