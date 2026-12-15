"""Unit tests for the targeted live configuration migration."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from deploy_server import (
    COMPAT_CONFIGS, DIMENSIONAL_DOORS, Target, add_compat_config_changes,
    edit_compat_config, add_legacy_portals_archive, LEGACY_PORTALS,
    LEGACY_PORTALS_SHA256, AERONAUTICS_PORTALS,
)

class FakeRemote:
    def __init__(self, files):
        self.files = files
        self.sftp = self

    def file_attrs(self, name):
        return SimpleNamespace(st_size=len(self.files[name])) if name in self.files else None

    def digest(self, name, attrs=None):
        return self.files[name]

    def path(self, name):
        return name

    def open(self, name, mode):
        assert mode == "rb"
        return io.BytesIO(self.files[name])


class CompatibilityTests(unittest.TestCase):
    def plan(self, files):
        original = dict(files)
        targets = {n: Target(Path(n), "unused", 0) for n in COMPAT_CONFIGS}
        changes, preserved, manifest = [], list(COMPAT_CONFIGS), {}
        with tempfile.TemporaryDirectory() as tmp:
            add_compat_config_changes(FakeRemote(files), targets, changes, preserved, manifest, Path(tmp))
            modified = {c.name: json.loads(targets[c.name].path.read_bytes()) for c in changes}
        self.assertEqual(files, original)
        return changes, preserved, modified

    def test_preserves_local_fields_and_custom_door(self):
        doors = {"doors": {"doorList": {"mode": "ENABLE", "doors": ["custom:door"]}}, "local": 123}
        pnc = {"enabled_mods": {"botania": True, "create": False}, "local": "keep"}
        files = dict(zip(COMPAT_CONFIGS, map(lambda x: json.dumps(x).encode(), [doors, pnc])))
        changes, preserved, modified = self.plan(files)
        self.assertEqual(len(changes), 2)
        self.assertEqual(preserved, [])
        self.assertEqual(modified[COMPAT_CONFIGS[0]]["doors"]["doorList"]["doors"], ["custom:door", *DIMENSIONAL_DOORS])
        self.assertEqual(modified[COMPAT_CONFIGS[0]]["local"], 123)
        self.assertEqual(modified[COMPAT_CONFIGS[1]], {"enabled_mods": {"botania": False, "create": False}, "local": "keep"})

    def test_idempotent_and_missing(self):
        d = {"doors": {"doorList": {"mode": "ENABLE", "doors": list(DIMENSIONAL_DOORS)}}}
        changes, _, _ = self.plan({COMPAT_CONFIGS[0]: json.dumps(d).encode()})
        self.assertEqual(changes, [])

    def test_other_mode_or_malformed_preserved(self):
        d = {"doors": {"doorList": {"mode": "DISABLE", "doors": ["minecraft:oak_door"]}}}
        changes, preserved, _ = self.plan({COMPAT_CONFIGS[0]: json.dumps(d).encode(), COMPAT_CONFIGS[1]: b"// non-JSON"})
        self.assertEqual(changes, [])
        self.assertEqual(preserved, list(COMPAT_CONFIGS))

    def test_only_exact_retired_portal_jar_archived(self):
        targets = {AERONAUTICS_PORTALS: Target(Path("replacement"), "unused", 0)}
        changes, extras, manifest = [], [LEGACY_PORTALS, "mods/Vanishmod.jar", "mods/inv_view.jar"], {}
        add_legacy_portals_archive(FakeRemote({LEGACY_PORTALS: LEGACY_PORTALS_SHA256}), targets, changes, extras, manifest)
        self.assertEqual([(c.name, c.action, c.before) for c in changes], [(LEGACY_PORTALS, "archive", LEGACY_PORTALS_SHA256)])
        self.assertEqual(extras, ["mods/Vanishmod.jar", "mods/inv_view.jar"])

    def test_unknown_legacy_binary_preserved(self):
        changes, extras = [], [LEGACY_PORTALS]
        targets = {AERONAUTICS_PORTALS: Target(Path("replacement"), "unused", 0)}
        add_legacy_portals_archive(FakeRemote({LEGACY_PORTALS: "different"}), targets, changes, extras, {})
        self.assertEqual(changes, [])
        self.assertEqual(extras, [LEGACY_PORTALS])

    def test_no_replacement_no_archive(self):
        changes, extras = [], [LEGACY_PORTALS]
        add_legacy_portals_archive(FakeRemote({LEGACY_PORTALS: LEGACY_PORTALS_SHA256}), {}, changes, extras, {})
        self.assertEqual(changes, [])

    def test_pack_config_matches_migration(self):
        root = Path(__file__).resolve().parents[2]
        for name in COMPAT_CONFIGS:
            data = json.loads((root / name).read_text())
            original = json.loads((root / name).read_text())
            edit_compat_config(name, data)
            self.assertEqual(original, data)


if __name__ == "__main__":
    unittest.main()
