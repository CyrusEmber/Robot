---
id: new-dir-gate-and-eval-output
title: 评测输出目录带 mode、限制 --output-dir、新建目录提交闸门、清理 runs/diagnose
scope: AGENTS.md, evaluation/eval.py, evaluation/evaluate.py, evaluation/experiment_eval.py, hooks/pre-commit, tools/verify/check_new_dirs.py, tests/
status: done
landing: AGENTS.md
next: 已关闭。9eecb92、4a0593e 已推送；验证 10 已跑：pytest -m sim tests/test_experiment_wiring.py::test_one_ppo_update_and_reload 通过（2026-12-04，111 s），去掉 --output-dir 后默认目录 <run>/evaluation/*_robust_*/metrics 唯一匹配且 eval.json 可读；nominal 重跑落在 2026-12-04_14-45-09_nominal_eab7bad7，目录名 mode 与 eval.json 的 mode 一致，metrics/ 与 video/ 俱在。
close_when: runs/diagnose 已清；评测默认目录名带 mode 且越界 --output-dir 被拒；新建目录提交闸门有破坏测试并通过；AGENTS.md 无 runs/diagnose 条文。
---

## 起因

`runs/diagnose/v5-flat-nominal-5999` 是 agent 手传 `--output-dir` 建出来的，绕过了评测默认落点 `<ckpt 目录>/evaluation/`。`runs/diagnose` 只在 `AGENTS.md:7` 出现，README 和代码都不引用。

## 已读事实

- `evaluation/eval.py:71`：不传 `--output-dir` 时落 `<ckpt 目录>/evaluation/<8位id>/metrics`，目录名不含 mode、不含时间戳。实测：不传参数的 robust 重跑落在 `evaluation/41a8bfb8/metrics`。
- `evaluation/evaluate.py:95`：落 `<ckpt 目录>/evaluation/<时间戳>_<8位id>`，下分 `metrics/`、`video/`，也不含 mode；`:109` 把自己算的 `metrics_dir` 传给 `eval.py`，这是 `--output-dir` 唯一必要的调用方。
- 同一个 Run 的 `evaluation/` 下因此有两种命名并存：`<id>` 与 `<时间戳>_<id>`。
- `tests/test_experiment_wiring.py:153` 也手传 `--output-dir`，值是 `tmp_path/metrics`，不在 ckpt 的 `evaluation/` 下，校验落地后必须改。
- `hooks/pre-commit` 现在只有 `git diff --cached --check`；`.git/config` 的 `core.hooksPath = hooks`，钩子本机生效。
- `.gitignore` 含 `/runs/`：`runs/` 下的任何新目录对 git 不可见。
- `tools/diagnose/` 是可复读诊断脚本目录，与 `runs/diagnose/` 无关，不动。

## 已定（用户）

1. `AGENTS.md` 只删 `runs/diagnose/<事项>/` 一句，以及 诊断输出和日志按事项组织……不按日期自动删除 一句。第 11 行四步管线里的评测保留。（审核后调整：整句删会连带丢掉“禁止覆盖已有产物”“保留失败现场”两条通用规则，方案 1 改为只删 `runs/diagnose` 相关半句并补落点，措辞待用户确认。）
2. 新建目录闸门的放行由用户判断。落法（待确认）：技术上仍用环境变量 `ALLOW_NEW_DIRS=<目录1>,<目录2>` 逐个点名；agent 不得自行设置，只有用户在对话里明确点名同意某个目录后才设，提交说明写明批准的目录。不用已跟踪的白名单文件。
3. v5 flat nominal 指标不保留，删 `runs/diagnose/` 后用标准入口重跑，结果落进 Run 自己的 `evaluation/`。

## 方案

### 1. AGENTS.md

不整句删。第 7 行的第二句除 `runs/diagnose/<事项>/` 外，还含 "禁止覆盖已有产物" 和 "保留失败现场和未核定证据，不按日期自动删除"，这两条不只管 `runs/diagnose`，整句删会连带丢掉。改法：

- 删 `诊断产物在 runs/diagnose/<事项>/` 这半句，保留 `runs/` 只放训练 Run，`rl_exp/out/` 归档、`tools/diagnose/` 的表述不动。
- 第二句去掉 "按事项组织，同一事项的运行或重试可共用目录"，保留 "禁止覆盖已有产物；保留失败现场和未核定证据，不按日期自动删除"，并补落点：一次性诊断用 `%TEMP%`，要留证据的写进 `acceptance/records/`；评测只走标准入口，产物落 Run 自己的 `evaluation/`，不手传输出目录。
- 这比已定第 1 条删得少，改动后的措辞请用户在 review 时确认。

### 2. 清理 runs/diagnose

删除 `runs/diagnose/` 整个目录（`verify-v3-unchanged`、`v5-flat-nominal-5999`）。删前用 `dir /AL` 确认无 junction，只删该目录。`verify-v3-unchanged` 是 `eval-terrain-selection` 验证第 1 条的验收证据，删后不可找回，用户已知并同意。

### 3. 评测输出目录

- 目录名带 mode：`evaluate.py` 与 `eval.py` 默认都落 `evaluation/<时间戳>_<mode>_<8位id>/`，`eval.py` 默认再加 `/metrics`。命名放 `evaluation/experiment_eval.py` 一个函数，两处共用，不各写一份。这同时消除两种命名并存。
- 限制 `--output-dir`：`eval.py` 在 `parse_args` 后、启动仿真前校验，不通过即 `SystemExit`。两侧先 `resolve()`，再要求路径正好是 `<ckpt 目录>/evaluation/<评测目录>/metrics`，其中 `<评测目录>` 整段匹配命名函数的格式（`^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_<mode>_[0-9a-f]{8}$`，`<mode>` 取本次 `--mode`），不做子串匹配，避免 `foo_robust_bar` 蒙混。正则由命名函数同模块导出，不另写一份。帮助文本沿用 `eval.py:49` 的 `argparse.SUPPRESS` 写法隐藏，只给 `evaluate.py` 使用。
- 旧评测目录不改名、不搬。
- `tests/test_experiment_wiring.py:136` 的用例带 `@pytest.mark.sim`，默认 `-m "not sim"` 会跳过，验证要显式 `pytest -m sim`，且需要 Isaac Sim。该用例直接去掉 `:153` 的 `--output-dir`，改读默认目录 `<run>/evaluation/*_robust_*/metrics/eval.json`（glob 取唯一匹配），顺便测到默认落点；比改成合规路径多覆盖一层。
- 命名函数与上面的目录名正则放在能离线导入的位置。`evaluation/experiment_eval.py:14-16` 顶部有 `from locomotion.env import ...`、`from locomotion.run import ...`，是否拖入 isaaclab/torch 未核（`locomotion/env.py` 无顶层 isaaclab/torch/omni/isaacsim 导入，但 `locomotion.run` 未读）。动手前用 `paths.yaml` 的解释器离线 `import evaluation.experiment_eval` 验证；不行就把纯函数与正则放进轻量新模块，不为此新增目录。

### 4. 新建目录提交闸门

- 新增 `tools/verify/check_new_dirs.py`（落在已有目录），只用标准库。`hooks/pre-commit` 现为 `exec git diff --cached --check`，`exec` 会替换 shell，后面追加的行永远不跑。改法：去掉 `exec`，写成 `git diff --cached --check || exit 1`，下一行 `python tools/verify/check_new_dirs.py || exit 1`，失败码向上传播。动手前核实钩子环境里 `python` 可用。
- 读 git 输出一律加 `-z`（`git diff --cached --name-status -z --diff-filter=AR`），否则中文路径被 quotepath 转义，判定错乱。
- 判定：取暂存区新增和重命名后的路径（`--diff-filter=AR`），逐级检查其父目录在 `HEAD` 中是否已有已跟踪文件；没有即新目录，退出 1 并列出目录。`HEAD` 不存在时跳过。
- 放行见已定第 2 条。`ALLOW_NEW_DIRS` 逗号分隔，比对前统一为正斜杠并去尾斜杠，只接受精确路径，不接受通配；写 `a/*` 视为未放行。

## 执行顺序

1. 用户确认放行落法。
2. 第 3 项代码与测试（含破坏测试）。
3. 第 4 项闸门与测试（临时仓在 `%TEMP%`，跑完清理）。
4. 改 AGENTS.md。
5. 删 `runs/diagnose/`。删前在 `work/eval-terrain-selection.md` 验证段记一行：`verify-v3-unchanged` 已按用户决定删除（日期、原路径），避免日后找不到证据。该文档里目前查不到这个目录名，记录时一并写明它对应哪条验证。
6. 用标准入口重跑 nominal，确认落在带 mode 的 `evaluation/` 目录。
7. 提交，按 git-auto-sync 逐路径暂存；闸门本身是新文件，提交时不新增目录。

本张先于 `eval-video-protocol-align` 执行：视频方案里的 `video/` 随评测目录命名，依赖本张的命名函数。

## 隐藏缺陷与限制

1. **这个闸门拦不住本次事故。** `runs/` 被忽略，`runs/diagnose` 对 git 不可见，pre-commit 看不到。本次事故真正的防线是第 3 项的 `--output-dir` 校验。第 4 项只管入库的目录。
2. **环境变量放行不是技术隔离。** agent 自己也能设变量，它只提供一次明确的拦截和提交说明里的留痕，真正的批准靠对话里的显式同意。
3. **钩子只在本机生效。** `core.hooksPath` 在 `.git/config`，不随仓库走；`--no-verify` 可绕过，AGENTS 与 git-auto-sync 已禁止，但没有技术手段阻止。
4. **`--output-dir` 校验可被改代码绕开。** 它挡的是手滑，不是恶意。
5. **目录改名是默认路径变化。** 依赖旧目录名格式的脚本、记录里的路径会对不上；动手前需 grep `evaluation/` 下的路径拼接和测试。
6. 目录名里的 mode 与 `eval.json` 里的 `mode` 字段是两处来源，要保证同源。

## 验证

新闸门（临时 git 仓，用 `%TEMP%`，跑完清理）：

1. 在新目录加文件 → 钩子退出 1，并点名该目录。
2. 同样改动设 `ALLOW_NEW_DIRS=<该目录>` → 通过。
3. 在已有目录加文件 → 通过。
4. 重命名文件进新目录 → 退出 1。
5. `a/b/c`，其中 `a` 已存在 → 点名 `a/b`。
6. 破坏测试：把判定函数改成恒返回空，用例 1、4、5 必须失败。
6a. 钩子端到端：`%TEMP%` 临时仓用 `core.hooksPath` 指向真 `hooks/pre-commit`，在新目录加文件后真 `git commit` 被拒；再把 `hooks/pre-commit` 改回 `exec git diff --cached --check` 的旧写法，同一用例必须变成放行（证明 `exec` 吞掉了后一行）。
6b. 中文路径：新目录名含中文，退出 1 且点名的目录与实际一致，不是转义串。
6c. `ALLOW_NEW_DIRS` 只接受精确路径：写 `a/*`、尾斜杠、反斜杠写法，前者拒绝，后两者归一化后放行。

评测目录：

7. `nominal`、`robust` 默认目录名不同且都含各自 mode，`evaluate.py` 与 `eval.py` 同一函数产出。
8. `--output-dir` 指向 `%TEMP%`、`runs/diagnose`、`evaluation/foo_robust_bar/metrics`、`evaluation/<合规名>/`（少 `metrics`）、mode 与 `--mode` 不符的合规名 → 全部拒跑；指向 `evaluation/<时间戳>_robust_<8位id>/metrics`（`--mode robust`）→ 放行。校验函数离线可测，不启动仿真。
9. 破坏测试：去掉校验后用例 8 的拒绝必须变成放行。
10. 显式跑 `pytest -m sim tests/test_experiment_wiring.py::test_one_ppo_update_and_reload`（默认 `-m "not sim"` 会跳过它，需要 Isaac Sim）：去掉 `--output-dir` 后，默认目录 `<run>/evaluation/*_robust_*/metrics/eval.json` 唯一匹配且可读。再清理 `runs/diagnose` 后重跑一次 `evaluate.py`，确认 `metrics/` 与 `video/` 落在新命名目录。
10a. 命名函数与目录名正则离线可导入：用 `paths.yaml` 的解释器在无仿真环境 `import` 其所在模块，不拖入 isaaclab/torch；不满足则按方案挪进轻量模块。
10b. 目录名里的 mode 与 `eval.json` 的 `mode` 字段同源：跑完逐项比对两者一致。
