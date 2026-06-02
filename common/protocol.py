import json


def encode(msg: dict) -> bytes:
    return (json.dumps(msg) + "\n").encode("utf-8")


def decode(line: str) -> dict:
    return json.loads(line.strip())
