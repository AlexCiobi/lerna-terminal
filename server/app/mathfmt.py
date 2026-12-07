"""Formulas the model writes in simple LaTeX ($\\log_a b = c$), turned into what the screen shows
(log with a real subscript, √, ·, ≤) and what the voice reads ("logaritm în baza a din b egal cu c").

Screen text keeps sub/superscripts as _{...} and ^{...}; the terminal draws them small, below or above the line.
"""

from __future__ import annotations

import re

_GREEK = {
    "alpha": ("α", "alfa"), "beta": ("β", "beta"), "gamma": ("γ", "gama"), "delta": ("δ", "delta"), "Delta": ("Δ", "delta"),
    "epsilon": ("ε", "epsilon"), "theta": ("θ", "teta"), "lambda": ("λ", "lambda"), "mu": ("μ", "miu"), "pi": ("π", "pi"),
    "rho": ("ρ", "ro"), "sigma": ("σ", "sigma"), "Sigma": ("Σ", "suma"), "phi": ("φ", "fi"), "omega": ("ω", "omega"),
    "Omega": ("Ω", "omega"),
}
_SYMBOLS = {
    "cdot": ("·", " ori "), "times": ("×", " ori "), "div": (":", " împărțit la "), "pm": ("±", " plus minus "),
    "le": ("≤", " mai mic sau egal cu "), "leq": ("≤", " mai mic sau egal cu "), "ge": ("≥", " mai mare sau egal cu "),
    "geq": ("≥", " mai mare sau egal cu "), "ne": ("≠", " diferit de "), "neq": ("≠", " diferit de "),
    "approx": ("≈", " aproximativ egal cu "), "infty": ("∞", " infinit "), "in": ("∈", " aparține lui "),
    "Rightarrow": ("⇒", " rezultă "), "implies": ("⇒", " rezultă "), "Leftrightarrow": ("⇔", " dacă și numai dacă "),
    "iff": ("⇔", " dacă și numai dacă "), "to": ("→", " tinde la "), "rightarrow": ("→", " "), "degree": ("°", " grade "),
    "circ": ("°", " grade "), "%": ("%", " la sută "), "quad": (" ", " "), "qquad": (" ", " "), ",": (" ", " "), ";": (" ", " "),
    "!": ("", ""), " ": (" ", " "), "left": ("", ""), "right": ("", ""), "displaystyle": ("", ""),
}
_FUNCS = {"log": "logaritm", "ln": "logaritm natural", "lg": "logaritm zecimal", "sin": "sinus", "cos": "cosinus",
          "tg": "tangentă", "tan": "tangentă", "ctg": "cotangentă", "cot": "cotangentă", "lim": "limită"}
_SPOKEN_OPS = {"=": " egal cu ", "+": " plus ", "<": " mai mic decât ", ">": " mai mare decât ", "*": " ori ",
               "/": " supra ", "≤": " mai mic sau egal cu ", "≥": " mai mare sau egal cu ", "≠": " diferit de ",
               "·": " ori ", "×": " ori ", "√": " radical din ", "π": " pi ", "∞": " infinit "}


class _Reader:
    def __init__(self, s: str, speech: bool):
        self.s, self.i, self.speech = s, 0, speech

    def peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def group(self) -> str:
        """The next argument: {...}, a \\command, a number or one character (raw source)."""
        while self.peek() == " ":
            self.i += 1
        if self.peek() == "{":
            depth, start = 0, self.i
            while self.i < len(self.s):
                c = self.s[self.i]
                depth += c == "{"
                depth -= c == "}"
                self.i += 1
                if depth == 0:
                    return self.s[start + 1 : self.i - 1]
            return self.s[start + 1 :]
        if self.peek() == "\\":
            m = re.match(r"\\[A-Za-z]+", self.s[self.i :])
            if m:
                self.i += len(m.group(0))
                return m.group(0)
        m = re.match(r"\d+(?:[.,]\d+)?|.", self.s[self.i :])
        if not m:
            return ""
        self.i += len(m.group(0))
        return m.group(0)

    def operand(self) -> str:
        """What a function applies to: (…) or one argument."""
        while self.peek() == " ":
            self.i += 1
        if self.peek() == "(":
            depth, start = 0, self.i
            while self.i < len(self.s):
                depth += self.s[self.i] == "("
                depth -= self.s[self.i] == ")"
                self.i += 1
                if depth == 0:
                    break
            return self.s[start : self.i]
        return self.group()


def _conv(src: str, speech: bool) -> str:
    r = _Reader(src, speech)
    out: list[str] = []
    while r.i < len(r.s):
        c = r.peek()
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", r.s[r.i :])
            assert m
            r.i += len(m.group(0))
            out.append(_command(m.group(1), r))
        elif c == "^":
            r.i += 1
            arg = _conv(r.group(), speech).strip()
            if speech:
                out.append(" la pătrat " if arg == "2" else " la cub " if arg == "3" else f" la puterea {arg} ")
            else:
                out.append(f"^{{{arg}}}")
        elif c == "_":
            r.i += 1
            arg = _conv(r.group(), speech).strip()
            out.append(f" {arg} " if speech else f"_{{{arg}}}")
        elif c == "{":
            out.append(_conv(r.group(), speech))
        elif c == "}":
            r.i += 1
        elif re.match(r"(log|ln|lg|sin|cos|tg|ctg|tan|lim)(?![A-Za-z])", r.s[r.i :]) and not (out and out[-1][-1:].isalpha()):
            name = re.match(r"[a-z]+", r.s[r.i :]).group(0)
            r.i += len(name)
            out.append(_function(name, r))
        elif speech and c == "-":
            r.i += 1
            prev = "".join(out).strip()
            out.append(" minus " if prev else "minus ")
        elif speech and c in _SPOKEN_OPS:
            r.i += 1
            out.append(_SPOKEN_OPS[c])
        elif speech and c in "()[]":
            r.i += 1
            out.append(" ")
        elif not speech and r.s.startswith(("<=", ">=", "!="), r.i):
            out.append({"<=": " ≤ ", ">=": " ≥ ", "!=": " ≠ "}[r.s[r.i : r.i + 2]])
            r.i += 2
        elif speech and c.isascii() and c.isalpha():
            run = re.match(r"[A-Za-z]+", r.s[r.i :]).group(0)
            r.i += len(run)
            # 4ac, xy: variables side by side, said one by one; longer runs are words
            out.append(" " + " ".join(run) + " " if 2 <= len(run) <= 3 and run.islower() else run)
        elif not speech and c == "*":
            r.i += 1
            out.append("·")
        else:
            r.i += 1
            out.append(c)
    return "".join(out)


def _command(name: str, r: _Reader) -> str:
    speech = r.speech
    if name in ("frac", "dfrac", "tfrac"):
        a, b = _conv(r.group(), speech).strip(), _conv(r.group(), speech).strip()
        if speech:
            return f" {a} supra {b} "
        wrap = lambda x: x if re.fullmatch(r"[\w.,^{}_√π]+", x) else f"({x})"  # noqa: E731
        return f"{wrap(a)}/{wrap(b)}"
    if name == "sqrt":
        n = ""
        if r.peek() == "[":
            end = r.s.find("]", r.i)
            n, r.i = r.s[r.i + 1 : end], end + 1
        x = _conv(r.group(), speech).strip()
        if speech:
            return f" radical de ordinul {n} din {x} " if n else f" radical din {x} "
        x = x if re.fullmatch(r"[\w.,^{}]+", x) else f"({x})"
        return (f"^{{{n}}}" if n else "") + f"√{x}"
    if name in ("text", "mathrm", "mathbf", "operatorname", "textbf"):
        return _conv(r.group(), speech)
    if name in _FUNCS:
        return _function(name, r)
    if name in _GREEK:
        return _GREEK[name][1 if speech else 0] + (" " if speech else "")
    if name in _SYMBOLS:
        return _SYMBOLS[name][1 if speech else 0]
    return name


def _function(name: str, r: _Reader) -> str:
    """log_a b, ln x, sin x: the voice says 'logaritm în baza a din b'."""
    speech = r.speech
    base = ""
    while r.peek() == " ":
        r.i += 1
    if r.peek() == "_":
        r.i += 1
        base = _conv(r.group(), speech).strip()
    arg = _conv(r.operand(), speech).strip()
    if not speech:
        sep = "" if arg.startswith("(") else " "
        return f"{name}_{{{base}}}{sep}{arg}" if base else f"{name}{sep}{arg}"
    words = _FUNCS[name]
    if name == "lim":
        return f" {words} când {base} " + (f"din {arg} " if arg else "")
    return f" {words} în baza {base} din {arg} " if base else f" {words} din {arg} "


# $...$, \(...\), \[...\]: what the model is told to use for formulas
_SPAN = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.S)
# the same written bare in a sentence: log_2 8, \log_a b, a^2, x^{n+1}, \sqrt{x}, \frac{1}{2}
_BARE = re.compile(
    r"\\?(?:log|ln|lg)(?:_(?:\{[^}]*\}|\w))?(?![A-Za-zăâîșț])\s*(?:\([^)]*\)|\w+)"
    r"|\\(?:sqrt|frac|dfrac)(?:\[[^\]]*\])?(?:\{[^{}]*\})+"
    r"|\\[A-Za-z]+"
    r"|[\w)]+\^(?:\{[^}]*\}|-?\w+)"
    r"|\w+_\{[^}]*\}"
)


def _apply(text: str, speech: bool) -> str:
    def span(m: re.Match) -> str:
        inner = next(g for g in m.groups() if g is not None)
        return _conv(inner, speech)

    parts, last = [], 0
    for m in _SPAN.finditer(text):  # bare formulas only outside $...$, never inside what was just converted
        parts += [_BARE.sub(lambda b: _conv(b.group(0), speech), text[last : m.start()]), span(m)]
        last = m.end()
    parts.append(_BARE.sub(lambda b: _conv(b.group(0), speech), text[last:]))
    text = "".join(parts)
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"\s+([,.;:!?])", r"\1", text)).strip()


def has_math(text: str) -> bool:
    return bool(_SPAN.search(text) or _BARE.search(text))


def for_screen(text: str) -> str:
    """'$\\log_a b = c$' -> 'log_{a} b = c' (the terminal draws _{a} as a subscript)."""
    return _apply(text, speech=False) if has_math(text) else text


def for_speech(text: str) -> str:
    """'$\\log_a b = c$' -> 'logaritm în baza a din b egal cu c'."""
    return _apply(text, speech=True) if has_math(text) else text
