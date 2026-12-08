"""A minimal Paradox script reader shared by the tools/ scripts.

parse(tokenize(text)) gives a list of (key, op, value) entries: value is a string, or a nested
list for a { } block; a bare word in a block is (word, None, None), and an anonymous { } block
is (None, None, list). Comments are dropped. Enough for reading definitions, not for rewriting
files (layout and comments are lost).
"""
import re

TOKEN = re.compile(r'"[^"]*"|[{}=]|[<>]=?|[^\s{}=<>"]+')


def tokenize(text):
    text = re.sub(r'#[^\n]*', '', text)
    return [t.strip('"') if t.startswith('"') else t for t in TOKEN.findall(text)]


def parse(tokens, i=0):
    """Parse Paradox script into a list of (key, op, value); value is a str or a nested list."""
    out = []
    while i < len(tokens):
        t = tokens[i]
        if t == '}':
            return out, i + 1
        if t == '{':
            v, i = parse(tokens, i + 1)
            out.append((None, None, v))
        elif i + 1 < len(tokens) and tokens[i + 1] in ('=', '<', '>', '<=', '>='):
            op = tokens[i + 1]
            if tokens[i + 2] == '{':
                v, i = parse(tokens, i + 3)
            else:
                v, i = tokens[i + 2], i + 3
            out.append((t, op, v))
        else:
            out.append((t, None, None))
            i += 1
    return out, i


def get(block, key, default=None):
    for k, _, v in block:
        if k == key:
            return v
    return default
