"""Complete immutable book editions. The human-readable knowledge ledger is authoritative."""
import json
import craft
from pathlib import Path
import re
import shutil
import tempfile
from common import atomic, datafile, digest, encode, ident, need, safe, textfile
from count_words import count, limits
from para_index import blocks

NOTES = ("decisions", "outline", "characters", "worldview", "style", "timeline", "memory")
FIELDS = {"title", "type", "writing_pov", "writing_style", "target_words_per_chapter",
          "tolerance_percent", "synopsis", "core_prompt"}
STAGES = ("planned", "planted", "progressing", "resolved")
STATES = ("事实", "推测", "误解", "不知情", "未公开", "已纠正")
FILES = {"story.json", "chapters.json", "knowledge.md", "foreshadows.json",
         *(key+".md" for key in NOTES)}


def check_story(story):
    need(isinstance(story, dict) and set(story) <= FIELDS, "设定中有未定义的字段。")
    for key, value in story.items():
        if key not in {"target_words_per_chapter", "tolerance_percent"}:
            need(isinstance(value, str), f"{key} 须为文本。")
    need(story.get("title", "").strip(), "需要作品标题。")
    limits(story["target_words_per_chapter"], story["tolerance_percent"])


def edition(book, rev):
    need(isinstance(rev, str) and re.fullmatch("r[0-9]{3,}", rev), "版本编号无效。")
    return safe(book / "revisions" / rev)


def create(path, story):
    story = {"target_words_per_chapter": 5000, "tolerance_percent": 10, **story}
    check_story(story)
    atomic(path/"story.json", encode(story))
    atomic(path/"chapters.json", encode([]))
    atomic(path/"foreshadows.json", encode([]))
    atomic(path/"knowledge.md", knowledge_text([]))
    for note in NOTES:
        atomic(path/(note+".md"), "")


def knowledge_text(rows):
    result = ["# 认知记录", "", "获知时点独立于读者知情时间。每条记录带来源和可见范围。", ""]
    for who in sorted({row["who"] for row in rows}):
        need(isinstance(who, str) and who.strip() and len(who.splitlines()) == 1, "人物姓名无效。")
        result.extend(["## " + who, ""])
        result.extend("- " + json.dumps(row, ensure_ascii=False) for row in rows if row["who"] == who)
        result.append("")
    return "\n".join(result)


def knowledge(path):
    return [json.loads(line[2:]) for line in textfile(path/"knowledge.md").splitlines()
            if line.startswith("- ")]


def para_rows(text):
    return [{k:v for k,v in b.items() if k != "text"} for b in blocks(text)]


def check_evidence(path, row, chapters):
    n, block, quote = row["chapter"], row["block"], row["quote"]
    need(type(n) is int and 1 <= n <= len(chapters) and type(block) is int and block > 0,
         f"{row['id']} 的章节或段落编号无效。")
    info = chapters[n-1]
    need(row.get("text_sha") == info["sha256"], f"{row['id']} 来源正文已变，须重新核对证据。")
    parts = blocks(textfile(path / f"chapters/{n:04}.md"))
    need(isinstance(quote, str) and quote.strip() and len(quote) <= 30 and block <= len(parts)
         and quote in parts[block-1]["text"], f"{row['id']} 需要原段中 1 至 30 字的证据。")


def validate_ledgers(path, chapters):
    for kind, rows in [("knowledge", knowledge(path)), ("clue", datafile(path/"foreshadows.json"))]:
        used = set()
        lookup = {row["id"]:row for row in rows}
        for row in rows:
            key = ident(row["id"])
            need(key not in used, "记录编号重复：" + key)
            used.add(key)
            need(isinstance(row["text"], str) and row["text"].strip(), "记录内容不能为空。")
            if kind == "knowledge":
                need(row["state"] in STATES and type(row["say"]) is bool and type(row["public"]) is bool
                     and isinstance(row["method"], str) and row["method"].strip(), "认知须含状态、获知方式、可说及已公开标志。")
                need(type(row["at"]) is int and row["at"] >= 0, "认知时点无效。")
                if "reader_at" in row:
                    need(row["public"] and type(row["reader_at"]) is int and row["reader_at"]>=0,
                         "需明确读者可知及有效的揭示时点。")
                if row.get("replaces"):
                    prior = lookup.get(row["replaces"])
                    need(prior and prior["who"] == row["who"] and prior["at"] < row["at"],
                         "被纠正的认知必须属于同一个人物，并早于当前时点。")
                if row["chapter"] == 0:
                    need(row.get("basis") and row["basis"] in textfile(path/"decisions.md"),
                         "章前认知的 basis 必须能在确认决定中定位。")
                    continue
            else:
                need(row["status"] in STAGES, "未知伏笔状态。")
                if row["status"] == "planned":
                    continue
                need(row["status"] != "resolved" or row.get("resolution"), "回收须说明揭示方式。")
            check_evidence(path, row, chapters)


def update(path, changes, *, revising=False, operation=None):
    need(isinstance(changes, dict) and set(changes) <= set(NOTES) | {"story","knowledge","clues","remove","craft"},
         "changes 仅接受设定、笔记、认知、线索和创作资料。")
    if "story" in changes:
        value = {**datafile(path/"story.json"), **changes["story"]}
        check_story(value)
        atomic(path/"story.json", encode(value))
    for key in NOTES:
        if key in changes:
            need(isinstance(changes[key], str), key+" 应是完整文本。")
            atomic(path/(key+".md"), changes[key])
    chapters = datafile(path/"chapters.json")
    remove = changes.get("remove", {})
    need(not remove or revising, "移除记录需要明确修订。")
    for key in ("knowledge", "clues"):
        dest = path / ("knowledge.md" if key=="knowledge" else "foreshadows.json")
        current = knowledge(path) if key=="knowledge" else datafile(dest)
        saved = {r["id"]: r for r in current}
        for old_id in remove.get(key, []):
            need(old_id in saved, "无法删除不存在的记录。")
            del saved[old_id]
        for item in changes.get(key, []):
            row = dict(item)
            old = saved.get(ident(row["id"]))
            if old and not revising:
                if key == "knowledge":
                    need(False, "认知变化须新增记录，旧记录保留。")
                need(row["status"] in STAGES and STAGES.index(row["status"]) >= STAGES.index(old["status"]),
                     "伏笔不得在普通续写中回退。")
                need(row["status"] != "progressing" or row["text"] != old["text"], "重复线索不算推进。")
                row["history"] = [*old.get("history", []), {k:v for k,v in old.items() if k!="history"}]
            n = row.get("chapter")
            if type(n) is int and 1 <= n <= len(chapters):
                row["text_sha"] = chapters[n-1]["sha256"]
            saved[row["id"]] = row
        rows = list(saved.values())
        atomic(dest, knowledge_text(rows) if key=="knowledge" else encode(rows))
    if "craft" in changes:
        craft.update(path,changes["craft"],operation)
    validate_ledgers(path, chapters)


def add_chapter(path, draft, text, summary, review):
    chapters = datafile(path/"chapters.json")
    n = draft["chapter"]
    need(n <= len(chapters)+1, "定稿必须连续。")
    need(isinstance(summary, str) and summary.strip(), "须提供章摘要。")
    need(isinstance(review, str) and review.strip(), "须记录对视角、因果与文风的复核。")
    atomic(path/f"chapters/{n:04}.md", text)
    atomic(path/f"summaries/{n:04}.md", summary)
    info = {"chapter":n, "title":draft["title"], "draft_id":draft["id"],
            "sha256":digest(text.encode()), "words":count(text), "review":review,
            "blocks":para_rows(text)}
    chapters[n-1:n] = [info]
    atomic(path/"chapters.json", encode(chapters))


def hashes(path):
    return {p.relative_to(path).as_posix():digest(safe(p).read_bytes()) for p in sorted(path.rglob("*"))
            if p.is_file() and p != path/"manifest.json"}


def verify_snapshot(path, expected=None):
    manifest = datafile(path/"manifest.json")
    if expected is not None:
        need(manifest["revision"]==path.name,"快照目录和清单版本号不符。")
    if expected is not None:
        need(digest((path/"manifest.json").read_bytes()) == expected, "版本清单摘要不符。")
    need(hashes(path)==manifest["files"], "版本不完整或存在未经登记的文件变动。")
    check_story(datafile(path/"story.json"))
    chapters = datafile(path/"chapters.json")
    allowed = FILES.copy()
    if "craft.json" in manifest["files"]:
        allowed.add("craft.json")
        craft.load(path)
    for n, info in enumerate(chapters, 1):
        name = f"chapters/{n:04}.md"
        summary = f"summaries/{n:04}.md"
        allowed.update([name, summary])
        text = textfile(path/name)
        need(info["chapter"] == n and info["sha256"] == digest(text.encode())
             and info["words"] == count(text) and info["blocks"] == para_rows(text)
             and textfile(path/summary).strip(), f"第 {n} 章索引、正文或摘要不一致。")
    need(set(manifest["files"]) == allowed, "快照缺少必要文件或混入非作品内容。")
    validate_ledgers(path, chapters)
    return chapters


def snapshot(book, state, operation, edit):
    parent = state.get("revision")
    directory = safe(book/"revisions")
    directory.mkdir(exist_ok=True)
    seq = max([int(p.name[1:]) for p in directory.iterdir() if re.fullmatch(r"r\d+",p.name)], default=-1)+1
    rev = f"r{seq:03}"
    with tempfile.TemporaryDirectory(dir=directory, prefix=".stage-") as tmp:
        target = Path(tmp)/"new"
        if parent:
            shutil.copytree(edition(book, parent), target)
        else:
            target.mkdir()
        edit(target)
        manifest = {"revision":rev, "parent":parent, "op":operation, "files":hashes(target)}
        atomic(target/"manifest.json", encode(manifest))
        chapters = verify_snapshot(target)
        story = datafile(target/"story.json")
        target.rename(edition(book, rev))
    state["revision"] = rev
    state["versions"][rev] = digest(encode(manifest))
    state["last_final"] = len(chapters)
    state["title"] = story["title"]
