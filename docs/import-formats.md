# 导入格式与兼容范围

所有例子为合成内容。适配器是格式族适配，不是客户端版本认证或云端账户爬虫。

## 推荐的标准 JSON

```json
{
  "conversations": [{
    "id": "project-start-1",
    "title": "一次项目选择",
    "messages": [
      {"id": "m1", "role": "user", "content": "我想先验证一个真实场景。", "timestamp": "2026-01-05T09:00:00+08:00"},
      {"id": "m2", "role": "assistant", "content": "可以先确定一个小目标。"}
    ]
  }]
}
```

请在同一来源内保留稳定的会话和消息标识。消息标识可以是字符串或整数，数字 0 有效。标识可省略的格式会把 null 和空白当作缺失值，按记录位置区分消息。若打算调整顺序、拆分或合并文件，请先指定稳定标识。旧版已经误合并的记录不会自动改写，可用原文件在新资料空间重新导入并核对数量。

同一次预览中，完全相同的消息只计一次。同一会话的同一消息标识对应不同内容、发言人或时间时，请检查标识或分次导入。分次导入的修改会保留为新版本。跨来源的相同文字不会自动合并。

时间相同的消息按首次写入顺序显示。时间可省略，缺失或无时区的时间不参加时期比较。

豆包、DeepSeek、千问办公等先将本人选定的会话转换成这个格式。不要把第三方或文档里的话标成用户本人的发言。

## Markdown / 文本

使用明确的英文半角冒号发言边界，也支持 `用户:`、`助手:`：

```text
User: 我这次想先做一个可使用的小版本。
Assistant: 你可以先选一个场景。
User: 我愿意先找两个人试用。
```

没有边界标记的文本会显示待确认警告，不进入分析。建议转成带稳定 ID 的标准 JSON，避免文件改名引入新的资料身份。

## JSONL 格式族

- **Codex**：`session_meta.payload.id` 表示会话；`response_item.payload.type=message`，`role` 和 `content[{type:input_text|output_text,text}]` 为正文。存在规范消息轨道时不用 event_msg 重复计数；纯事件记录支持 user_message/agent_message。
- **Claude Code**：记录 `type=user|assistant`、`sessionId`、`uuid`、`message.role/content`；content 可为文本或 text 块。工具结果、isMeta、isCompactSummary 不作为本人经历。
- **WorkBuddy**：`type=message`，role/content 可在顶层或 message 内。没有可辨识文本的记录不纳入。
- **ChatGPT** 使用官方 `conversations.json` 列表中的会话 id、mapping 和 current_node。只沿选中节点回溯父链。引用缺失节点或出现循环时，预览会停止，避免用残缺分支覆盖历史。
- **Claude 网页** 使用官方列表中的 uuid、name 和 chat_messages。每条消息包含 sender（human/assistant）、text 或文本 content、created_at。

两种网页导出按完整快照处理。缺少会话标识，或者一次预览包含同一会话的多个不同快照时，请重新选择文件。切换分支后，未选中的发言退出当前列表，已有历史版本仍可回查。删除会话后，请重新预览该资料空间中尚未确认的导入。

ZIP 中仅解析受支持的文本扩展名。官方网页导出只选择 `conversations.json`；附件、HTML、图片不解析。解析器不跟随 ZIP 链接，也不会把文件解压到用户目录。

测试格式的可执行示例见 `tests/test_sources.py`，标准输入与安全边界见 `tests/test_ingest.py`。平台导出字段可能变化；遇到未知结构请提供最小合成样例，切勿提交真实私聊。
