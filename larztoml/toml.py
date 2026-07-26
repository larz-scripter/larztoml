"""TOML — read and **write** — in pure Python, back to 3.8.

The standard library gained ``tomllib`` in 3.11, but it only *reads*, and only on
new Pythons. larztoml both parses and serializes TOML, on any supported Python,
with no dependency — tables, arrays of tables, inline tables, typed values
(strings, ints/floats with ``_`` separators and hex/oct/bin, bools, dates and
datetimes), and comments.

    from larztoml import loads, dumps

    cfg = loads('''
    title = "myapp"
    [server]
    host = "localhost"
    port = 8080
    tags = ["a", "b"]
    [[user]]
    name = "Ada"
    ''')
    dumps(cfg)      # back to TOML text
"""

import re
from datetime import date, datetime, time, timezone, timedelta

_DATETIME_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[Tt ](\d{2}):(\d{2}):(\d{2})(\.\d+)?"
    r"(Z|z|[+-]\d{2}:\d{2})?$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(\.\d+)?$")


class TOMLError(ValueError):
    """The document could not be parsed."""


# ------------------------------------------------------------------ load ----

def loads(text):
    """Parse a TOML string into a dict."""
    root = {}
    current = root
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = _strip_comment(lines[i]).strip()
        i += 1
        if not line:
            continue
        if line.startswith("[["):
            path = _split_key(line[2:line.rindex("]]")].strip())
            current = _append_array_table(root, path)
        elif line.startswith("["):
            path = _split_key(line[1:line.rindex("]")].strip())
            current = _descend(root, path)
        else:
            key_part, eq, value_part = line.partition("=")
            if not eq:
                raise TOMLError("expected key = value: %r" % line)
            # collect continuation lines for unbalanced arrays / multiline strings
            while not _complete(value_part):
                if i >= len(lines):
                    raise TOMLError("unterminated value")
                value_part += "\n" + lines[i]
                i += 1
            key = _split_key(key_part.strip())
            target = _descend(current, key[:-1]) if len(key) > 1 else current
            target[key[-1]] = _parse_value(value_part.strip())
    return root


def _strip_comment(line):
    out, quote, i = [], None, 0
    while i < len(line):
        ch = line[i]
        if quote:
            out.append(ch)
            if ch == quote and (quote not in "'\"" or line[i - 1] != "\\"):
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _complete(value):
    """Whether a value fragment has balanced brackets and closed quotes."""
    depth, quote, i = 0, None, 0
    triple = None
    s = value
    while i < len(s):
        if triple:
            if s[i:i + 3] == triple:
                triple = None
                i += 3
                continue
            i += 1
            continue
        ch = s[i]
        if s[i:i + 3] in ('"""', "'''"):
            triple = s[i:i + 3]
            i += 3
            continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        i += 1
    return depth <= 0 and quote is None and triple is None


def _split_key(text):
    keys, cur, quote = [], [], None
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote = ch
        elif ch == ".":
            keys.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    keys.append("".join(cur).strip())
    return [k for k in keys]


def _descend(root, path):
    node = root
    for key in path:
        nxt = node.get(key)
        if isinstance(nxt, list):
            nxt = nxt[-1]
        if not isinstance(nxt, dict):
            nxt = {}
            node[key] = nxt
        node = nxt
    return node


def _append_array_table(root, path):
    parent = _descend(root, path[:-1]) if len(path) > 1 else root
    key = path[-1]
    arr = parent.setdefault(key, [])
    if not isinstance(arr, list):
        raise TOMLError("%r is not an array of tables" % key)
    table = {}
    arr.append(table)
    return table


# -- values ----------------------------------------------------------------

def _parse_value(s):
    s = s.strip()
    if not s:
        raise TOMLError("empty value")
    c = s[0]
    if s[:3] in ('"""', "'''"):
        return _parse_multiline_string(s)
    if c == '"':
        return _unescape(s[1:-1])
    if c == "'":
        return s[1:-1]
    if c == "[":
        return _parse_array(s)
    if c == "{":
        return _parse_inline_table(s)
    if s in ("true", "false"):
        return s == "true"
    dt = _parse_datetime(s)
    if dt is not None:
        return dt
    return _parse_number(s)


def _parse_multiline_string(s):
    q = s[:3]
    body = s[3:-3]
    if body.startswith("\n"):
        body = body[1:]
    return body if q == "'''" else _unescape(body)


def _unescape(s):
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"',
                       "\\": "\\", "b": "\b", "f": "\f"}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            if nxt == "u":
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_number(s):
    low = s.lower()
    if low in ("inf", "+inf"):
        return float("inf")
    if low == "-inf":
        return float("-inf")
    if low in ("nan", "+nan", "-nan"):
        return float("nan")
    t = s.replace("_", "")
    try:
        if t[:2].lower() == "0x":
            return int(t, 16)
        if t[:2].lower() == "0o":
            return int(t, 8)
        if t[:2].lower() == "0b":
            return int(t, 2)
        if re.match(r"^[-+]?\d+$", t):
            return int(t)
        return float(t)
    except ValueError:
        raise TOMLError("bad number: %r" % s)


def _parse_datetime(s):
    m = _DATETIME_RE.match(s)
    if m:
        y, mo, d, h, mi, se = (int(m.group(i)) for i in range(1, 7))
        micro = int(round(float(m.group(7)) * 1e6)) if m.group(7) else 0
        tz = None
        off = m.group(8)
        if off in ("Z", "z"):
            tz = timezone.utc
        elif off:
            sign = 1 if off[0] == "+" else -1
            oh, om = int(off[1:3]), int(off[4:6])
            tz = timezone(sign * timedelta(hours=oh, minutes=om))
        return datetime(y, mo, d, h, mi, se, micro, tz)
    m = _DATE_RE.match(s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = _TIME_RE.match(s)
    if m:
        micro = int(round(float(m.group(4)) * 1e6)) if m.group(4) else 0
        return time(int(m.group(1)), int(m.group(2)), int(m.group(3)), micro)
    return None


def _split_top(s):
    parts, depth, quote, cur, i = [], 0, None, [], 0
    triple = None
    while i < len(s):
        if triple:
            cur.append(s[i])
            if s[i:i + 3] == triple:
                cur.extend(s[i + 1:i + 3])
                i += 3
                triple = None
                continue
            i += 1
            continue
        ch = s[i]
        if s[i:i + 3] in ('"""', "'''"):
            triple = s[i:i + 3]
            cur.append(ch)
            i += 1
            continue
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in "[{":
            depth += 1
            cur.append(ch)
        elif ch in "]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_array(s):
    inner = s[1:s.rindex("]")].strip()
    # strip newlines/whitespace between elements
    inner = re.sub(r"\n", " ", inner)
    return [_parse_value(p) for p in _split_top(inner)] if inner.strip() else []


def _parse_inline_table(s):
    inner = s[1:s.rindex("}")].strip()
    out = {}
    for pair in _split_top(inner):
        if not pair:
            continue
        k, _, v = pair.partition("=")
        keys = _split_key(k.strip())
        target = _descend(out, keys[:-1]) if len(keys) > 1 else out
        target[keys[-1]] = _parse_value(v.strip())
    return out


# ------------------------------------------------------------------ dump ----

def dumps(obj):
    """Serialize a dict to TOML text."""
    lines = []
    _dump_table(obj, [], lines)
    return "\n".join(lines).strip("\n") + "\n"


def _dump_table(table, path, lines):
    scalars, subtables, arraytables = {}, {}, {}
    for k, v in table.items():
        if isinstance(v, dict):
            subtables[k] = v
        elif isinstance(v, list) and v and all(isinstance(i, dict) for i in v):
            arraytables[k] = v
        else:
            scalars[k] = v
    if path and (scalars or not (subtables or arraytables)):
        lines.append("[%s]" % ".".join(_dump_key(k) for k in path))
    for k, v in scalars.items():
        lines.append("%s = %s" % (_dump_key(k), _dump_value(v)))
    if path and scalars:
        lines.append("")
    for k, v in subtables.items():
        _dump_table(v, path + [k], lines)
    for k, arr in arraytables.items():
        for item in arr:
            lines.append("[[%s]]" % ".".join(_dump_key(x) for x in path + [k]))
            _dump_table(item, [], lines)
            lines.append("")


def _dump_key(k):
    return k if re.match(r"^[A-Za-z0-9_-]+$", str(k)) else '"%s"' % k


def _dump_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (datetime, date, time)):
        return v.isoformat()
    if isinstance(v, list):
        return "[%s]" % ", ".join(_dump_value(x) for x in v)
    if isinstance(v, dict):
        return "{%s}" % ", ".join("%s = %s" % (_dump_key(k), _dump_value(x))
                                  for k, x in v.items())
    s = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"%s"' % s
