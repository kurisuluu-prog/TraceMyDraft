"""Index nonempty physical lines; never edit the chapter itself."""
import argparse
from common import cli, digest, need, textfile


def blocks(text):
    result = []
    for line in text.splitlines():
        if line.strip():
            result.append({"id": len(result)+1, "quote": line.strip()[:30],
                           "sha256": digest(line.encode()), "text": line})
    need(result, "章节没有可索引的段落。")
    return result


def numbered(text):
    return "\n\n".join(f"[{row['id']}] {row['text']}" for row in blocks(text))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file")
    p.add_argument("--numbered", action="store_true")
    a = p.parse_args()
    txt = textfile(a.file)
    return numbered(txt) if a.numbered else blocks(txt)


if __name__ == "__main__":
    cli(main)
