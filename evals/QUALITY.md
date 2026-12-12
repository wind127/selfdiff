# 摘录导入与冲突的离线评测

符合格式的手选摘录应获准预览，重复行只导入一次，原文、版本和 UTC 时间保留。 每次运行固定 5 个正例、5 个反例。仅评测本地输入与去重。没有发送材料给模型，也未评价真实的跨期洞察。

## 复跑

在仓库根目录使用 Python 3.10 或更新版本。使用已安装项目依赖的虚拟环境。

~~~sh
python -I -B -X utf8 evals/quality.py
~~~

[评测脚本](quality.py)输出 JSON。每个用例的 `expected` 是预先指定的判断，`actual` 是实际结果。误报指预期为假却返回真，漏报相反。异常记录为空值并计失败。全部通过时退出码为 0，有失败时为 1。若没有得到完整 JSON，请先处理环境或构建错误。

## 本轮结果

相同评测在 [原始代码](https://github.com/wind127/selfdiff/commit/fba3bb4992e21f0d5aa5721deee5e51f0314b968) 上通过 8/10，误报 0，漏报 2。修复后通过 10/10，无新增退步。按 UTC 归一化时间后比较同一消息。版本、会话、原文或真实时刻不同仍拒绝。回归测试另覆盖跨年、闰日与微秒差异。

| 用例 | 预期 | 原始结果 | 修复后 |
|---|---|---|---|
| `single` | 真 | 通过 | 通过 |
| `duplicate` | 真 | 通过 | 通过 |
| `equivalent-offset` | 真 | 漏报 | 通过 |
| `equivalent-zulu` | 真 | 漏报 | 通过 |
| `two-independent` | 真 | 通过 | 通过 |
| `version-conflict` | 假 | 通过 | 通过 |
| `content-conflict` | 假 | 通过 | 通过 |
| `conversation-conflict` | 假 | 通过 | 通过 |
| `actual-time-change` | 假 | 通过 | 通过 |
| `missing-time` | 假 | 通过 | 通过 |

表格记录本轮固定样例的结果。更换样例或判定条件时应重新采集基线。
