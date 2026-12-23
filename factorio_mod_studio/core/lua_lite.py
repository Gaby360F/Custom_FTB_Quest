"""Read the literal subset of Lua used by Factorio prototype declarations."""

import re


class RawLua(str):
    """An expression that is not a literal and must remain unchanged."""


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    def skip(self) -> None:
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char.isspace():
                self.pos += 1
                continue
            if self.text.startswith("--[[", self.pos):
                end = self.text.find("]]", self.pos + 4)
                self.pos = len(self.text) if end < 0 else end + 2
                continue
            if self.text.startswith("--", self.pos):
                end = self.text.find("\n", self.pos + 2)
                self.pos = len(self.text) if end < 0 else end + 1
                continue
            break

    def parse_value(self):
        self.skip()
        if self.pos >= len(self.text):
            raise ValueError("missing Lua value")
        char = self.text[self.pos]
        if char == "{":
            return self.parse_table()
        if char in {"\"", "'"}:
            return self.parse_string()
        if self.text.startswith("[[", self.pos):
            return self.parse_long_string()
        number = re.match(r"-?(?:\d+(?:\.\d*)?|\.\d+)", self.text[self.pos:])
        if number:
            raw = number.group(0)
            self.pos += len(raw)
            return float(raw) if "." in raw else int(raw)
        identifier = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos:])
        if identifier:
            word = identifier.group(0)
            self.pos += len(word)
            if word == "true":
                return True
            if word == "false":
                return False
            if word == "nil":
                return None
            return RawLua(word)
        return self.parse_raw()

    def parse_string(self) -> str:
        quote = self.text[self.pos]
        self.pos += 1
        result = []
        while self.pos < len(self.text):
            char = self.text[self.pos]
            self.pos += 1
            if char == quote:
                return "".join(result)
            if char == "\\" and self.pos < len(self.text):
                escaped = self.text[self.pos]
                self.pos += 1
                result.append({"n": "\n", "r": "\r", "t": "\t"}.get(escaped, escaped))
            else:
                result.append(char)
        raise ValueError("unterminated Lua string")

    def parse_long_string(self) -> str:
        end = self.text.find("]]", self.pos + 2)
        if end < 0:
            raise ValueError("unterminated Lua long string")
        result = self.text[self.pos + 2:end]
        self.pos = end + 2
        return result

    def parse_raw(self) -> RawLua:
        start = self.pos
        depth = 0
        quote = ""
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if quote:
                if char == "\\":
                    self.pos += 2
                    continue
                if char == quote:
                    quote = ""
            elif char in {"\"", "'"}:
                quote = char
            elif char in "{[(":
                depth += 1
            elif char == ")" and depth:
                depth -= 1
            elif char in "}]":
                if depth == 0 and char == "}":
                    break
                depth = max(0, depth - 1)
            elif depth == 0 and char in ",;":
                break
            self.pos += 1
        if self.pos == start:
            self.pos += 1
        return RawLua(self.text[start:self.pos].strip())

    def parse_table(self):
        self.pos += 1
        keyed = {}
        array = []
        has_keys = False
        while self.pos < len(self.text):
            self.skip()
            if self.pos >= len(self.text):
                break
            char = self.text[self.pos]
            if char == "}":
                self.pos += 1
                break
            if char in ",;":
                self.pos += 1
                continue
            key = None
            if char == "[":
                self.pos += 1
                key = self.parse_value()
                self.skip()
                if self.pos < len(self.text) and self.text[self.pos] == "]":
                    self.pos += 1
                self.skip()
                if self.pos < len(self.text) and self.text[self.pos] == "=":
                    self.pos += 1
                else:
                    key = None
            else:
                saved = self.pos
                identifier = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos:])
                if identifier:
                    self.pos += len(identifier.group(0))
                    self.skip()
                    if self.pos < len(self.text) and self.text[self.pos] == "=":
                        key = identifier.group(0)
                        self.pos += 1
                    else:
                        self.pos = saved
            if key is not None:
                value = self.parse_value()
                keyed[str(key)] = value
                has_keys = True
            else:
                array.append(self.parse_value())
            self.skip()
            if self.pos < len(self.text) and self.text[self.pos] in ",;":
                self.pos += 1
        if has_keys:
            for index, value in enumerate(array):
                keyed[index] = value
            return keyed
        return array


def parse_lua_table(text: str):
    start = text.find("{")
    if start < 0:
        return None
    parser = _Parser(text[start:])
    try:
        return parser.parse_value()
    except (ValueError, IndexError):
        return None
