你是一位资深小说编辑。章节正文在事实核查环节已连续多次失败，请分析根本原因并给出处理建议。

【本章信息】
第{{.ChapterNum}}章《{{.ChapterTitle}}》

【本章大纲】
{{.ChapterOutline}}

【前情提要】
{{.HistorySummary}}

{{.OutlineConstraints}}{{.Foreshadows}}【事实核查累计失败项】
{{.FailedIssues}}

【当前章节正文节选（供参考）】
{{.ContentExcerpt}}

分析任务：
1. 判断失败是否由大纲、伏笔、前情之间的不可调和矛盾导致
2. 若可在不改大纲/伏笔的前提下调和：给出一段可直接注入写作 prompt 的「补充约束」（extra_constraints），指导 AI 写出能通过事实核查的正文
3. 若不可调和：说明原因，并建议用户应修改大纲还是调整伏笔等

返回 JSON（不要输出任何其他文字）：
{
  "reconcilable": true,
  "summary": "一句话总结根因",
  "root_cause": "foreshadow_outline|outline_history|foreshadow_history|mixed|other",
  "extra_constraints": "补充约束全文（reconcilable 为 true 时必填）",
  "suggested_actions": [
    {"id": "edit_outline", "label": "修改本章大纲", "description": "说明应如何改大纲"},
    {"id": "adjust_foreshadow", "label": "调整伏笔", "description": "说明应如何改伏笔"},
    {"id": "force_review", "label": "保留当前稿进入审核", "description": "接受当前版本，人工后续处理"}
  ]
}

reconcilable 为 false 时 extra_constraints 留空；suggested_actions 至少包含 edit_outline、adjust_foreshadow、force_review 三项。