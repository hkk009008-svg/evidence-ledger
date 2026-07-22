#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

API_SHA256 = "1c0f4f58632e14243f373c36abb3a78b08807cdd9dccd54eeb3cc8a16d5503a6"
SECTIONS = {
    "6.1 Normal command request and response": (
        "normal-command.json",
        "normal-response.json",
    ),
    "6.2 Replay response": ("replay-response.json",),
    "6.3 Empty/null read": ("empty-read.json",),
    "6.4 Stale head": ("stale-head-error.json",),
    "6.5 Policy inactive": ("policy-inactive-error.json",),
    "6.6 Unknown field": ("unknown-field-error.json",),
    "6.7 Payload limit": ("payload-limit-error.json",),
    "6.8 Confirmed-absent recovery": ("confirmed-absent.json",),
    "6.9 Missing-scenario comparison": ("comparison-missing-scenario.json",),
}


class GoldenError(RuntimeError):
    pass


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise GoldenError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _constant(value: str) -> object:
    raise GoldenError(f"non-JSON constant: {value}")


def _synthetic(value: object, path: str = "/") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                key in {"name_ko", "title", "label_ko"}
                and isinstance(item, str)
                and "합성" not in item
            ):
                raise GoldenError(f"non-synthetic label at {path}{key}")
            _synthetic(item, f"{path}{key}/")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _synthetic(item, f"{path}{index}/")
    elif (
        isinstance(value, str)
        and "://" in value
        and not value.startswith("synthetic://")
    ):
        raise GoldenError(f"non-synthetic reference at {path}")


def extract(api: pathlib.Path, out: pathlib.Path) -> None:
    raw = api.read_bytes()
    if hashlib.sha256(raw).hexdigest() != API_SHA256:
        raise GoldenError("API SHA-256 mismatch")
    text = raw.decode("utf-8")
    heading_re = re.compile(r"^### (6\.[1-9] .+)$", re.MULTILINE)
    headings = list(heading_re.finditer(text))
    found = [match.group(1) for match in headings]
    if found != list(SECTIONS):
        raise GoldenError(f"missing, duplicate, or reordered headings: {found!r}")
    payloads: dict[str, bytes] = {}
    for index, match in enumerate(headings):
        end = (
            headings[index + 1].start()
            if index + 1 < len(headings)
            else text.find("\n## 7.", match.end())
        )
        if end < 0:
            raise GoldenError("missing API section 7 boundary")
        section = text[match.end() : end]
        blocks = re.findall(r"```json\n(.*?)\n```", section, flags=re.DOTALL)
        names = SECTIONS[match.group(1)]
        if len(blocks) != len(names):
            raise GoldenError(f"wrong JSON block count for {match.group(1)}")
        for name, block in zip(names, blocks, strict=True):
            try:
                value = json.loads(
                    block,
                    object_pairs_hook=_object,
                    parse_constant=_constant,
                )
            except (json.JSONDecodeError, UnicodeError) as error:
                raise GoldenError(f"invalid JSON in {name}: {error}") from error
            _synthetic(value)
            payloads[name] = (
                json.dumps(
                    value,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                + "\n"
            ).encode("utf-8")
    expected = {name for names in SECTIONS.values() for name in names}
    if set(payloads) != expected:
        raise GoldenError("fixture inventory mismatch")
    out.mkdir(parents=True, exist_ok=True)
    extras = {path.name for path in out.glob("*.json")} - expected
    if extras:
        raise GoldenError(f"unexpected existing fixture(s): {sorted(extras)}")
    for name in sorted(payloads):
        (out / name).write_bytes(payloads[name])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--api",
        type=pathlib.Path,
        default=pathlib.Path("docs/domain/ppl-offer-api-v1.md"),
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("tests/fixtures/ppl_offer_api_v1"),
    )
    args = parser.parse_args(argv)
    try:
        extract(args.api, args.out)
    except GoldenError as error:
        print(f"PPL golden extraction failed: {error}", file=sys.stderr)
        return 1
    print(f"wrote 10 synthetic fixtures to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
