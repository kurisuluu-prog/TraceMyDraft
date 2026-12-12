"""Read only a legacy config. No session import, guessed chapters or credentials."""
import argparse
from pathlib import Path
from common import ROOT, cli, digest, ident, legacy, need, safe
from commit_revision import submit
from check_state import check, read
from verify_prompts import verify
from lock import writer

IMPORT_FIELDS = ("title", "type", "target_words_per_chapter", "writing_style", "writing_pov")


def migrate(src, pid="s001", *, apply=False, projects=None):
    projects = safe(projects or ROOT/"projects")
    path=safe(src)
    old=legacy(path)
    verify(path)
    story={field:old["story"][field] for field in IMPORT_FIELDS}
    source={"kind":"legacy","dir":path.parent.name,"format_version":4,
            "sha256":digest(path.read_bytes())}
    book=safe(projects/ident(pid))
    result={"project":pid,"legacy_dir":source["dir"],"title":story["title"],
            "templates":22,"story_fields":len(story),"imported_chapters":0}
    if not apply:
        return {**result,"action":"dry-run"}
    projects.mkdir(exist_ok=True,parents=True)
    with writer(projects,"legacy-import"):
        for candidate in projects.iterdir():
            if not candidate.is_dir() or not safe(candidate/"project.json").is_file():
                continue
            prior=read(candidate)["source"]
            if prior.get("kind")!="legacy":
                continue
            same_name=prior["dir"].casefold()==source["dir"].casefold()
            same_data=prior["sha256"]==source["sha256"]
            if same_name or same_data:
                need(same_data,"同名来源已变化，先比较差异，不覆盖现有作品。")
                check(candidate,full=True)
                return {**result,"project":candidate.name,"action":"existing"}
        need(not book.exists() or not any(book.iterdir()), "目标目录已有其他内容，禁止覆盖。")
        submit(book,{"kind":"init","id":"legacyImport","expected":0,"story":story},source=source)
        check(book,full=True)
        return {**result,"action":"created"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True)
    p.add_argument("--project",default="s001")
    p.add_argument("--apply",action="store_true",help="不加此参数只清点。")
    a=p.parse_args()
    return migrate(a.source,a.project,apply=a.apply)


if __name__=="__main__":
    cli(main)
