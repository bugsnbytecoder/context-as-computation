from __future__ import annotations

from typing import IO, Iterable

from cac.performance_drop_cards import ALLOWED_QUESTION_FIELDS, PerformanceDropAuthorizationError

ALLOWED_VALUE_KEYS = set(ALLOWED_QUESTION_FIELDS)
QUESTION_INDEX_KEY = "No"


class _Scan:
    def __init__(self, fh: IO[str]):
        self.fh = fh
        self.c = ""
        self._advance()

    def _advance(self) -> None:
        self.c = self.fh.read(1)

    def _skip_ws(self) -> None:
        while self.c and self.c.isspace():
            self._advance()

    def _skip_string(self) -> None:
        if self.c != '"':
            raise PerformanceDropAuthorizationError("expected string while skipping prohibited JSON")
        self._advance()
        esc = False
        while self.c:
            if esc:
                esc = False
            elif self.c == "\\":
                esc = True
            elif self.c == '"':
                self._advance()
                return
            self._advance()
        raise PerformanceDropAuthorizationError("unterminated JSON string")

    def _parse_string(self) -> str:
        if self.c != '"':
            raise PerformanceDropAuthorizationError("expected JSON string")
        self._advance()
        out: list[str] = []
        esc = False
        while self.c:
            if esc:
                if self.c == "u":
                    hex_digits = ""
                    for _ in range(4):
                        self._advance()
                        hex_digits += self.c
                    out.append(chr(int(hex_digits, 16)))
                else:
                    mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/"}
                    out.append(mapping.get(self.c, self.c))
                esc = False
            elif self.c == "\\":
                esc = True
            elif self.c == '"':
                self._advance()
                return "".join(out)
            else:
                out.append(self.c)
            self._advance()
        raise PerformanceDropAuthorizationError("unterminated JSON string")

    def _skip_number(self) -> None:
        while self.c and self.c in "0123456789+-.eE":
            self._advance()

    def _skip_literal(self, word: str) -> None:
        for ch in word:
            if self.c != ch:
                raise PerformanceDropAuthorizationError("invalid JSON literal")
            self._advance()

    def skip_value(self) -> None:
        self._skip_ws()
        if not self.c:
            raise PerformanceDropAuthorizationError("unexpected end of JSON")
        if self.c == '"':
            self._skip_string()
            return
        if self.c == "{":
            self._skip_object()
            return
        if self.c == "[":
            self._skip_array()
            return
        if self.c in "-0123456789":
            self._skip_number()
            return
        if self.c == "t":
            self._skip_literal("true")
            return
        if self.c == "f":
            self._skip_literal("false")
            return
        if self.c == "n":
            self._skip_literal("null")
            return
        raise PerformanceDropAuthorizationError("unrecognized JSON value")

    def _skip_object(self) -> None:
        if self.c != "{":
            raise PerformanceDropAuthorizationError("expected object")
        self._advance()
        self._skip_ws()
        if self.c == "}":
            self._advance()
            return
        while True:
            self._skip_ws()
            self._skip_string()
            self._skip_ws()
            if self.c != ":":
                raise PerformanceDropAuthorizationError("expected colon")
            self._advance()
            self.skip_value()
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "}":
                self._advance()
                return
            raise PerformanceDropAuthorizationError("expected comma or object end")

    def _skip_array(self) -> None:
        if self.c != "[":
            raise PerformanceDropAuthorizationError("expected array")
        self._advance()
        self._skip_ws()
        if self.c == "]":
            self._advance()
            return
        while True:
            self.skip_value()
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "]":
                self._advance()
                return
            raise PerformanceDropAuthorizationError("expected comma or array end")

    def parse_int(self) -> int:
        self._skip_ws()
        start = self.c
        buf = []
        if self.c == "-":
            buf.append(self.c)
            self._advance()
        while self.c and self.c.isdigit():
            buf.append(self.c)
            self._advance()
        if not buf or (buf[0] == "-" and len(buf) == 1):
            raise PerformanceDropAuthorizationError(f"expected int, got {start!r}")
        return int("".join(buf))

    def extract_selected(self, wanted: set[tuple[str, int]]) -> dict[tuple[str, int], dict[str, str]]:
        found: dict[tuple[str, int], dict[str, str]] = {}
        self._skip_ws()
        if self.c != "{":
            raise PerformanceDropAuthorizationError("dataset root must be an object")
        self._advance()
        self._skip_ws()
        if self.c == "}":
            return found
        while True:
            self._skip_ws()
            pid = self._parse_string()
            self._skip_ws()
            if self.c != ":":
                raise PerformanceDropAuthorizationError("expected colon after patient id")
            self._advance()
            self._read_patient(pid, wanted, found)
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "}":
                self._advance()
                break
            raise PerformanceDropAuthorizationError("expected comma or root end")
        return found

    def _read_patient(
        self,
        pid: str,
        wanted: set[tuple[str, int]],
        found: dict[tuple[str, int], dict[str, str]],
    ) -> None:
        self._skip_ws()
        if self.c != "{":
            raise PerformanceDropAuthorizationError("patient record must be an object")
        self._advance()
        self._skip_ws()
        if self.c == "}":
            self._advance()
            return
        while True:
            self._skip_ws()
            key = self._parse_string()
            self._skip_ws()
            if self.c != ":":
                raise PerformanceDropAuthorizationError("expected colon")
            self._advance()
            if key == "questions":
                self._read_questions(pid, wanted, found)
            else:
                self.skip_value()
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "}":
                self._advance()
                return
            raise PerformanceDropAuthorizationError("expected comma or patient end")

    def _read_questions(
        self,
        pid: str,
        wanted: set[tuple[str, int]],
        found: dict[tuple[str, int], dict[str, str]],
    ) -> None:
        self._skip_ws()
        if self.c != "[":
            raise PerformanceDropAuthorizationError("questions must be an array")
        self._advance()
        self._skip_ws()
        if self.c == "]":
            self._advance()
            return
        while True:
            self._read_one_question(pid, wanted, found)
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "]":
                self._advance()
                return
            raise PerformanceDropAuthorizationError("expected comma or questions end")

    def _read_one_question(
        self,
        pid: str,
        wanted: set[tuple[str, int]],
        found: dict[tuple[str, int], dict[str, str]],
    ) -> None:
        self._skip_ws()
        if self.c != "{":
            raise PerformanceDropAuthorizationError("question must be an object")
        self._advance()
        qno: int | None = None
        kept: dict[str, str] = {}
        self._skip_ws()
        if self.c == "}":
            self._advance()
            return
        while True:
            self._skip_ws()
            key = self._parse_string()
            self._skip_ws()
            if self.c != ":":
                raise PerformanceDropAuthorizationError("expected colon in question")
            self._advance()
            self._skip_ws()
            if key == QUESTION_INDEX_KEY:
                qno = self.parse_int()
            elif key in ALLOWED_VALUE_KEYS:
                if self.c != '"':
                    raise PerformanceDropAuthorizationError("allowed question fields must be strings")
                kept[key] = self._parse_string()
            else:
                self.skip_value()
            self._skip_ws()
            if self.c == ",":
                self._advance()
                continue
            if self.c == "}":
                self._advance()
                break
            raise PerformanceDropAuthorizationError("expected comma or question end")
        if qno is None:
            return
        if qno < 0 or qno > 9:
            return
        ident = (pid, qno)
        if ident in wanted:
            missing = [k for k in ALLOWED_QUESTION_FIELDS if k not in kept]
            if missing:
                raise PerformanceDropAuthorizationError("allowed fields missing for a selected item")
            extra = [k for k in kept if k not in ALLOWED_VALUE_KEYS]
            if extra:
                raise PerformanceDropAuthorizationError("non-whitelisted fields kept")
            found[ident] = {k: kept[k] for k in ALLOWED_QUESTION_FIELDS}


def extract_selected_question_fields(
    path,
    wanted: Iterable[tuple[str, int]],
    *,
    extract_question_fields: bool,
    open_longhealth: bool,
    tasks_2_3_authorized: bool = False,
) -> dict[tuple[str, int], dict[str, str]]:
    if extract_question_fields is not True or open_longhealth is not True:
        raise PerformanceDropAuthorizationError("bounded question-field extraction is not authorized")
    if tasks_2_3_authorized:
        raise PerformanceDropAuthorizationError("Tasks 2/3 are not authorized")
    wanted_set = {(str(p), int(q)) for p, q in wanted}
    for _pid, qno in wanted_set:
        if qno < 0 or qno > 9:
            raise PerformanceDropAuthorizationError("question indices 10–19 are blocked")
    with open(path, "r", encoding="utf-8") as fh:
        found = _Scan(fh).extract_selected(wanted_set)
    missing = wanted_set - set(found)
    if missing:
        raise PerformanceDropAuthorizationError("selected items missing from isolated extraction")
    for rec in found.values():
        if set(rec) != set(ALLOWED_QUESTION_FIELDS):
            raise PerformanceDropAuthorizationError("extracted record is not exactly the six allowed fields")
    return found
