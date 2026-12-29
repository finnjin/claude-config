#!/usr/bin/env python3
"""Stop hook：本輪回覆若把「可以去查／還沒查」丟回給船長，就擋下來要求先查。

船長規則（~/.claude/CLAUDE.md）：會影響決策的證據，不准沒查就回報。
"""
import json
import re
import sys

# 「檢查」是在講程式邏輯，不是查證，排除掉
CHECK = r"(?<!檢)查"
PATTERNS = re.compile(
    r"(要的話|需要的話|要不要|如果要).{0,30}" + CHECK +
    r"|我(可以|能|再|去|來)(去|再)?" + CHECK +
    r"|要我(去|再)?" + CHECK +
    r"|要我[^。？?\n]{0,20}" + CHECK + r"[^。？?\n]{0,20}(嗎|？|\?)" +
    r"|還沒(去)?" + CHECK +
    r"|沒(有)?查(證|過|清楚)"
    r"|未查證"
    r"|(還沒|尚未|未|(?<!有)沒有?)(去|再)?確認"
)


def last_turn_text(transcript_path):
    entries = []
    with open(transcript_path, encoding="utf-8") as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    texts = []
    for entry in reversed(entries):
        message = entry.get("message") or {}
        content = message.get("content")
        if entry.get("type") == "user":
            is_tool_result = isinstance(content, list) and any(
                isinstance(c, dict) and c.get("type") == "tool_result" for c in content
            )
            if not is_tool_result:
                break
            continue
        if entry.get("type") == "assistant" and isinstance(content, list):
            texts.extend(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return "\n".join(reversed(texts))


def main():
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return
    path = payload.get("transcript_path")
    if not path:
        return
    # Stop 觸發時最後一則回覆可能還沒寫進 transcript，要一併讀 payload
    text = last_turn_text(path) + "\n" + (payload.get("last_assistant_message") or "")
    hits = sorted({m.group(0) for m in PATTERNS.finditer(text)})
    if not hits:
        return
    print(json.dumps({
        "decision": "block",
        "reason": (
            "這輪回覆有把查證丟回給船長的句子：" + "、".join(hits) + "。"
            "船長規則：會影響決策的證據，不准沒查就回報。"
            "會影響決策 → 現在就去查，拿到證據再回報；"
            "確定不影響決策、或查不了（說明卡在哪、試過什麼）→ 改寫回覆，刪掉「要的話我可以查」這類提議，直接寫明不查的理由。"
        ),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
