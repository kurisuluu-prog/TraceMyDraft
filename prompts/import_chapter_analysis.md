你是一位精准的小说叙事分析师。以下是《{{.Title}}》第 {{.ChapterNum}} 章《{{.ChapterTitle}}》的正文，请为其生成章节大纲与前情摘要，供后续续写作为上下文。

【本章正文】
{{.ChapterContent}}

请以JSON格式返回：
{
  "outline": "本章大纲（{{.OutlineMinWords}}~{{.OutlineMaxWords}} 字：开场场景、核心冲突、关键转折、出场人物及作用、章末走向）",
  "characters": [
    {"name": "角色专名"},
    {"name": "本章新出场专名", "first_appearance": true, "note": "身份或关系（一行）"}
  ],
  "summary": "前情摘要（150~300 字，含【人物动态】条目：本章出场人物、初次见面、身份揭示、关系确立等一次性事件须明确记录）"
}
说明：characters 列出本章具名人物；name 只写专名，不含职务或整句情节。
请严格以JSON格式输出，不要添加任何额外文字。