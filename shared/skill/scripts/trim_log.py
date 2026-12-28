#!/usr/bin/env python3
"""Shrink a build, test or CI log before an agent reads it.

Usage: trim_log.py LOG [--before 3] [--after 10] [--tail 40] [--max-lines 200]
       some_command 2>&1 | trim_log.py -

Keeps lines that look like errors with the lines around them, whole Python
tracebacks and the end of the log. Line numbers refer to the original.
"""
import argparse
import re
import sys

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
TIMESTAMP = re.compile(r"^\s*\[?\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d[^\s\]]*\]? ?")
HARMLESS = re.compile(r"(?i)\b(?:0|no)\s+(?:errors?|failures?|failed)\b")
SIGNAL = re.compile(
    r"(?i)error|failed|failure|fatal|exception|traceback|panic|went wrong|caused by|"
    r"npm err!|segmentation fault|out of memory|oomkilled|exit (?:code|status) [1-9]|"
    r"non-zero|assert|^\s*E\s{2,}|\* try:|\bhint:|✗|✘"
)
MAX_TRACEBACK = 80


def clean(raw, width):
    line = ANSI.sub("", raw.rstrip("\r\n"))
    if "\r" in line:  # progress bars: keep the final state
        line = line.rstrip("\r").split("\r")[-1]
    if len(line) <= width:
        return line
    hit = SIGNAL.search(line)
    start = max(0, hit.start() - width // 3) if hit else 0
    return f"{'…' if start else ''}{line[start:start + width]} …[{len(line) - width} chars cut]"


def traceback_end(lines, start):
    """Index of the exception line that closes the traceback opened at `start`."""
    i = start + 1
    while i < len(lines) - 1 and i - start < MAX_TRACEBACK:
        text = TIMESTAMP.sub("", lines[i])
        if text.strip() and text[0] not in " \t":
            break
        i += 1
    return min(i, len(lines) - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", help="log file, or - for stdin")
    parser.add_argument("--before", type=int, default=3)
    parser.add_argument("--after", type=int, default=10)
    parser.add_argument("--tail", type=int, default=40)
    parser.add_argument("--max-lines", type=int, default=200)
    parser.add_argument("--width", type=int, default=300)
    args = parser.parse_args()

    if args.log == "-":
        data = sys.stdin.buffer.read()
    else:
        with open(args.log, "rb") as handle:
            data = handle.read()
    lines = [clean(raw, args.width) for raw in data.decode("utf-8", "replace").split("\n")]
    if lines and not lines[-1]:
        lines.pop()

    hits = [i for i, line in enumerate(lines) if SIGNAL.search(HARMLESS.sub("", line))]
    # A flood of one repeated error must not push a different one out of the output.
    kinds = {}
    for i in hits:
        kinds.setdefault(re.sub(r"\d+", "#", TIMESTAMP.sub("", lines[i])), []).append(i)
    picked = sorted(i for found in kinds.values() for i in (found if len(found) <= 3 else found[:2] + found[-1:]))

    keep = set()
    for i in picked:
        line = lines[i]
        end = i + args.after
        if "Traceback (most recent call last)" in line:
            end = max(end, traceback_end(lines, i))
        keep.update(range(max(0, i - args.before), min(len(lines), end + 1)))

    tail = set(range(max(0, len(lines) - args.tail), len(lines)))
    body = sorted(keep - tail)
    budget = max(args.max_lines - len(tail), 20)
    omitted = max(0, len(body) - budget)
    if omitted:  # keep the first failures (often the cause) and the last ones
        body = body[: budget // 2] + body[-(budget - budget // 2):]
    shown = sorted(set(body) | tail)

    note = f", {omitted} matched lines left out in the middle" if omitted else ""
    if len(picked) < len(hits):
        note += ", repeats of one error shown 3 times at most"
    print(f"# trim_log: {args.log}: {len(lines)} lines, {len(hits)} match error patterns "
          f"({len(kinds)} distinct){note}")
    if not hits:
        print(f"# No error pattern found. Showing the last {len(tail)} lines.")
    print("# If the cause is not here, search the original. Do not load it whole.")

    previous, previous_text, repeats = None, None, 0
    for i in shown:
        text = TIMESTAMP.sub("", lines[i])
        adjacent = previous is not None and i == previous + 1
        if adjacent and text == previous_text:
            previous, repeats = i, repeats + 1
            continue
        if repeats:
            print(f"    (+{repeats} identical lines)")
            repeats = 0
        if previous is not None and not adjacent:
            print("---")
        print(f"{i + 1}: {lines[i]}")
        previous, previous_text = i, text
    if repeats:
        print(f"    (+{repeats} identical lines)")


if __name__ == "__main__":
    main()
