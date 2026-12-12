你是一位专业的小说策划编辑。请根据已有章节的大纲和摘要，为后续章节生成大纲。

【小说标题】{{.Title}}
【故事类型】{{.StoryType}}
【核心写作提示词】{{.CorePrompt}}
【本批大纲梗概】{{.StorySynopsis}}
【写作风格】{{.WritingStyle}}
【叙述视角】{{.WritingPOV}}

【已有章节】
{{.ExistingOutline}}

【已登记角色】
{{.CharacterList}}

请为后续 {{.NewChapterCount}} 章生成大纲，从第 {{.StartNum}} 章开始。

请以JSON格式返回：
{
  "title": "小说标题（传入标题为空时根据本批梗概推断）",
  "chapters": [
    {
      "num": {{.StartNum}},
      "title": "章节标题",
      "outline": "本章大纲",
      "characters": [
        {"name": "角色专名"},
        {"name": "新角色", "first_appearance": true, "note": "身份说明"}
      ]
    },
    ...
  ]
}

注意：
1. 大纲需要承接已有章节的故事线，保持连贯性
2. 每章 outline 字段须为 {{.OutlineMinWords}}–{{.OutlineMaxWords}} 字，包含具体情节发展，禁止笼统描述
3. 每章大纲须包含：开场场景；核心冲突；关键转折；出场人物及作用；章末走向或钩子
4. 每章必须填写 characters（专名列表；name 不含职务/动词；新增角色 first_appearance=true 并写 note）
5. 优先使用【已登记角色】
6. 已有章节中发生过的初遇、身份揭示等一次性事件不得在新章节中重复安排
7. 请严格以JSON格式输出，不要添加任何额外文字