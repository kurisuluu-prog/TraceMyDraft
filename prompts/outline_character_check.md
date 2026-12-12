你是一位严谨的小说设定编辑。请检查完整章节大纲中出现的人物，与角色管理中已登记的角色列表是否一致。

【小说标题】{{.Title}}

【已登记角色】
{{.RegisteredCharacters}}

【完整大纲】
（含每章「出场人物：」结构化名单；优先依据该名单，outline 正文仅作辅助）
{{.Outline}}

【已确认章节摘要（辅助判断人物是否已在正文中出现）】
{{.AcceptedSummaries}}

任务：
1. 找出出场但不在【已登记角色】中的人物；优先采用「出场人物：」名单中的专名（含 first appearance / 首次登场标注）
2. 忽略群体称谓（如「村民」「守卫们」）和未具名的「某人/神秘人」，除非给了明确专名
3. 不要把职务、动词或整句情节当成人物名；不要重复报告已登记角色

请以JSON格式返回（不要输出任何其他文字）：
{
  "has_suggestions": true,
  "summary": "简要说明",
  "suggestions": [
    {
      "name": "人物名",
      "chapter_num": 5,
      "description": "从大纲提取的一句话描述",
      "role": "与主角关系或叙事作用（可选）"
    }
  ]
}

若无未登记人物，返回：
{"has_suggestions": false, "summary": "大纲人物与已登记角色一致", "suggestions": []}