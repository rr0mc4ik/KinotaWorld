"""Opt-in, narrow migrations for server.properties, voice chat, and two broken tags."""
import json
import re

VOICECHAT = "config/voicechat/voicechat-server.properties"
SERVER = "server.properties"
SMOKELEAF = "kubejs/data/smokeleafindustries/tags/worldgen/biome/has_structure/smokeleaf_house_biomes.json"
CREATE = "kubejs/data/create/tags/block/wrench_pickup.json"
BELL_IDS = ("createbb:brass_call_bell", "createbb:trapped_brass_call_bell")

def edit_property(raw, key, default, decide):
    text = raw.decode("iso-8859-1")
    prefix = re.compile(rf"(?m)^([ \t]*{re.escape(key)}[ \t]*[=:][ \t]*)([^\r\n]*)")
    matches = list(prefix.finditer(text))
    if len(matches) > 1:
        raise ValueError(f"Duplicate setting {key}")
    if matches:
        value = matches[0][2].strip()
        if not re.fullmatch(r"-?\d+", value):
            raise ValueError(f"Invalid numeric setting {key}")
        old = int(value)
        new = decide(old)
        if new == old:
            return raw
        return prefix.sub(lambda m: m[1] + str(new), text, count=1).encode("iso-8859-1")
    # Only append when the setting truly does not appear in the ordinary Java properties syntax.
    if re.search(rf"(?m)^[ \t]*{re.escape(key)}(?:[ \t]|$)", text):
        raise ValueError(f"Unsupported syntax for {key}")
    newline = "\r\n" if "\r\n" in text else "\n"
    return (text + ("" if text.endswith(("\n", "\r")) or not text else newline) +
            f"{key}={decide(default)}" + newline).encode("iso-8859-1")

def edit_server(raw):
    def cap(n, maximum):
        if n <= 0:
            return n
        return min(n, maximum)
    raw = edit_property(raw, "view-distance", 10, lambda n:cap(n, 8))
    return edit_property(raw, "simulation-distance", 10, lambda n:cap(n, 5))

def edit_voicechat(raw):
    # Preserve deliberate unlimited or higher settings; never disable the existing limiter.
    return edit_property(raw, "tcp_rate_limit", 16, lambda n:max(n, 32) if n > 0 else n)

def unique(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key}")
        result[key] = val
    return result

def edit_tag(raw, name):
    data = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(data, dict) or not isinstance(data.get("values"), list):
        raise ValueError("Unexpected tag data")
    if "remove" in data and not isinstance(data["remove"], list):
        raise ValueError("Unexpected tag remove list")
    before = json.dumps(data, sort_keys=True)
    def ident(v):
        return v.get("id") if isinstance(v, dict) else v
    invalid = ("#miencraft:is_plains",) if name == SMOKELEAF else BELL_IDS
    data["values"] = [v for v in data["values"] if ident(v) not in invalid]
    remove = data.setdefault("remove", [])
    for item in invalid:
        if item not in [ident(v) for v in remove]:
            remove.append(item)
    if name == SMOKELEAF:
        extras = ["minecraft:plains", "minecraft:sunflower_plains", {"id":"#c:is_plains","required":False}]
    elif name == CREATE:
        extras = [{"id":i,"required":False} for i in BELL_IDS]
    else:
        raise ValueError("Unknown tag")
    for item in extras:
        if ident(item) not in [ident(v) for v in data["values"]]:
            data["values"].append(item)
    if before == json.dumps(data, sort_keys=True):
        return raw
    return (json.dumps(data, indent=2, ensure_ascii=False)+"\n").encode("utf-8")
