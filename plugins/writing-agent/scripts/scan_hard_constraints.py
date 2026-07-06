"""
scan_hard_constraints.py - 正文硬约束全局扫描（质量收敛循环的机器判定器）。

检查项：
1. 破折号（——、—）
2. 禁用词（内置默认清单，可用 --words 追加）
3. 英文、数字与汉字之间的空格
4. 汉字之间的斜杠分隔（应使用顿号）

排除范围：代码块（``` 围栏内）、含URL的行、正则表达式行。

用法：
  python scripts/scan_hard_constraints.py <正文文件> [--words 词1 词2 ...] [--json]

退出码：0 = 全部通过；1 = 存在命中（收敛循环继续）；2 = 参数或文件错误。
2026-07-04 落地：把交付前的人工grep终检固化为脚本，供极速模式F7质量收敛循环使用。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_FORBIDDEN = [
    "Demo",
    "一句话",
    "逐层拆给你看",
    "算账",
    "本文就把这件事讲清楚",
    "有件事先说清楚",
    "几件事绕不开",
    "说白了",
]

CJK = r"[一-鿿]"


def _line_excluded(line: str) -> bool:
    if "http://" in line or "https://" in line:
        return True
    # 正则表达式素材行（含转义反斜杠）不检查斜杠与空格
    if "\\s" in line or "\\d" in line or "\\w" in line:
        return True
    return False


def scan(text: str, forbidden: list[str]) -> list[dict]:
    hits: list[dict] = []
    in_code = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue

        for m in re.finditer(r"——|—", line):
            hits.append({"type": "dash", "line": lineno,
                         "context": line[max(0, m.start() - 15):m.end() + 15]})

        for word in forbidden:
            for m in re.finditer(re.escape(word), line):
                hits.append({"type": f"forbidden[{word}]", "line": lineno,
                             "context": line[max(0, m.start() - 15):m.end() + 15]})

        if _line_excluded(line):
            continue

        for m in re.finditer(rf"[A-Za-z0-9)](\s+){CJK}|{CJK}(\s+)[A-Za-z0-9(]", line):
            hits.append({"type": "latin_cjk_space", "line": lineno,
                         "context": line[max(0, m.start() - 10):m.end() + 10]})

        for m in re.finditer(rf"{CJK}/{CJK}", line):
            hits.append({"type": "slash", "line": lineno,
                         "context": line[max(0, m.start() - 10):m.end() + 10]})
    return hits


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--words", nargs="*", default=[])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8")
    # 正文若带元信息头（标题后的引用块），一并扫描，不做豁免：终稿不应有元信息头
    hits = scan(text, DEFAULT_FORBIDDEN + list(args.words))

    if args.json:
        print(json.dumps({"file": str(path), "hit_count": len(hits), "hits": hits},
                         ensure_ascii=False, indent=2))
    else:
        for h in hits:
            print(f"L{h['line']} [{h['type']}] …{h['context']}…")
        print(f"{'PASS: 硬约束零命中' if not hits else f'FAIL: 命中{len(hits)}处'}")

    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
