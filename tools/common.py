"""Shared UTF-8 I/O, path checks and exit codes. Python 3.12+, stdlib only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "prompts"


class Invalid(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Invalid(message)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def canonical(obj):
    return digest(json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                             separators=(",", ":")).encode())


def safe(path):
    """No API files, logs, archived sessions or redirected paths, including Windows junctions."""
    p = Path(os.path.abspath(path))
    for parent in [p, *p.parents]:
        name = parent.name.rstrip(" .").casefold()
        need(name not in {"api.json", "app.log", "sessions", ".git", "credentials.json"}
             and not name.startswith(".env") and not name.endswith((".pem", ".key", ".secret"))
             and ":" not in parent.name, "该路径不属于创作输入范围。")
        need(not parent.is_symlink() and not parent.is_junction(), "不通过链接或目录联接读写作品。")
    return p


def ident(s):
    need(isinstance(s, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", s)
         and not (os.path.isreserved(s) if hasattr(os.path,"isreserved") else Path(s).is_reserved()), "编号须以英文字母开头，仅用字母、数字、横线或下划线。")
    return s


def project(pid):
    return safe(ROOT / "projects" / ident(pid))


def textfile(path):
    path = safe(path)
    return path.read_text(encoding="utf-8-sig")


def datafile(path):
    return json.loads(sys.stdin.read() if str(path) == "-" else textfile(path))


def atomic(path, data):
    path = safe(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def legacy(src):
    path = safe(src)
    need(path.name == "config.json", "旧项目输入须为 config.json。")
    data = datafile(path)
    need(data.get("project_format_version") == 4, "仅接受旧版格式 4。")
    need(isinstance(data.get("story"), dict) and isinstance(data.get("prompts"), dict),
         "旧配置缺少 story 或 prompts。")
    return data


def cli(main):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        result = main()
        if result is not None:
            print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        print("校验失败：", exc, file=sys.stderr)
        sys.exit(1)
    except OSError as exc:
        print("文件或环境错误：", exc, file=sys.stderr)
        sys.exit(2)
