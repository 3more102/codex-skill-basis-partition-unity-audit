#!/usr/bin/env python3
"""Exact, read-only sampled basis identity audit."""
import argparse
from fractions import Fraction
import json
import os
import re
import stat
import sys

MAX_BYTES = 1 << 20
MAX_WEIGHTS = 16_384
RATIONAL = re.compile(r"-?(0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12}|/[1-9][0-9]{0,11})?")
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,95}")
EXIT = {"PASS": 0, "FAIL": 1, "REVIEW": 2}
LEVEL = {"PASS": 0, "REVIEW": 1, "FAIL": 2}


class Invalid(ValueError):
    pass


def fingerprint(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read_stable(path):
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise Invalid("POSIX no-follow/nonblocking read required")
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
        raise Invalid("not a bounded regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        opened = os.fstat(fd)
        if fingerprint(before) != fingerprint(opened):
            raise Invalid("file changed before open")
        chunks, remaining = [], MAX_BYTES + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 65_536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        after = os.fstat(fd)
        final = os.lstat(path)
        if (fingerprint(opened) != fingerprint(after) or
                fingerprint(after) != fingerprint(final) or len(data) != opened.st_size):
            raise Invalid("file changed during read")
        if len(data) > MAX_BYTES:
            raise Invalid("oversized input")
        return data
    finally:
        os.close(fd)


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def integer(s):
    if len(s) > 6:
        raise Invalid("oversized JSON integer")
    return int(s)


def forbidden(s):
    raise Invalid(f"unsupported JSON numeric token: {s[:32]!r}")


def decode(data):
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=object_pairs,
                          parse_int=integer, parse_float=forbidden, parse_constant=forbidden)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Invalid("malformed UTF-8/JSON") from exc


def exact(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise Invalid("fields do not match schema")


def number(value):
    if type(value) is not str or not RATIONAL.fullmatch(value):
        raise Invalid("invalid bounded rational/decimal string")
    return Fraction(value)


def vector(value, length):
    if type(value) is not list or len(value) != length:
        raise Invalid("vector dimension mismatch")
    return tuple(number(x) for x in value)


def canonical(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, tuple):
        return [str(x) for x in value]
    return value


def audit(document):
    exact(document, ("schema_version", "basis_count", "samples"), ("basis_coordinates",))
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise Invalid("schema_version must be integer 1")
    n, samples = document["basis_count"], document["samples"]
    if type(n) is not int or not 1 <= n <= 128:
        raise Invalid("invalid basis_count")
    if type(samples) is not list or not 1 <= len(samples) <= 512 or n*len(samples) > MAX_WEIGHTS:
        raise Invalid("sample or total weight bound violated")
    coordinates = None
    dimension = 0
    if "basis_coordinates" in document:
        raw = document["basis_coordinates"]
        if type(raw) is not list or len(raw) != n or type(raw[0]) is not list or not 1 <= len(raw[0]) <= 3:
            raise Invalid("invalid basis_coordinates dimensions")
        dimension = len(raw[0])
        coordinates = [vector(x, dimension) for x in raw]
    required = ("id", "weights") + (("coordinate",) if coordinates is not None else ())
    names = ("sum", "partition_pass") + (("reproduced_coordinate", "linear_pass") if coordinates is not None else ())
    seen = set()
    reports = []
    for sample in samples:
        exact(sample, required, ("claims",))
        name = sample["id"]
        if type(name) is not str or not IDENTIFIER.fullmatch(name) or name in seen:
            raise Invalid("invalid or duplicate sample id")
        seen.add(name)
        weights = vector(sample["weights"], n)
        total = sum(weights, Fraction(0))
        observed = {"sum": total, "partition_pass": total == 1}
        if coordinates is not None:
            target = vector(sample["coordinate"], dimension)
            reproduced = tuple(sum((w*x[d] for w, x in zip(weights, coordinates)), Fraction(0))
                               for d in range(dimension))
            observed.update(reproduced_coordinate=reproduced, linear_pass=reproduced == target)
        claims = sample.get("claims", {})
        exact(claims, (), names)
        missing = [k for k in names if k not in claims]
        contradictions = []
        for k in names:
            if k not in claims:
                continue
            raw = claims[k]
            if k == "sum":
                actual_claim = number(raw)
            elif k == "reproduced_coordinate":
                actual_claim = vector(raw, dimension)
            else:
                if type(raw) is not bool:
                    raise Invalid("pass claim must be Boolean")
                actual_claim = raw
            if actual_claim != observed[k]:
                contradictions.append({"field": k, "claimed": canonical(actual_claim), "observed": canonical(observed[k])})
        fail = not observed["partition_pass"] or not observed.get("linear_pass", True) or bool(contradictions)
        status = "FAIL" if fail else "REVIEW" if missing else "PASS"
        reports.append(dict(id=name, **{k:canonical(v) for k,v in observed.items()},
                            missing_claims=missing, contradictions=contradictions, status=status))
    return {"schema_version":1, "status":max((p["status"] for p in reports), key=LEVEL.get), "samples":reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    args = parser.parse_args()
    try:
        result = audit(decode(read_stable(args.evidence)))
    except (Invalid, OSError) as exc:
        print(json.dumps({"status":"INVALID", "error":str(exc)}, sort_keys=True))
        return 3
    print(json.dumps(result, sort_keys=True, indent=2))
    return EXIT[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
