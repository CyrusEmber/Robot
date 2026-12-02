---
id: interface-signature-mutant-gaps
title: 接口签名用例的三个覆盖缺口
scope: tests/test_experiment_wiring.py, locomotion
status: open
landing: tests/test_experiment_wiring.py
next: 执行者先定位被测的接口签名校验函数，再对 req_missing_key、req_unexpected、obs_names_none 三种变异各补一条先失败后通过的用例；不合并现有两个签名用例。
close_when: 新上下文对被测函数逐个重做这三种破坏，确认各有至少一条用例变红，且修复前失败、修复后通过；pytest -q tests 全绿；已有两个签名用例仍保留。
evidence: acceptance/records/2026-12-02-runs-root-and-rl-exp-retirement.md
---

## 来源

`runs-root-and-rl-exp-retirement` 做接口签名用例的破坏验证时发现：下列三个变异体没有任何用例变红，是既有覆盖缺口，不是该事项引入的。

| 变异体 | 含义（按变异名推断，未回读变异脚本） |
|---|---|
| `req_missing_key` | 签名里缺少必需键 |
| `req_unexpected` | 签名里多出未声明键 |
| `obs_names_none` | 观测名为 None |

同一轮验证中，`req_list_len`、`obs_ids_list` 只被 `test_signature_rejects_same_width_reorder` 抓，`sig_width`、`obs_func_prefix` 只被 legacy sidecar 用例抓，两个用例互有独有检出，不是重复，保留。

## 限制

- 破坏验证的变异脚本与基线 `sig_before.json` 放在 `%TEMP%\rf_mut`，已随清理删除；被测函数的具体位置本文没有记录，需重新定位。
- 三个变异的含义是按名字推断，补用例前先读被测函数确认。
- 不预设这三种输入应被拒绝；若被测函数本就允许，需先定行为再定用例。

## 关闭条件

见 `close_when`。补不出有意义用例的变异体，在关闭记录里写明原因，不硬补。
