"""Count letters (including Han) and numbers, excluding punctuation and whitespace."""
import argparse
from common import cli, need, textfile


def count(text):
    return sum(ch.isalnum() for ch in text)


def limits(target, percent=10):
    need(type(target) is int and target > 0 and type(percent) is int and 0 <= percent < 100,
         "目标须为正整数，容差为 0 至 99 的整数百分比。")
    delta = target * percent // 100
    return target - delta, target + delta


def measure(text, target, percent, sample):
    n = count(text)
    lo, hi = limits(target, percent)
    need(n and (sample or lo <= n <= hi), f"正文字数 {n}，要求 {lo}–{hi}；试读可用 --sample。")
    return dict(words=n, minimum=lo, maximum=hi, sample=sample)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file")
    p.add_argument("--target", type=int, default=5000)
    p.add_argument("--percent", type=int, default=10)
    p.add_argument("--sample", action="store_true")
    a = p.parse_args()
    return measure(textfile(a.file), a.target, a.percent, a.sample)


if __name__ == "__main__":
    cli(main)
