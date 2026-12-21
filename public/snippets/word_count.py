#!/usr/bin/env python3
"""Print the most common words in a text file.

Usage: python3 word_count.py README.md
"""
import re
import sys
from collections import Counter
from pathlib import Path


def top_words(text: str, limit: int = 5) -> list[tuple[str, int]]:
    words = re.findall(r"[^\W\d_]+", text.lower())
    return Counter(words).most_common(limit)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for word, count in top_words(Path(sys.argv[1]).read_text(encoding="utf-8")):
        print(f"{count:>5}  {word}")
