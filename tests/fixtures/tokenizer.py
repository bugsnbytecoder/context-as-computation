from __future__ import annotations


class WhitespaceTokenizer:
    def encode(self, text: str, add_special_tokens: bool = False):
        if not text:
            return []
        return text.split()

    def decode(self, ids) -> str:
        return " ".join(str(x) for x in ids)
