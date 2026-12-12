"""One writer per book. CLI acquire reserves the book; transactions take their own lock."""
import argparse
from contextlib import contextmanager
import os
import secrets
from common import Invalid, cli, datafile, encode, need, now, project, safe


def inspect(book):
    path = safe(book / ".write.lock")
    return datafile(path) if path.exists() else None


def acquire(book, owner):
    path = safe(book / ".write.lock")
    info = {"owner": owner, "pid": os.getpid(), "at": now(), "token": secrets.token_hex(16)}
    try:
        with path.open("xb") as lock:
            lock.write(encode(info))
            lock.flush()
            os.fsync(lock.fileno())
    except FileExistsError:
        raise Invalid("作品已锁定。仅可读取，用 lock.py status 查看持有者。") from None
    return info


def release(book, token):
    info = inspect(book)
    need(info and token and secrets.compare_digest(info["token"], token), "锁不存在或令牌不符，不释放。")
    safe(book / ".write.lock").unlink()


@contextmanager
def writer(book, owner):
    info = acquire(book, owner)
    try:
        yield info
    finally:
        release(book, info["token"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["status", "acquire", "release"])
    p.add_argument("project")
    p.add_argument("--owner", default="manual")
    p.add_argument("--token")
    args = p.parse_args()
    book = project(args.project)
    need(book.is_dir(), "作品不存在。")
    if args.action == "acquire":
        return acquire(book, args.owner)
    if args.action == "release":
        release(book, args.token)
    return {"lock": inspect(book)}


if __name__ == "__main__":
    cli(main)
