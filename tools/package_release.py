"""Build a local source ZIP from the reviewed release list. No remote or publication step."""
import argparse
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from common import ROOT, cli, digest, need, safe
from demo import page
from export_bundle import TESTS, contents

VERSION = "1.2.0-beta.1"
NAME = "TraceMyDraft-" + VERSION
EXTRA = (
    "tools/package_release.py", "tests/test_release.py", "examples/demo.html",
    "docs/assets/compare.png", "docs/assets/trail.png",
    ".github/workflows/test.yml", ".github/ISSUE_TEMPLATE/bug.md", ".github/ISSUE_TEMPLATE/idea.md",
    ".github/PULL_REQUEST_TEMPLATE.md", "CODE_OF_CONDUCT.md",
)
# These two screenshots were reviewed against the fictional sample, never a real bookshelf.
PREVIEWS = {
    "docs/assets/compare.png": "6aea0515b0c7593a21974856e82f1c5d56bf2752dae8d8911e2ad8ca847018c0",
    "docs/assets/trail.png": "efda8ad6397487eb6335d8f62c6d4e31473f730614dabe0fb4e5b9c5b7feff64",
}
SENSITIVE = re.compile(
    rb"(?i)(?<![\w-])(?:sk-[A-Za-z0-9_-]{20,}|AIza[A-Za-z0-9_-]{32,}|"
    rb"gh[pousr]_[A-Za-z0-9]{32,}|github_pat_[A-Za-z0-9_]{50,}|"
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|[A-Z]:[\\/]Users[\\/]|file:/{3})"
)
PRIVATE = {"projects", ".git", ".cloud", ".inbox", "output", "author", "sessions", "storys"}


def validate(files):
    need(all("tests/" + name + ".py" in files for name in TESTS), "缺少离线测试。")
    need(all(name in files for name in EXTRA), "缺少发行文件。")
    need(b"MIT License" in files["LICENSE"] and b"TraceMyDraft contributors" in files["LICENSE"],
         "请核对本项目的 MIT 许可。")
    need(digest(files["prompts/baseline.json"]) ==
         "8aa171b89e28439691c8e0e290e8ab2d36fc4262c078e0dcf178a6712315387c",
         "模板清单和上游 v4.1.0 的已核对版本不一致。")
    for name, raw in files.items():
        path = PurePosixPath(name)
        need(path.as_posix() == name and not path.is_absolute() and ":" not in name and "\\" not in name
             and not ({"..", *PRIVATE} & {piece.casefold() for piece in path.parts}),
             "发行清单出现不安全的路径。")
        if name in PREVIEWS:
            need(digest(raw) == PREVIEWS[name], "请核对截图只来自虚构演示，确认后更新摘要。")
        else:
            raw.decode("utf-8")
            need(not SENSITIVE.search(raw), f"文件疑似包含本机信息或凭据，请单独核对 {name}。")
        if name.endswith(".html"):
            need(name == "examples/demo.html" and raw == page().encode("utf-8"),
                 "演示必须来自隔离的虚构项目，请核对后运行 python tools/demo.py --write。")


def files_for_release():
    files = contents(None, "toolkit")
    for name in EXTRA:
        files[name] = safe(ROOT / name).read_bytes()
    validate(files)
    return files


def check_index(files):
    """Reject extra Git paths and differences between staged files and the working copy."""
    need((ROOT / ".git").exists(), "请在已有 Git 索引的源码副本中检查。")
    result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=False, capture_output=True)
    need(result.returncode == 0, "无法读取本地 Git 索引。")
    tracked = set(result.stdout.decode("utf-8").strip("\0").split("\0"))
    need(tracked == set(files), "Git 索引与发行清单不一致，请检查暂存文件。")
    result = subprocess.run(["git", "diff", "--quiet", "--no-ext-diff", "--"], cwd=ROOT, check=False)
    need(result.returncode == 0, "工作目录与暂存版本不一致，请先核对修改。")


def archive(files):
    memory = BytesIO()
    with ZipFile(memory, "w") as output:
        for name, raw in sorted(files.items()):
            entry = ZipInfo(NAME + "/" + name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            if name.endswith(".cmd"):
                raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            output.writestr(entry, raw, compress_type=ZIP_DEFLATED)
    with ZipFile(memory) as test:
        need(test.testzip() is None and len(test.namelist()) == len(files), "压缩包校验失败。")
    return memory.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="仅校验，不落盘")
    parser.add_argument("--index", action="store_true", help="同时核对 Git 暂存文件清单")
    parser.add_argument("--output", type=Path, help="指定一个尚未使用的 ZIP 路径")
    args = parser.parse_args()
    need(not (args.check and args.output), "检查模式无需指定输出文件。")
    files = files_for_release()
    if args.index:
        check_index(files)
    raw = archive(files)
    result = {"version": VERSION, "files": len(files), "sha256": digest(raw), "index_checked": args.index}
    if not args.check:
        target = safe(args.output or ROOT / "output" / (NAME + ".zip"))
        need(target.suffix.casefold() == ".zip" and not target.exists(), "请使用未占用的 ZIP 文件名。")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        result["path"] = str(target)
    return result


if __name__ == "__main__":
    cli(main)
