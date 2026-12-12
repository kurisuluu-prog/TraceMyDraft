"""Validate placeholders and render a local prompt. No network or model calls."""
import argparse
from common import PROMPTS, cli, datafile, need, textfile
from build_variables import TOKEN, CONDITIONAL
from count_words import limits
from para_index import numbered

WRITING = {"chapter_writing", "chapter_revision", "chapter_segment_revision", "transition_smoothing"}
NUMBERS = {"ChapterNum", "NewChapterCount", "StartNum", "OutlineMinWords", "OutlineMaxWords",
           "MaxRunes", "MemoryMaxTokens"}


def visible(items, pov, point):
    """Allow-listed fragments only. 'public' here means observable to all characters."""
    need(isinstance(items, list), "场景输入必须是已检查的可见片段数组。")
    out = []
    for row in items:
        need(isinstance(row, dict) and isinstance(row.get("audience"), list)
             and type(row.get("at")) is int and row["at"] >= 0
             and isinstance(row.get("text"), str), "片段需要 audience 数组、at 整数、text 文本。")
        if (row["at"] <= point and (pov in row["audience"] or "public" in row["audience"])
                and row.get("allowed", False) is True):
            out.append(row["text"])
    return "\n".join(out)


def render(template, request):
    rows = {r["name"]:r for r in datafile(PROMPTS / "variables.json") if template in r["templates"]}
    need(rows, "未登记的模板。")
    body = textfile(PROMPTS / (template+".md"))
    need(set(TOKEN.findall(body)) == set(rows), "占位符与变量表不符。")
    values = dict(request.get("values", {}))
    scene = request.get("scene", {})
    if template in WRITING:
        pov, point = scene.get("pov"), scene.get("at")
        need(isinstance(pov, str) and pov.strip() and type(point) is int and point >= 0,
             "写作与修订须给出 scene.pov 和 scene.at。")
        for name in rows:
            if name in {"TargetWords", "TargetWordsMin", "TargetWordsMax", "ChapterNum"}:
                continue
            need(name not in values, f"{name} 应通过 scene.fields 按视角筛选。")
            if name in scene.get("fields", {}):
                values[name] = visible(scene["fields"][name], pov, point)
    need(not set(values).difference(rows), "未知变量：" + str(set(values).difference(rows)))
    if "TargetWords" in rows:
        target = values.setdefault("TargetWords", rows["TargetWords"]["default"])
        lo, hi = limits(target, request.get("percent", 10))
        values.update(TargetWordsMin=lo, TargetWordsMax=hi)
    for key, row in rows.items():
        if key not in values:
            values[key] = row["default"]
        if key in CONDITIONAL and values.get("ChapterNum") == 1:
            values[key] = ""
        elif row["required"]:
            need(values[key] is not None and str(values[key]).strip(), f"缺少 {key}，来源：{row['source']}")
        if key in NUMBERS:
            need(type(values[key]) is int and values[key] > 0, f"{key} 必须为正整数。")
        else:
            need(isinstance(values[key], (str, int)), f"{key} 请提供文本或数字。")
    if "OutlineMinWords" in rows:
        need(values["OutlineMinWords"] <= values["OutlineMaxWords"], "章纲字数范围不成立。")
    if template == "memory_update":
        values["ChapterContent"] = numbered(values["ChapterContent"])
    prefixed = {"CharacterContext","WorldviewContext","Foreshadows","Memory","OutlineConstraints","PreviousEnding"}
    def fill(m):
        name = m[1]
        value = str(values[name])
        if name in prefixed and value:
            return "【" + rows[name]["source"].split("，")[0] + "】\n" + value + "\n\n"
        return value
    rendered = TOKEN.sub(fill, body)
    need(not TOKEN.search(rendered), "输入中还有未展开的占位符。")
    return rendered


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("template")
    p.add_argument("request", help="UTF-8 JSON 文件或 -")
    p.add_argument("--render", action="store_true")
    a = p.parse_args()
    result = render(a.template, datafile(a.request))
    return result if a.render else {"ok": True, "template": a.template}


if __name__ == "__main__":
    cli(main)
