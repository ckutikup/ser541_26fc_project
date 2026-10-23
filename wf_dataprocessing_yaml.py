import re

# Small YAML reader for GitHub Actions workflow files.
# PyYAML isn't on the allowed package list, so this handles the subset that
# workflow files actually use: nested maps, lists, block scalars (| and >),
# flow lists and maps like [a, b] and {a: b} (also across lines), quoted
# strings, and simple anchors/aliases (&name, *name, <<: *name).

KEY_RE = re.compile(r"""^("[^"]*"|'[^']*'|[^\s"'#\[\]{}&*!|>][^:#]*?)\s*:(?:\s+|$)(.*)$""")
anchors = {}


def strip_comment(line):
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'" and (i == 0 or line[i - 1] in " \t:-[{,"):
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def tokenize(text):
    raw = text.replace("\t", "    ").splitlines()
    items = []
    i = 0
    while i < len(raw):
        line = strip_comment(raw[i])
        if not line.strip() or line.strip() in ("---", "..."):
            i += 1
            continue
        indent = len(line) - len(line.lstrip())
        content = line.strip()
        if re.search(r"(^-|:)\s*(&\S+\s+)?[|>][-+0-9]*$", content):
            # block scalar, its body is everything indented deeper than the key
            base = indent
            if content.startswith("- ") and KEY_RE.match(content[2:].lstrip()):
                base = indent + len(content) - len(content[1:].lstrip())
            folded = content.rstrip("-+0123456789").endswith(">")
            content = re.sub(r"\s*[|>][-+0-9]*$", "", content)
            body = []
            i += 1
            while i < len(raw):
                nxt = raw[i].replace("\t", "    ")
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= base:
                    break
                body.append(nxt)
                i += 1
            while body and not body[-1].strip():
                body.pop()
            pad = min((len(b) - len(b.lstrip()) for b in body if b.strip()), default=0)
            body = [b[pad:] for b in body]
            block = " ".join(b.strip() for b in body) if folded else "\n".join(body)
            items.append([indent, content, block])
            continue
        items.append([indent, content, None])
        i += 1
    return items


def scalar(text):
    text = text.strip()
    if text in ("~", "null", "Null", "NULL"):
        return None
    if text.startswith("*") and text[1:] in anchors:
        return anchors[text[1:]]
    if len(text) >= 2 and text[0] == text[-1] == '"':
        # double quotes allow escapes like \n and \"
        escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/"}
        return re.sub(r"\\(.)", lambda m: escapes.get(m.group(1), m.group(0)), text[1:-1])
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if text.startswith("[") and text.endswith("]"):
        return [scalar(x) for x in split_flow(text[1:-1])]
    if text.startswith("{") and text.endswith("}"):
        result = {}
        for part in split_flow(text[1:-1]):
            key, _, value = part.partition(":")
            result[scalar(key)] = scalar(value) if value.strip() else None
        return result
    return text


def split_flow(inner):
    # split "a, [b, c], {d: e}" on the commas that aren't nested or quoted
    parts, depth, quote, start = [], 0, None, 0
    for i, ch in enumerate(inner):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(inner[start:i])
            start = i + 1
    parts.append(inner[start:])
    return [x.strip() for x in parts if x.strip()]


def is_item(content):
    return content == "-" or content.startswith("- ")


def balanced(text):
    return text.count("[") <= text.count("]") and text.count("{") <= text.count("}")


def gather(items, i, indent, text):
    # pull in continuation lines for flow lists and plain multi-line scalars
    i += 1
    while i < len(items) and (items[i][0] > indent or not balanced(text)):
        text = text + " " + items[i][1]
        i += 1
    return text, i


def parse_node(items, i, indent):
    content = items[i][1]
    if is_item(content):
        return parse_list(items, i, indent)
    if not KEY_RE.match(content):
        # a bare scalar or flow list sitting on its own line(s)
        text, i = gather(items, i, indent - 1, content)
        return scalar(text), i
    return parse_map(items, i, indent)


def parse_value(items, i, indent, rest, block):
    # value after "key:" or "- "; returns (value, next index)
    anchor = None
    m = re.match(r"^&(\S+)\s*(.*)$", rest)
    if m:
        anchor, rest = m.group(1), m.group(2)
    if block is not None:
        value, i = block, i + 1
    elif rest == "":
        value, i = None, i + 1
        if i < len(items):
            nxt = items[i]
            # a list is allowed at the same indent as its parent key
            if nxt[0] > indent or (nxt[0] == indent and is_item(nxt[1])):
                value, i = parse_node(items, i, nxt[0])
    else:
        text, i = gather(items, i, indent, rest)
        value = scalar(text)
    if anchor:
        anchors[anchor] = value
    return value, i


def parse_map(items, i, indent):
    result = {}
    while i < len(items) and items[i][0] == indent and not is_item(items[i][1]):
        m = KEY_RE.match(items[i][1])
        if not m:
            i += 1
            continue
        key = scalar(m.group(1))
        value, i = parse_value(items, i, indent, m.group(2).strip(), items[i][2])
        if key == "<<" and isinstance(value, dict):
            for k, v in value.items():
                result.setdefault(k, v)
        else:
            result[key] = value
    return result, i


def parse_list(items, i, indent):
    result = []
    while i < len(items) and items[i][0] == indent and is_item(items[i][1]):
        rest = items[i][1][1:].strip()
        block = items[i][2]
        if block is not None and (rest == "" or rest.startswith("&")):
            result.append(block)
            i += 1
        elif rest == "":
            value, i = parse_value(items, i, indent, "", None)
            result.append(value)
        elif KEY_RE.match(rest) and rest[0] not in "\"'[{":
            # "- key: value" starts a map, the rest of its keys line up with "key"
            new_indent = indent + (len(items[i][1]) - len(rest))
            items[i] = [new_indent, rest, block]
            value, i = parse_map(items, i, new_indent)
            result.append(value)
        else:
            value, i = parse_value(items, i, indent, rest, None)
            result.append(value)
    return result, i


def load_yaml(text):
    anchors.clear()
    items = tokenize(text)
    if not items:
        return {}
    value, _ = parse_node(items, 0, items[0][0])
    return value
