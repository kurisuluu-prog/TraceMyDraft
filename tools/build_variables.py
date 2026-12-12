"""Create template metadata. Extraction is explicit and never overwrites edited prompts."""
import argparse
import re
from common import atomic, cli, datafile, digest, encode, legacy, need, PROMPTS, safe

TOKEN = re.compile(r"{{\.(\w+)}}")
SOURCES = """Title 作品标题
StoryType 设定.type
WritingStyle 设定.writing_style 及生效偏好
WritingPOV 场景视角与作品叙述规则
CorePrompt 作者确认的写作要求
StorySynopsis 本场可见故事梗概
HistorySummary 本场可见前情及同批已写草稿摘要
CharacterContext 视角人物当下的认知记录
WorldviewContext 本场可见世界规则
Foreshadows 已允许显露的线索，审查时为完整台账
Memory 本场已知记忆，核查时为完整事实记录
OutlineConstraints 本章获准发生的事件范围
PreviousEnding 前章可见末段
ChapterNum 目标章序
ChapterTitle 章节索引中的标题
ChapterOutline 本章场景目标与可见章纲
OriginalContent 待修订章正文
UserFeedback 作者本次意见
QuotedText 选中的用户引文
SegmentOriginal 修订起止段原文
ChapterContent 章节正文，仅 memory_update 使用编号副本
CurrentOutline 当前完整大纲
LockedChapters 版本中已定稿章号
CharacterList 已登记角色与约束
Outline 大纲全文
ExistingOutline 当前已有分章大纲
NewChapterCount 追加章数
StartNum 续写起始章号
NewType 作者确认的新题材
NewWritingStyle 作者确认的新文风
NewWritingPOV 作者确认的新视角
ExistingSummaries 正式章摘要
PrevTail 上一章末段
Opening 当前章开头
AcceptedSummaries 已定稿章摘要
RegisteredCharacters 人物档案中登记的角色
FailedIssues 历次核查失败项
ContentExcerpt 冲突相关段落
SettingsText 设定、风格与人物
SummaryIndex 按章号排序的摘要
FullText 待审全书或本卷正文
DiagnosisReport 全书诊断报告
ConsistencyReport 全书一致性报告
AuthorRequirements 作者修订要求
ExistingMemory 已有事实及编号
History 需要压缩的历史
OpeningExcerpt 导入正文开篇节选
ChapterTitles 导入章节标题列表"""
LOOKUP = dict(row.split(" ", 1) for row in SOURCES.splitlines())
DEFAULTS = dict(TargetWords=5000, OutlineMinWords=80, OutlineMaxWords=300,
                MaxRunes=1800, MemoryMaxTokens=4096, ModeNote="按全书诊断",
                VolumeNote="核查当前卷")
LOOKUP.update({k: "工具参数 " + k for k in DEFAULTS})
LOOKUP.update(TargetWords="作品 target_words_per_chapter 或工具参数",
              TargetWordsMin="工具按目标与容差计算下限", TargetWordsMax="工具按目标与容差计算上限")
OPTIONAL = {"AuthorRequirements", "ExistingMemory", "Memory", "Foreshadows",
            "WorldviewContext", "OutlineConstraints", "LockedChapters", "AcceptedSummaries",
            "ExistingSummaries", "CharacterList", "RegisteredCharacters", "CharacterContext"}
CONDITIONAL = {"PreviousEnding", "HistorySummary"}


def catalog(prompts):
    names = sorted({key for txt in prompts.values() for key in TOKEN.findall(txt)})
    need(set(names) == set(LOOKUP), "变量与来源表不符：" + str(set(names) ^ set(LOOKUP)))
    rows = []
    for name in names:
        allow_empty = name in OPTIONAL
        when = "缺失用空串" if allow_empty else "缺值时报错"
        if name in CONDITIONAL:
            when = "首章留空，其余必填"
        if name in DEFAULTS:
            when = "优先采用作品配置，缺失用默认值"
        if name in {"TargetWordsMin", "TargetWordsMax"}:
            when = "计算得出"
        rows.append(dict(name=name, templates=sorted(k for k, t in prompts.items() if name in TOKEN.findall(t)),
                         source=LOOKUP[name], required=not allow_empty, when_missing=when,
                         default=DEFAULTS.get(name, "" if allow_empty else None)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    prompts = legacy(args.source)["prompts"]
    need(len(prompts) == 22 and all(re.fullmatch("[a-z_]+", k) for k in prompts), "模板键不匹配。")
    rows = catalog(prompts)
    files = {k: safe(PROMPTS / (k + ".md")) for k in prompts}
    for k, path in files.items():
        need((args.extract and not path.exists()) or (path.is_file() and path.read_bytes() == prompts[k].encode()),
             f"{k} 缺失或有本地修改，不覆盖。首次运行请用 --extract。")
    for k, path in files.items():
        if not path.exists():
            atomic(path, prompts[k])
    atomic(PROMPTS / "variables.json", encode(rows))
    atomic(PROMPTS / "baseline.json", encode({k: digest(t.encode()) for k,t in prompts.items()}))
    return {"templates": len(prompts), "variables": len(rows)}


if __name__ == "__main__":
    cli(main)
