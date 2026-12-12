"""Local ZIP packages from explicit file lists only. Never publish or replace an existing file."""
import argparse
from io import BytesIO
import zipfile
from common import ROOT, PROMPTS, cli, datafile, digest, encode, ident, need, project, safe
from check_state import check, draft_file, read, status
from journey import sidecar
from snapshot import edition
from verify_prompts import verify

TOOLS = ("build_variables", "check_state", "check_vars", "commit_revision", "common",
         "count_words", "export_bundle", "lock", "migrate_legacy", "para_index",
         "scene", "snapshot", "verify_prompts", "providers", "cloud_writer", "journey", "dialogue", "critique", "craft", "reader", "bookshelf", "demo")
GUIDES = ("保存与版本","创作","工具","恢复与交接","云端代写","创作轨迹","偏好与长篇规划","写作与审读","参考与升级","升级与兼容")

TESTS = ("support", "test_creation", "test_handoff", "test_portable", "test_sequences",
         "test_cloud", "test_journey", "test_editing", "test_craft", "test_reader", "test_transfer")
UPSTREAM_LICENSE = "LICENSES/show-me-the-story-MIT.txt"
UPSTREAM_SHA256 = "c7906f2d4b129a28dffe2920b39cb648dd5bf4bd7ed5bb090cbc9cba16e23279"


def toolkit():
    verify()
    files=[ROOT/"打开作者书架.cmd", ROOT/"README.md", ROOT/"AGENTS.md", ROOT/".gitignore", ROOT/".gitattributes",
           ROOT/"LICENSE", ROOT/UPSTREAM_LICENSE, ROOT/"THIRD_PARTY_NOTICES.md",
           ROOT/"README.en.md", ROOT/"SECURITY.md", ROOT/"CONTRIBUTING.md", ROOT/"CHANGELOG.md",
           PROMPTS/"INDEX.md", PROMPTS/"baseline.json", PROMPTS/"variables.json"]
    files.extend(PROMPTS/(name+".md") for name in datafile(PROMPTS/"baseline.json"))
    files.extend(ROOT/"tools"/(name+".py") for name in TOOLS)
    files.extend(ROOT/"reader"/name for name in ("page.tpl","style.css","app.js"))
    files.extend(ROOT/"workflows"/(name+".md") for name in GUIDES)
    result = {f.relative_to(ROOT).as_posix():safe(f).read_bytes() for f in files}
    need(digest(result[UPSTREAM_LICENSE]) == UPSTREAM_SHA256, "上游 MIT 声明缺失或已变更，请核对后再打包。")
    return result


def handoff_state(s, with_trail):
    """The export is a detached copy. Never transfer an outstanding paid operation."""
    grant=s["grant"]
    if grant and grant.get("writer"):
        s["batches"][grant["id"]]["status"]="revoked"
        if grant.get("restore_mode"):
            s["mode"]=grant["restore_mode"]
        s["grant"]=None
        s["next"]="云端批次暂停。先在原机核对回执和计费，换机后须由作者重新授权。"
    if with_trail:
        return
    for op in s["operations"].values():
        if op.pop("trail",None) or op.get("quote"):
            op["omitted"]=True
        op.pop("quote",None)
        op.pop("impact",None)
    s["last_op"]=list(s["operations"].values())[-1]
    for g in [s["grant"],s["finalize_grant"],*s["batches"].values()]:
        if g:
            for key in ("quote","finalize_quote","writer_quote"):
                if g.get(key):
                    g[key]="（授权原话留在原机）"


def contents(book, mode, *, with_trail=False):
    need(not with_trail or mode=="handoff","只有明确指定的协作交接包可附上创作轨迹。")
    need(mode in {"reader","handoff","toolkit"}, "未知打包方式。")
    if mode=="toolkit":
        result=toolkit()
        for name in TESTS:
            f=ROOT/"tests"/(name+".py")
            if f.is_file():
                result["tests/"+f.name]=safe(f).read_bytes()
        return result
    current=check(book,full=True)
    need(not current["locked"], "正在写入，请稍后导出。")
    s=read(book)
    need(s["seq"]==current["seq"],"书稿正在变动。")
    path=edition(book,s["revision"])
    if mode=="reader":
        need(s["last_final"]>0,"当前没有已定稿章节，不能生成读者包。")
        result={}
        toc=[s["title"],""]
        for row in datafile(path/"chapters.json"):
            filename=f"{row['chapter']:04}.md"
            toc.append(f"{row['chapter']}  {row['title']}")
            result["chapters/"+filename]=safe(path/"chapters"/filename).read_bytes()
        result["目录.txt"]=("\n".join(toc)+"\n").encode()
    else:
        result=toolkit()
        # Do not copy free-form notes or cross-book history into an unrelated handoff.
        handoff_state(s,with_trail)
        result[f"projects/{book.name}/project.json"]=encode(s)
        result[f"projects/{book.name}/STATUS.md"]=status(s).encode()
        files=[sidecar(book,op) for op in s["operations"].values() if "trail" in op]
        for rev in s["versions"]:
            version=edition(book,rev)
            files.append(version/"manifest.json")
            files.extend(version/name for name in datafile(version/"manifest.json")["files"])
        files.extend(draft_file(book,d) for d in s["drafts"].values())
        files.extend(book/"ideas"/(ident(i["id"])+".md") for i in s["ideas"])
        for file in files:
            result[f"projects/{book.name}/"+file.relative_to(book).as_posix()]=safe(file).read_bytes()
    need(read(book)["seq"]==current["seq"], "进度有变化，请重新打包。")
    return result


def export(book,mode,output,*,with_trail=False):
    output=safe(output)
    need(output.suffix.lower()==".zip" and not output.exists(),"请使用未占用的 .zip 文件名。")
    items=contents(book,mode,with_trail=with_trail)
    buffer=BytesIO()
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(items.items()):
            archive.writestr(name,data)
    raw=buffer.getvalue()
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        need(archive.testzip() is None and set(archive.namelist())==set(items),"压缩包核对失败。")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("xb") as f:
        f.write(raw)
    return {"path":str(output),"mode":mode,"files":len(items),"sha256":digest(raw)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("output")
    p.add_argument("--mode",choices=("reader","handoff","toolkit"),default="reader")
    p.add_argument("--with-trail",action="store_true",help="仅本人同意的交接包可附带交流原文")
    a=p.parse_args()
    return export(project(a.project),a.mode,a.output,with_trail=a.with_trail)


if __name__=="__main__":
    cli(main)
