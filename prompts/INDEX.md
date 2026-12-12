# 原模板清单

来自 [Show Me The Story v4.1.0](https://github.com/Nigh/show-me-the-story/releases/tag/v4.1.0)。Copyright (c) 2026 xianii。再分发时请保留[原版 MIT 许可](../LICENSES/show-me-the-story-MIT.txt)与[第三方声明](../THIRD_PARTY_NOTICES.md)。

22 份原文以 UTF-8 无 BOM 保存。baseline.json 记录解码后字符串的 SHA-256，variables.json 列出 57 个变量及来源。使用 tools/check_vars.py 进行本地校验与展开，由 Agent 阅读并执行。模板不会自行连接模型。

|使用阶段|模板名|执行方式|
|---|---|---|
|生成及修改|chapter_writing、chapter_revision、chapter_segment_revision、transition_smoothing|首版按场景筛选输入。正常写章和修订按需使用，片段试读另按工作流。|
|章后与记忆|chapter_summary、fact_check、memory_update、history_compression|章后由 Agent 分别生成摘要、核查事实、抽取记忆。滚动摘要超长再压缩。|
|大纲|outline_revision、continuation_outline_generation、outline_consistency_check、outline_character_check|首版根据需要调用。新书初始章纲由工作流起草。|
|线索|foreshadow_planning、foreshadow_update、foreshadow_outline_consistency|按需规划与复核，变化按编号合并，无自动调度。|
|修订诊断|settings_reconciliation、writing_conflict_analysis|人工触发，建议不能自行推翻已确认方向。|
|书稿复核|book_diagnosis、book_consistency_check、book_roadmap|按需启用，最后一个只生成修订工单。|
|导入已有正文|import_meta_analysis、import_chapter_analysis|保留供后续使用。当前旧配置没有本文，不触发。|

模板与作者最新决定冲突时先遵守作者的约束。不得为兼容模板伪造角色、段落 ID、已发生的事件或用户确认。自定义模板另存，避免覆盖原件。
