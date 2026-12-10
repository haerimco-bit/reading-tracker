#!/usr/bin/env python3
"""따뜻한 갈색 글씨(--ink #2b2520)를 또렷한 검정(#111111)으로 바꾼다.
배경/카드/테두리/세이지 포인트/의미 색(은우 빨강·지우 초록·주황·파랑)은 그대로 둔다.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 글씨색으로 쓰인 따뜻한 중성 갈색 → 중성 검정/회색 (계층은 유지)
TEXT_MAP = {
    "2b2520": "111111",
    "302a24": "111111",
    "3f3831": "1c1c1c",
    "4a433b": "2a2a2a",
    "4e463e": "2a2a2a",
    "544c43": "373737",
    "5c534a": "444444",
    "7d7266": "595550",
    "948a7d": "8a8a8a",
    "a79b8c": "8c8c8c",
    "9c9082": "878787",
    "aa9d8c": "8c8c8c",
    "a79b8a": "8c8c8c",
    "7c7165": "595550",
    "453e36": "2a2a2a",
    "3a332c": "1c1c1c",
    "4f473f": "2a2a2a",
    "dad1c0": "c8c8c8",
}

VAR_MAP = {
    "--ink": "2b2520",
    "--pf-ink": "2b2520",
    "--muted": "7d7266",
    "--pf-muted": "7d7266",
}

# color: 선언만 (border-color, text-fill-color 제외)
COLOR_RE = re.compile(r"(?<![-\w])color\s*:\s*#([0-9a-fA-F]{6})")

# 짙은 갈색으로 칠한 배경(토스트·뱃지)도 중성 검정으로
BG_BROWN = {"2b2520": "111111", "4f473f": "111111", "5e554c": "111111"}


def recolor_file(path: Path, do_bg: bool) -> int:
    text = path.read_text(encoding="utf-8")
    orig = text
    n = 0

    for var, old in VAR_MAP.items():
        new = "111111" if old == "2b2520" else "595550"
        pattern = re.compile(re.escape(var) + r"\s*:\s*#" + old, re.IGNORECASE)
        text, k = pattern.subn(f"{var}:#{new}", text)
        n += k

    def sub_color(m):
        nonlocal n
        hexv = m.group(1).lower()
        if hexv in TEXT_MAP:
            n += 1
            return m.group(0).replace(m.group(1), TEXT_MAP[hexv])
        return m.group(0)

    text = COLOR_RE.sub(sub_color, text)

    if do_bg:
        bg_re = re.compile(r"background(-color)?\s*:\s*#([0-9a-fA-F]{6})")
        def sub_bg(m):
            nonlocal n
            hexv = m.group(2).lower()
            if hexv in BG_BROWN:
                n += 1
                return m.group(0).replace(m.group(2), BG_BROWN[hexv])
            return m.group(0)
        text = bg_re.sub(sub_bg, text)
        bd_re = re.compile(r"border(-[a-z]+)?-color\s*:\s*#([0-9a-fA-F]{6})")
        def sub_bd(m):
            nonlocal n
            hexv = m.group(2).lower()
            if hexv in BG_BROWN:
                n += 1
                return m.group(0).replace(m.group(2), BG_BROWN[hexv])
            return m.group(0)
        text = bd_re.sub(sub_bd, text)

    if text != orig:
        path.write_text(text, encoding="utf-8")
    return n


def main():
    total = 0
    total += recolor_file(ROOT / "css" / "app.css", do_bg=True)
    total += recolor_file(ROOT / "js" / "app.js", do_bg=False)
    print(f"replaced {total} color declarations")
    leftover = []
    for rel in ("css/app.css", "js/app.js"):
        for i, line in enumerate((ROOT / rel).read_text(encoding="utf-8").splitlines(), 1):
            for hexv in TEXT_MAP:
                if re.search(r"(?<![-\w])color\s*:\s*#" + hexv, line, re.IGNORECASE):
                    leftover.append(f"{rel}:{i}: {line.strip()}")
    if leftover:
        print("LEFTOVER:")
        print("\n".join(leftover))
        sys.exit(1)
    print("no leftover warm-brown text colors")


if __name__ == "__main__":
    main()
