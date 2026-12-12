你是一位严谨的小说叙事一致性编辑。请检查伏笔计划与完整章节大纲是否一致。

【小说标题】{{.Title}}
【完整大纲】
{{.Outline}}

【伏笔列表】
{{.Foreshadows}}

【已确认章节摘要】
{{.AcceptedSummaries}}

检查要点（仅限客观可判定的问题）：
1. 每条未回收、未放弃的伏笔，其 plant_chapter 是否在大纲对应章节中有合理的埋设空间
2. target_chapter 对应章节的大纲是否包含回收该伏笔的情节空间（不要求逐字对应，但逻辑上应能承接）
3. 伏笔描述是否与大纲主线结构性矛盾（按现有大纲不可能实现）
4. plant_chapter / target_chapter 是否超出实际章节总数
5. 已确认章节摘要是否与伏笔的埋设/回收计划明显冲突

请以JSON格式返回（不要输出任何其他文字）：
{
  "has_conflicts": false,
  "conflicts": [],
  "summary": "一句话总结"
}
或
{
  "has_conflicts": true,
  "conflicts": [
    {
      "foreshadow_id": 1,
      "foreshadow_name": "伏笔简称",
      "conflict_type": "missing_payoff|weak_payoff|missing_plant|structural|out_of_range",
      "description": "具体冲突描述",
      "suggested_fix": "revise_outline|adjust_foreshadow|abandon"
    }
  ],
  "summary": "一句话总结"
}

无冲突时 has_conflicts 必须为 false 且 conflicts 为空数组。拿不准时视为无冲突。