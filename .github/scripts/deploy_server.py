"""Manual, verified Packwiz-to-SFTP deployment. No shell access to host required."""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import json
import os
import posixpath
import re
import stat
import subprocess
import sys
import time
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOTS = {"mods", "config", "defaultconfigs", "kubejs", "patchouli_books"}
STATE = ".kinotaworld-update"
MANIFEST = STATE + "/manifest.json"


def clean_path(value: str) -> str:
    p = PurePosixPath(value)
    if not value or p.is_absolute() or ".." in p.parts or "\\" in value or str(p) != value:
        raise ValueError(f"Unsafe relative path: {value!r}")
    return value


def managed(path: str) -> bool:
    p = PurePosixPath(clean_path(path))
    return len(p.parts) >= 2 and p.parts[0] in ROOTS


def hash_stream(stream, algorithm="sha256"):
    h = hashlib.new(algorithm)
    for b in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(b)
    return h.hexdigest()


def hash_file(path, algorithm="sha256"):
    with path.open("rb") as f:
        return hash_stream(f, algorithm)


@dataclass(frozen=True)
class Target:
    path: Path
    digest: str
    size: int


def load_targets(repo: Path, pack: Path) -> dict[str, Target]:
    """Check exact index + metafiles + every file actually downloaded by Packwiz."""
    info = tomllib.loads((repo / "pack.toml").read_text("utf-8"))
    if info["index"]["file"] != "index.toml" or info["index"]["hash-format"] != "sha256":
        raise ValueError("Unexpected Packwiz index format")
    index = repo / "index.toml"
    if hash_file(index) != info["index"]["hash"]:
        raise ValueError("Packwiz index hash mismatch")
    data = tomllib.loads(index.read_text("utf-8"))
    if data["hash-format"] != "sha256":
        raise ValueError("Unexpected index hash algorithm")
    result = {}
    for entry in data["files"]:
        name = clean_path(entry["file"])
        if not managed(name):
            continue
        meta_path = repo / name
        if hash_file(meta_path) != entry["hash"]:
            raise ValueError(f"Index hash mismatch: {name}")
        algo, expected = "sha256", entry["hash"]
        if entry.get("metafile"):
            meta = tomllib.loads(meta_path.read_text("utf-8"))
            if meta["side"] == "client":
                continue
            if meta["side"] not in {"both", "server"}:
                raise ValueError(f"Unknown side: {name}")
            filename = clean_path(meta["filename"])
            if "/" in filename:
                raise ValueError(f"Invalid mod filename: {filename}")
            name = str(PurePosixPath(name).parent / filename)
            algo, expected = meta["download"]["hash-format"], meta["download"]["hash"]
        source = pack / name
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Missing Packwiz output: {name}")
        if hash_file(source, algo) != expected.lower():
            raise ValueError(f"Downloaded file hash mismatch: {name}")
        if name in result:
            raise ValueError(f"Duplicate deployment path: {name}")
        result[name] = Target(source, hash_file(source), source.stat().st_size)
    if not any(n.startswith("mods/") for n in result):
        raise ValueError("No server mods found; refusing to continue")
    return result


class Remote:
    def __init__(self, sftp, root):
        self.sftp = sftp
        self.root = root
        self._directory_snapshot = {}

    def path(self, name):
        return posixpath.join(self.root, clean_path(name))

    def attrs(self, name):
        try:
            return self.sftp.lstat(self.path(name))
        except FileNotFoundError:
            return None

    def snapshot_dir(self, name=""):
        """Cache directory attributes only during the read-only planning phase."""
        if name in self._directory_snapshot:
            return self._directory_snapshot[name]
        if name:
            parent, leaf = posixpath.split(clean_path(name))
            a = self.snapshot_dir(parent).get(leaf)
            if a is None:
                self._directory_snapshot[name] = {}
                return {}
            if not stat.S_ISDIR(a.st_mode):
                raise ValueError(f"Non-directory/symlink in remote path: {name}")
        listing = self.sftp.listdir_attr(self.path(name) if name else self.root)
        entries = {a.filename: a for a in listing}
        self._directory_snapshot[name] = entries
        return entries

    def snapshot_file_attrs(self, name):
        parent, leaf = posixpath.split(clean_path(name))
        a = self.snapshot_dir(parent).get(leaf)
        if a is not None and not stat.S_ISREG(a.st_mode):
            raise ValueError(f"Not a regular remote file: {name}")
        return a

    def check_parents(self, name, create=False):
        parts = PurePosixPath(clean_path(name)).parts[:-1]
        for i in range(1, len(parts) + 1):
            parent = "/".join(parts[:i])
            a = self.attrs(parent)
            if a is None:
                if not create:
                    return
                self.sftp.mkdir(self.path(parent))
                a = self.attrs(parent)
            if not stat.S_ISDIR(a.st_mode):
                raise ValueError(f"Non-directory/symlink in remote path: {parent}")

    def file_attrs(self, name):
        self.check_parents(name)
        a = self.attrs(name)
        if a is not None and not stat.S_ISREG(a.st_mode):
            raise ValueError(f"Not a regular remote file: {name}")
        return a

    def digest(self, name, attrs=None):
        a = attrs if attrs is not None else self.file_attrs(name)
        if a is None:
            return None
        with self.sftp.open(self.path(name), "rb") as f:
            if a.st_size:
                f.prefetch(file_size=a.st_size, max_concurrent_requests=32)
            return hash_stream(f)

    def read_json(self, name):
        a = self.file_attrs(name)
        if a is None:
            return None
        if a.st_size > 8 * 1024 * 1024:
            raise ValueError("Unusually large deployment manifest")
        with self.sftp.open(self.path(name), "rb") as f:
            return json.load(f)

    def upload(self, source, name, expected):
        self.check_parents(name, create=True)
        if self.attrs(name) is not None:
            raise ValueError(f"Staging path already exists: {name}")
        self.sftp.put(str(source), self.path(name), confirm=True)
        if self.digest(name) != expected:
            raise IOError(f"Upload verification failed: {name}")

    def upload_bytes(self, raw, name):
        self.check_parents(name, create=True)
        if self.attrs(name) is not None:
            raise ValueError(f"Staging path already exists: {name}")
        self.sftp.putfo(io.BytesIO(raw), self.path(name), file_size=len(raw), confirm=True)
        if self.digest(name) != hashlib.sha256(raw).hexdigest():
            raise IOError("Manifest upload checksum mismatch")

    def rename(self, src, dst):
        self.check_parents(dst, create=True)
        if self.attrs(dst) is not None:
            raise ValueError(f"Destination already exists: {dst}")
        self.sftp.rename(self.path(src), self.path(dst))


def historical_configs(repo, commit):
    """Read an optional earlier pack index; only exact matches may be retired."""
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
        raise ValueError("previous_pack_commit must be a Git commit SHA")
    def read(path):
        return subprocess.check_output(["git", "-C", str(repo), "show", f"{commit}:{path}"])
    old_pack = tomllib.loads(read("pack.toml").decode("utf-8"))
    raw = read("index.toml")
    if old_pack["index"]["hash-format"] != "sha256" or old_pack["index"]["hash"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("Previous pack index checksum mismatch")
    index = tomllib.loads(raw.decode("utf-8"))
    if index["hash-format"] != "sha256":
        raise ValueError("Unsupported previous pack hash format")
    return {
        entry["file"]: entry["hash"]
        for entry in index["files"]
        if managed(entry["file"]) and not entry.get("metafile") and not entry["file"].startswith("mods/")
    }


def read_manifest(remote):
    d = remote.read_json(MANIFEST)
    if d is None:
        return {}
    if not isinstance(d, dict) or d.get("format") != 1 or not isinstance(d.get("files"), dict):
        raise ValueError("Invalid deployment manifest")
    for name, digest in d["files"].items():
        if not managed(name) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid managed file in manifest")
    return d["files"]


@dataclass(frozen=True)
class Change:
    name: str
    action: str
    before: str | None


def build_plan(remote, targets, previous, archive_extra=False, replace_configs=False, sync_existing_configs=False):
    remote._directory_snapshot.clear()
    changes, preserved, extras = [], [], []
    new_manifest = {}
    total = len(targets)
    for i, (name, t) in enumerate(sorted(targets.items()), 1):
        if i == 1 or i % 50 == 0 or i == total:
            print(f"Checking {i}/{total}: {name}", flush=True)
        a = remote.snapshot_file_attrs(name)
        # In preservation mode there is no reason to download existing configuration
        # files: they will never be changed or deleted, irrespective of their hash.
        if a is not None and not name.startswith("mods/") and not sync_existing_configs:
            preserved.append(name)
            if name in previous:
                new_manifest[name] = previous[name]
            continue
        if a is not None and name.startswith("mods/"):
            print(f"Verifying JAR {name} ({a.st_size / 1048576:.1f} MiB)", flush=True)
        before = remote.digest(name, a) if a is not None else None
        if before == t.digest:
            new_manifest[name] = t.digest
        elif before is None:
            changes.append(Change(name, "install", before))
            new_manifest[name] = t.digest
        elif name.startswith("mods/") or (sync_existing_configs and (previous.get(name) == before or replace_configs)):
            changes.append(Change(name, "replace", before))
            new_manifest[name] = t.digest
        else:
            preserved.append(name)
            if name in previous:
                new_manifest[name] = previous[name]

    for name in sorted(previous.keys() - targets.keys()):
        a = remote.snapshot_file_attrs(name)
        if a is None:
            continue
        if not name.startswith("mods/") and not sync_existing_configs:
            preserved.append(name)
            new_manifest[name] = previous[name]
            continue
        before = remote.digest(name, a)
        if name.startswith("mods/") or (sync_existing_configs and before == previous[name]):
            changes.append(Change(name, "archive", before))
        else:
            preserved.append(name)
            new_manifest[name] = previous[name]

    for f in remote.snapshot_dir("mods").values():
        name = "mods/" + clean_path(f.filename)
        if not f.filename.lower().endswith(".jar") or name in targets or name in previous:
            continue
        if not stat.S_ISREG(f.st_mode):
            raise ValueError(f"Unexpected non-regular JAR: {name}")
        extras.append(name)
        if archive_extra:
            changes.append(Change(name, "archive", remote.digest(name, f)))
    return changes, preserved, extras, new_manifest


COMPAT_CONFIGS = (
    "config/dimdoors-config.json5",
    "config/pneumaticcraft/thirdparty.cfg",
)
DIMENSIONAL_DOORS = (
    "minecraft:oak_door", "minecraft:spruce_door", "minecraft:jungle_door",
    "minecraft:dark_oak_door", "minecraft:mangrove_door",
)


def edit_compat_config(name, data):
    """Change only the identified settings, leaving every other setting intact."""
    if name == COMPAT_CONFIGS[0]:
        door_list = data["doors"]["doorList"]
        if door_list["mode"] != "ENABLE":
            raise ValueError("Door list is not in ENABLE mode; inspect manually")
        doors = door_list["doors"]
        if not isinstance(doors, list) or not all(isinstance(x, str) for x in doors):
            raise ValueError("Unexpected door list format")
        doors.extend(x for x in DIMENSIONAL_DOORS if x not in doors)
    elif name == COMPAT_CONFIGS[1]:
        enabled = data["enabled_mods"]
        if type(enabled["botania"]) is not bool:
            raise ValueError("Unexpected Botania integration setting")
        enabled["botania"] = False
    else:
        raise ValueError("Unexpected compatibility config")


def add_compat_config_changes(remote, targets, changes, preserved, new_manifest, scratch):
    """Use exact live bytes as the starting point. Never replace other config settings."""
    for name in COMPAT_CONFIGS:
        if name not in targets:
            raise ValueError(f"Missing compatibility config from pack: {name}")
        attrs = remote.file_attrs(name)
        if attrs is None:
            # Normal deployment already plans installing the fixed pack version.
            continue
        if attrs.st_size > 1024 * 1024:
            raise ValueError(f"Unexpectedly large config: {name}")
        with remote.sftp.open(remote.path(name), "rb") as f:
            raw = f.read()
        before = hashlib.sha256(raw).hexdigest()
        try:
            data = json.loads(raw)
            original = json.loads(raw)
            edit_compat_config(name, data)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            print(f"Compatibility config preserved (manual edit needed): {name}: {exc}", flush=True)
            continue
        if data == original:
            print(f"Compatibility config already fixed: {name}", flush=True)
            continue
        output = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        path = scratch / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(output)
        digest = hashlib.sha256(output).hexdigest()
        targets[name] = Target(path, digest, len(output))
        changes.append(Change(name, "replace", before))
        if name in preserved:
            preserved.remove(name)
        new_manifest[name] = digest
        print(f"Applying only the compatibility setting in {name}", flush=True)


EMC_CONFIG = "config/ProjectE/custom_emc.json"
EMC_OVERLAY = "kubejs/data/projecte/pe_custom_conversions/defaults.json"
EMC_RECIPE = "kubejs/data/botania/recipe/mana_infusion/flint_to_gunpowder.json"


def emc_caps(overlay):
    """Read only the price caps from the verified, pack-owned conversion resource."""
    caps = {}
    for entry in overlay["values"]["before"]:
        fields = set(entry) - {"type", "emc_value"}
        if entry.get("type") != "projecte:item" or fields not in ({"id"}, {"tag"}):
            raise ValueError("Invalid EMC cap key")
        field = fields.pop()
        name, value = entry[field], entry["emc_value"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", name):
            raise ValueError("Invalid EMC resource ID")
        if type(value) is not int or value <= 0 or (field, name) in caps:
            raise ValueError("Invalid or duplicate EMC cap")
        caps[field, name] = value
    if not caps:
        raise ValueError("Empty EMC caps")
    return caps


def edit_emc_config(data, caps):
    """Cap identified item/tag prices only; preserve all other entries and metadata."""
    entries = data["entries"]
    if not isinstance(entries, list) or not all(isinstance(x, dict) for x in entries):
        raise ValueError("Unexpected ProjectE custom_emc.json format")
    seen = set()
    for entry in entries:
        keys = set(entry)
        if keys not in ({"id", "emc"}, {"tag", "emc"}):
            # Component-specific or unrelated entry: leave it alone.
            continue
        field = "id" if "id" in entry else "tag"
        key = (field, entry[field])
        if key not in caps:
            continue
        if key in seen or type(entry["emc"]) is not int or entry["emc"] < 0:
            raise ValueError(f"Invalid or duplicate local EMC entry: {key}")
        seen.add(key)
        entry["emc"] = min(entry["emc"], caps[key])
    for key, value in caps.items():
        if key not in seen:
            entries.append({key[0]: key[1], "emc": value})


def add_emc_balance_changes(remote, targets, changes, preserved, new_manifest, scratch):
    """Merge only selected EMC caps into live config, with the usual archive/rollback."""
    if any(name not in targets for name in (EMC_CONFIG, EMC_OVERLAY, EMC_RECIPE)):
        raise ValueError("EMC balance resources missing from verified pack")
    overlay_target = targets[EMC_OVERLAY]
    caps = emc_caps(json.loads(overlay_target.path.read_text("utf-8")))
    for name in (EMC_OVERLAY, EMC_RECIPE):
        attrs = remote.file_attrs(name)
        if attrs is not None and remote.digest(name, attrs) != targets[name].digest:
            raise ValueError(f"Local balance resource differs from pack; review before applying: {name}")
    attrs = remote.file_attrs(EMC_CONFIG)
    if attrs is None:
        # Normal plan installs the fixed pack config and overlay.
        return
    if attrs.st_size > 4 * 1024 * 1024:
        raise ValueError("Unexpectedly large ProjectE configuration")
    with remote.sftp.open(remote.path(EMC_CONFIG), "rb") as f:
        raw = f.read()
    before = hashlib.sha256(raw).hexdigest()
    try:
        data = json.loads(raw)
        original = json.loads(raw)
        edit_emc_config(data, caps)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Cannot safely merge live ProjectE settings: {exc}") from exc
    if data == original:
        print("ProjectE EMC caps already present.", flush=True)
        return
    output = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    path = scratch / EMC_CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(output)
    digest = hashlib.sha256(output).hexdigest()
    targets[EMC_CONFIG] = Target(path, digest, len(output))
    changes.append(Change(EMC_CONFIG, "replace", before))
    if EMC_CONFIG in preserved:
        preserved.remove(EMC_CONFIG)
    new_manifest[EMC_CONFIG] = digest
    print(f"Applying {len(caps)} targeted EMC caps, preserving other custom entries.", flush=True)


LEGACY_PORTALS = "mods/immersive-portals-neoforge-compat-fork-6.0.7.jar"
LEGACY_PORTALS_SHA256 = "f500d62e2eb43327bac1f92327bd4f2fbe4980f47ae63924462a6a4f7d129c1b"
AERONAUTICS_PORTALS = "mods/Immersive-Aeronautics1.1.4-1.21.1-NeoForge.jar"


def add_legacy_portals_archive(remote, targets, changes, extras, new_manifest):
    """Archive only the exact retired JAR if its replacement is in the verified pack."""
    if LEGACY_PORTALS in targets or AERONAUTICS_PORTALS not in targets:
        return
    if any(c.name == LEGACY_PORTALS for c in changes):
        return
    attrs = remote.file_attrs(LEGACY_PORTALS)
    if attrs is None:
        return
    actual = remote.digest(LEGACY_PORTALS, attrs)
    if actual != LEGACY_PORTALS_SHA256:
        print("Legacy portals JAR has a different checksum; preserved for manual review.", flush=True)
        return
    changes.append(Change(LEGACY_PORTALS, "archive", actual))
    if LEGACY_PORTALS in extras:
        extras.remove(LEGACY_PORTALS)
    new_manifest.pop(LEGACY_PORTALS, None)
    print("Archiving exact previously retired Immersive Portals JAR; other extra mods preserved.", flush=True)



def add_launch_fixes(remote, targets, changes, preserved, new_manifest, scratch):
    """Merge selected live settings, keeping the ordinary config preservation policy."""
    from launch_fixes import DIMDOORS, edit_auth, edit_dimdoors, world_directory

    def read_small(name):
        attrs = remote.file_attrs(name)
        if attrs is None:
            return None
        if attrs.st_size > 1024 * 1024:
            raise ValueError(f"Unexpectedly large configuration: {name}")
        with remote.sftp.open(remote.path(name), "rb") as f:
            return f.read()

    properties = read_small("server.properties")
    if properties is None:
        raise ValueError("Missing server.properties")
    auth_name = world_directory(properties) + "/serverconfig/DirectAuth-config.json"
    if DIMDOORS not in targets:
        raise ValueError("DimDoors config missing from verified pack")
    for name, edit in ((auth_name, edit_auth), (DIMDOORS, edit_dimdoors)):
        raw = read_small(name)
        if raw is None:
            if name == DIMDOORS and any(c.name == name and c.action == "install" for c in changes):
                continue
            raise ValueError(f"Missing {name}; start the server once or edit it manually")
        try:
            output = edit(raw)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"Cannot safely merge {name}: {exc}") from exc
        if raw == output:
            print(f"Launch setting already correct: {name}", flush=True)
            continue
        if any(c.name == name for c in changes):
            raise ValueError(f"Conflicting planned change: {name}")
        path = scratch / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(output)
        digest = hashlib.sha256(output).hexdigest()
        targets[name] = Target(path, digest, len(output))
        changes.append(Change(name, "replace", hashlib.sha256(raw).hexdigest()))
        if name in preserved:
            preserved.remove(name)
        if name == DIMDOORS:
            new_manifest[name] = digest
        # The world configuration is deliberately excluded from the pack manifest.
        print(f"Applying targeted launch setting: {name}", flush=True)


def archive_legacy_pack_jars(remote, targets, changes, extras, new_manifest):
    """Retire exact known old JARs even if they predate the deployment manifest."""
    legacy = (
        ("mods/chromeware-1.3.0.jar", "mods/chromeware-1.4.3.jar",
         "sha1", "d5a72c1d3f0a121e93da10cd6d7149fee0a9af9f"),
        ("mods/immersive-chromeware-1.0.6.2.jar", "mods/immersive-chromeware-3.0.0.jar",
         "sha512", "0731a6885082eca9459bf25251fa752dfd436cac84d995df314e6e1188933b739c03c734631daa9936f81d54b23d5a7565c477801dfef01b93e0def0ea41588c"),
    )
    legacy += (
        ("mods/hexcc-neoforge-0.9.1.jar", "mods/hexcc-neoforge-1.0.1.jar",
         "sha512", "c7070e476fb4a896f8303b430df1b756d4ec2c24d64251dc1d28cce2c157f3fb6921ea53b280c9716f5e9bbf3c7b36e0b7d7dff45f6c300e7130091e5c076a33"),
        ("mods/mekanismupgradepatch-1.0.0.jar", "mods/Mekanism-1.21.1-10.7.19.85.jar",
         "sha512", "72ba5aa4d04a7a901dc136ef9499cd534b3b179768b33dc9510264f527047c5f727ebb993d85c48abcbe6495c147623a699e95d4b1891844480864282f4c0041"),
    )
    for old, replacement, algorithm, expected in legacy:
        if replacement not in targets or old in targets:
            continue
        planned = next((c for c in changes if c.name == old), None)
        if planned is not None:
            verified = {
                "mods/mekanismupgradepatch-1.0.0.jar": "89dd4f5c2176e298bebd7f43ddf7c3033d982e2d823768ec8f696612ca83a317",
                "mods/hexcc-neoforge-0.9.1.jar": "01d2f1575eb78d12f5b91860ac212c3bd791226105f2e6af234e66f332b46a5b",
            }
            if old in verified and (planned.action != "archive" or planned.before != verified[old]):
                raise ValueError(f"Retired JAR differs from pack; review manually: {old}")
            continue
        attrs = remote.file_attrs(old)
        if attrs is None:
            continue
        with remote.sftp.open(remote.path(old), "rb") as f:
            h_old, h_sha256 = hashlib.new(algorithm), hashlib.sha256()
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h_old.update(chunk)
                h_sha256.update(chunk)
        if h_old.hexdigest() != expected:
            raise ValueError(f"Retired JAR differs from pack; review manually: {old}")
        changes.append(Change(old, "archive", h_sha256.hexdigest()))
        if old in extras:
            extras.remove(old)
        new_manifest.pop(old, None)
        print(f"Archiving verified retired JAR: {old}", flush=True)


def add_review_config_changes(remote, targets, changes, preserved, new_manifest, scratch, sable, jade, remaining=False):
    """Apply only selected Sable/Jade settings to the live configuration."""
    from launch_fixes import edit_sable, edit_jade

    options = []
    if sable:
        options.append(("config/sable-common.toml", edit_sable, False))
    if jade:
        options.append(("config/jade/server-plugin-overrides.json", edit_jade, True))
    if remaining:
        from remaining_fixes import SERVER, VOICECHAT, SMOKELEAF, CREATE, edit_server, edit_voicechat, edit_tag
        options.extend([
            (SERVER, edit_server, False),
            (VOICECHAT, edit_voicechat, False),
            (SMOKELEAF, lambda raw: edit_tag(raw, SMOKELEAF), False),
            (CREATE, lambda raw: edit_tag(raw, CREATE), False),
        ])
    for name, edit, allow_create in options:
        attrs = remote.file_attrs(name)
        if attrs is None:
            if any(c.name == name and c.action == "install" for c in changes):
                # The verified pack already contains the updated Sable defaults.
                continue
            if not allow_create:
                raise ValueError(f"Missing {name}; check the server configuration")
            raw = None
        else:
            if attrs.st_size > 1024 * 1024:
                raise ValueError(f"Unexpectedly large configuration: {name}")
            with remote.sftp.open(remote.path(name), "rb") as f:
                raw = f.read()
        try:
            output = edit(raw)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"Cannot safely merge {name}: {exc}") from exc
        if raw == output:
            print(f"Review setting already correct: {name}", flush=True)
            continue
        if any(c.name == name for c in changes):
            raise ValueError(f"Conflicting planned change: {name}")
        path = scratch / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(output)
        digest = hashlib.sha256(output).hexdigest()
        targets[name] = Target(path, digest, len(output))
        before = hashlib.sha256(raw).hexdigest() if raw is not None else None
        changes.append(Change(name, "replace" if raw is not None else "install", before))
        if name in preserved:
            preserved.remove(name)
        # Keep server-only overrides outside the pack manifest unless already managed.
        if name == "config/sable-common.toml" or (name in new_manifest and name != "server.properties"):
            new_manifest[name] = digest
        print(f"Applying selected review settings: {name}", flush=True)


def build_retired_cleanup_plan(remote, targets, previous, historical):
    """Archive only retired non-mod files identical to the selected previous pack."""
    remote._directory_snapshot.clear()
    retired = {name: digest for name, digest in historical.items() if name not in targets}
    changes, preserved = [], []
    new_manifest = dict(previous)
    print(f"Checking {len(retired)} retired pack configuration/script paths; no other files will change.", flush=True)
    for name, expected in sorted(retired.items()):
        if not managed(name) or name.startswith("mods/"):
            raise ValueError(f"Unexpected retired configuration path: {name}")
        a = remote.snapshot_file_attrs(name)
        if a is None:
            new_manifest.pop(name, None)
            continue
        actual = remote.digest(name, a)
        if actual == expected:
            changes.append(Change(name, "archive", actual))
            new_manifest.pop(name, None)
        else:
            preserved.append(name)
            print(f"Retired file has local edits; preserved: {name}", flush=True)
    return changes, preserved, [], new_manifest


def report(mode, targets, changes, preserved, extras, archive_extra):
    lines = [
        f"## KinotaWorld server update: {mode}",
        f"- Server mods in pack: {sum(n.startswith('mods/') for n in targets)}",
        f"- Install: {sum(c.action == 'install' for c in changes)}",
        f"- Replace (archive original): {sum(c.action == 'replace' for c in changes)}",
        f"- Archive: {sum(c.action == 'archive' for c in changes)}",
        f"- Preserved existing configs/scripts: {len(preserved)}",
        f"- Extra JARs: {len(extras)} ({'archive selected' if archive_extra else 'left unchanged'})",
    ]
    for title, items in [("Planned changes", [f"{c.action}: {c.name}" for c in changes]), ("Preserved configurations", preserved), ("Extra JARs", extras)]:
        if items:
            shown = items[:40] if title == "Preserved configurations" else items
            lines += ["", f"### {title}", *[f"- `{n}`" for n in shown]]
            if len(shown) < len(items):
                lines.append(f"- ... and {len(items) - len(shown)} more preserved files.")
    output = "\n".join(lines) + "\n"
    print(output, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(output)


def deploy(remote, targets, changes, new_manifest, run_id):
    # Stage ALL new bytes before changing any live paths.
    stage = f"{STATE}/staging/{run_id}"
    backup = f"{STATE}/backups/{run_id}"
    for c in changes:
        if c.action != "archive":
            t = targets[c.name]
            remote.upload(t.path, f"{stage}/{c.name}", t.digest)

    manifest_raw = json.dumps({"format": 1, "files": new_manifest}, indent=2, sort_keys=True).encode() + b"\n"
    remote.upload_bytes(manifest_raw, f"{stage}/manifest.json")

    # Make sure files did not change during staging. This is not a substitute for stopping the server.
    for c in changes:
        if remote.digest(c.name) != c.before:
            raise IOError(f"Remote changed after planning; stop the server and retry: {c.name}")

    moves = []
    def move(src, dst):
        remote.rename(src, dst)
        moves.append((src, dst))

    try:
        for c in changes:
            if c.before is not None:
                move(c.name, f"{backup}/{c.name}")
            if c.action != "archive":
                move(f"{stage}/{c.name}", c.name)
        if remote.file_attrs(MANIFEST) is not None:
            move(MANIFEST, f"{backup}/previous-manifest.json")
        move(f"{stage}/manifest.json", MANIFEST)
    except Exception:
        print("Deployment failed; attempting to restore original files.", file=sys.stderr)
        for src, dst in reversed(moves):
            try:
                remote.rename(dst, src)
            except Exception as e:
                print(f"Rollback failed for {src}: {e}", file=sys.stderr)
        raise
    print(f"Deployment complete. Changed/removed originals are under {backup}.", flush=True)


def required(name):
    value = os.environ.get(name, "")
    if name != "SFTP_PASSWORD":
        value = value.strip()
    if not value:
        raise ValueError(f"Missing GitHub secret: {name}")
    return value


def connect():
    import paramiko
    expected = required("SFTP_HOST_FINGERPRINT")
    if not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}=?", expected):
        raise ValueError("SFTP_HOST_FINGERPRINT must be the verified SHA256:... host key fingerprint")
    expected = expected.rstrip("=")
    class VerifyHostKey(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            actual = "SHA256:" + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")
            if not hmac.compare_digest(actual, expected):
                raise paramiko.SSHException(f"Server host key does not match configured fingerprint. Observed {actual}; verify with hosting support.")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(VerifyHostKey())
    client.connect(
        hostname=required("SFTP_HOST"),
        port=int(required("SFTP_PORT")),
        username=required("SFTP_USER"),
        password=required("SFTP_PASSWORD"),
        allow_agent=False, look_for_keys=False,
        timeout=30, banner_timeout=30, auth_timeout=30,
    )
    return client


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--pack", type=Path, required=True)
    args = parser.parse_args()
    mode = os.environ.get("MODE", "plan")
    if mode not in {"plan", "deploy"}:
        raise ValueError("Unknown mode")
    if mode == "deploy" and os.environ.get("CONFIRMED") != "true":
        raise ValueError("Deploy requires the stopped + backed up confirmation")
    archive_extra = os.environ.get("ARCHIVE_EXTRA_MODS") == "true"
    sync_existing_configs = os.environ.get("SYNC_EXISTING_CONFIGS") == "true"
    cleanup_retired = os.environ.get("CLEANUP_RETIRED_CONFIGS") == "true"
    replace_configs = os.environ.get("REPLACE_MODIFIED_CONFIGS") == "true"
    compat_configs = os.environ.get("APPLY_COMPATIBILITY_FIXES") == "true"
    emc_balance = os.environ.get("APPLY_EMC_BALANCE") == "true"
    launch_fixes = os.environ.get("APPLY_LAUNCH_FIXES") == "true"
    sable_fix = os.environ.get("APPLY_SABLE_UDP_FIX") == "true"
    jade_mitigation = os.environ.get("APPLY_JADE_STORAGE_MITIGATION") == "true"
    remaining = os.environ.get("APPLY_REMAINING_FIXES") == "true"
    if (sable_fix or jade_mitigation or remaining) and (cleanup_retired or sync_existing_configs or replace_configs or archive_extra or compat_configs or emc_balance):
        raise ValueError("Review settings require preservation mode; uncheck other modification options")
    if launch_fixes and (cleanup_retired or sync_existing_configs or replace_configs or archive_extra or compat_configs or emc_balance):
        raise ValueError("Launch fixes require normal preservation mode; uncheck other modification options")
    if emc_balance and (cleanup_retired or sync_existing_configs or replace_configs or archive_extra):
        raise ValueError("EMC balance requires normal preservation mode; uncheck other archive/config modification options")
    if compat_configs and (cleanup_retired or sync_existing_configs or replace_configs or archive_extra):
        raise ValueError("Compatibility fixes require normal preservation mode; uncheck other archive/config modification options")
    if cleanup_retired and (archive_extra or sync_existing_configs or replace_configs):
        raise ValueError("cleanup_retired_configs runs alone: uncheck the other modification options")
    if replace_configs and not sync_existing_configs:
        raise ValueError("replace_modified_configs requires sync_existing_configs")
    root = os.environ.get("SFTP_REMOTE_DIR") or "/"
    if not root.startswith("/") or "\\" in root or ".." in PurePosixPath(root).parts:
        raise ValueError("SFTP_REMOTE_DIR must be an absolute path, normally /")
    root = posixpath.normpath(root)
    targets = load_targets(args.repo, args.pack)
    print(f"Verified {len(targets)} server pack files.", flush=True)
    client = connect()
    try:
        with client.open_sftp() as sftp, tempfile.TemporaryDirectory() as scratch:
            sftp.get_channel().settimeout(120)
            remote = Remote(sftp, root)
            if remote.file_attrs("server.properties") is None:
                raise ValueError("Target is not an initialized Minecraft server directory (missing server.properties). Check SFTP_REMOTE_DIR.")
            previous = read_manifest(remote)
            baseline = os.environ.get("PREVIOUS_PACK_COMMIT", "").strip()
            if cleanup_retired:
                if not baseline:
                    raise ValueError("cleanup_retired_configs requires previous_pack_commit")
                historical = historical_configs(args.repo, baseline)
                changes, preserved, extras, new_manifest = build_retired_cleanup_plan(remote, targets, previous, historical)
            else:
                if baseline and remote.file_attrs(MANIFEST) is None:
                    previous.update(historical_configs(args.repo, baseline))
                    print("First sync: loaded exact hashes of previous pack configs.")
                elif baseline:
                    print("Existing deployment manifest found; previous_pack_commit ignored for normal sync.")
                changes, preserved, extras, new_manifest = build_plan(remote, targets, previous, archive_extra, replace_configs, sync_existing_configs)
                archive_legacy_pack_jars(remote, targets, changes, extras, new_manifest)
                if launch_fixes:
                    add_launch_fixes(remote, targets, changes, preserved, new_manifest, Path(scratch))
                if sable_fix or jade_mitigation or remaining:
                    add_review_config_changes(remote, targets, changes, preserved, new_manifest, Path(scratch), sable_fix, jade_mitigation, remaining)
                if compat_configs:
                    add_compat_config_changes(remote, targets, changes, preserved, new_manifest, Path(scratch))
                    add_legacy_portals_archive(remote, targets, changes, extras, new_manifest)
                if emc_balance:
                    add_emc_balance_changes(remote, targets, changes, preserved, new_manifest, Path(scratch))
                elif not sync_existing_configs:
                    # Keep both new resources paired with the opt-in EMC migration.
                    for name in (EMC_OVERLAY, EMC_RECIPE):
                        if any(c.name == name and c.action == "install" for c in changes):
                            changes[:] = [c for c in changes if c.name != name]
                            new_manifest.pop(name, None)
                            print(f"EMC resource is pending apply_emc_balance: {name}", flush=True)
            report(mode + (" (retired configs only)" if cleanup_retired else ""), targets, changes, preserved, extras, archive_extra)
            if mode == "plan":
                print("Read-only plan: no remote files changed.")
                return
            run_id = f"{os.environ.get('GITHUB_RUN_ID', int(time.time()))}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
            if not re.fullmatch(r"[0-9]+-[0-9]+", run_id):
                raise ValueError("Invalid run ID")
            deploy(remote, targets, changes, new_manifest, run_id)
    finally:
        client.close()


if __name__ == "__main__":
    main()
