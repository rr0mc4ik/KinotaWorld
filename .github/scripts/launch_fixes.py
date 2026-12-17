"""Targeted, opt-in configuration changes for an initialized server."""
import copy
import json
import re
import tomllib

import json5

DIMDOORS = "config/dimdoors-config.json5"


def edit_dimdoors(raw):
    text = raw.decode("utf-8")
    original = json5.loads(text, allow_duplicate_keys=False)
    limbo = original["limbo"]
    if limbo.get("defaultToWorldSpawn") is not True:
        raise ValueError("DimDoors defaultToWorldSpawn is disabled; review the return location manually")
    expected = copy.deepcopy(original)
    for key, value in (("limboReturnDistanceMin", 0), ("limboReturnDistanceMax", 32)):
        if type(limbo[key]) is not int:
            raise ValueError(f"Unexpected DimDoors setting: {key}")
        expected["limbo"][key] = value
        pattern = rf"""(?m)^(\s*(?:"{key}"|'{key}'|{key})\s*:\s*)(-?\d+)(?=\s*[,}}])"""
        text, count = re.subn(pattern, lambda m: m[1] + str(value), text)
        if count != 1:
            raise ValueError(f"Cannot uniquely edit DimDoors setting: {key}")
    if json5.loads(text, allow_duplicate_keys=False) != expected:
        raise ValueError("Unexpected DimDoors configuration change")
    return text.encode("utf-8")


def edit_auth(raw):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    original = json.loads(raw, object_pairs_hook=unique_object)
    value = original["loginTimeout"]
    if type(value) is not int or value <= 0:
        raise ValueError("Unexpected DirectAuth loginTimeout")
    if value >= 180:
        return raw
    text = raw.decode("utf-8")
    pattern = r'(?m)^(\s*"loginTimeout"\s*:\s*)(\d+)(?=\s*[,}])'
    text, count = re.subn(pattern, lambda m: m[1] + "180", text)
    if count != 1:
        raise ValueError("Cannot uniquely edit DirectAuth loginTimeout")
    expected = dict(original, loginTimeout=180)
    if json.loads(text, object_pairs_hook=unique_object) != expected:
        raise ValueError("Unexpected DirectAuth configuration change")
    return text.encode("utf-8")


def world_directory(raw):
    text = raw.decode("iso-8859-1")
    matches = re.findall(r"(?m)^\s*level-name\s*[:=]\s*([^\r\n]*?)\s*$", text)
    if len(matches) > 1:
        raise ValueError("Multiple level-name properties")
    name = matches[0] if matches else "world"
    # Java properties escaping and nested paths need manual review.
    if not re.fullmatch(r"[A-Za-z0-9_ .-]+", name) or name.strip() != name or name in (".", ".."):
        raise ValueError("Unsupported level-name; edit DirectAuth configuration manually")
    return name

def edit_sable(raw):
    text = raw.decode("utf-8")
    original = tomllib.loads(text)
    expected = dict(original)
    for key, value in (("disable_udp_pipeline", True), ("attempt_udp_networking", False)):
        if type(original.get(key)) is not bool:
            raise ValueError(f"Unexpected Sable setting: {key}")
        expected[key] = value
        pattern = rf"(?m)^([ \t]*{key}[ \t]*=[ \t]*)(true|false)(?=[ \t]*(?:#.*)?\r?$)"
        text, count = re.subn(pattern, lambda m: m[1] + str(value).lower(), text)
        if count != 1:
            raise ValueError(f"Cannot uniquely edit Sable setting: {key}")
    if tomllib.loads(text) != expected:
        raise ValueError("Unexpected Sable configuration change")
    return text.encode("utf-8")


def edit_jade(raw):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    data = json.loads(raw, object_pairs_hook=unique_object) if raw is not None else {}
    if not isinstance(data, dict):
        raise ValueError("Unexpected Jade server override format")
    minecraft = data.setdefault("minecraft", {})
    if not isinstance(minecraft, dict):
        raise ValueError("Unexpected Jade minecraft override format")
    minecraft.update({
        "item_storage": False,
        "item_storage.normal_amount": 0,
        "item_storage.detailed_amount": 0,
        "fluid_storage": False,
        "fluid_storage.detailed": True,
    })
    if raw is not None and json.loads(raw) == data:
        return raw
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
