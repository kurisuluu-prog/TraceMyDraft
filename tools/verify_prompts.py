"""Verify SHA-256 and the complete variable registry, even in a portable copy."""
import argparse
from common import PROMPTS, cli, datafile, digest, legacy, need, safe
from build_variables import catalog


def verify(source=None):
    base = datafile(PROMPTS / "baseline.json")
    need(isinstance(base,dict) and len(base)==22, "模板基线无效。")
    if source:
        old = legacy(source)["prompts"]
        need({k: digest(t.encode()) for k,t in old.items()} == base, "旧模板与基线不一致。")
    actual = {f.stem: safe(f).read_bytes() for f in PROMPTS.glob("*.md") if f.name != "INDEX.md"}
    need(len(base) == 22 and set(actual) == set(base), "模板数量或名称不符。")
    for key, raw in actual.items():
        need(digest(raw) == base[key], f"模板 {key} 的 SHA-256 与原文不符。")
    rows = catalog({k: v.decode() for k,v in actual.items()})
    need(len(rows) == 57 and rows == datafile(PROMPTS / "variables.json"), "变量表与模板不一致。")
    return {"templates": len(actual), "variables": len(rows), "legacy_compared": bool(source),
            "hashes_ok": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", help="可选，另外比较指定的旧 config.json")
    return verify(p.parse_args().source)


if __name__ == "__main__":
    cli(main)
