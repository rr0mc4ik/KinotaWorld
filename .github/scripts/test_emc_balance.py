"""Regression tests for targeted ProjectE migration (no network or live server)."""
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from deploy_server import (
    EMC_CONFIG, EMC_OVERLAY, EMC_RECIPE, Target, add_emc_balance_changes, edit_emc_config, emc_caps,
)

ROOT = Path(__file__).resolve().parents[2]

class Remote:
    def __init__(self, files):
        self.files = files
        self.sftp = self
    def file_attrs(self, name):
        if name in self.files:
            return SimpleNamespace(st_size=len(self.files[name]))
        return None
    def path(self, name):
        return name
    def open(self, name, mode):
        assert mode == "rb"
        return io.BytesIO(self.files[name])
    def digest(self, name, attrs):
        return hashlib.sha256(self.files[name]).hexdigest()

def target(name):
    path = ROOT / name
    return Target(path, hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_size)


class EMCTests(unittest.TestCase):
    def setUp(self):
        self.overlay = target(EMC_OVERLAY)
        self.caps = emc_caps(json.loads(self.overlay.path.read_bytes()))

    def test_caps(self):
        self.assertEqual(len(self.caps), 42)
        self.assertEqual(self.caps["id", "minecraft:coal"], 32)
        self.assertEqual(self.caps["id", "minecraft:gunpowder"], 180)
        self.assertEqual(self.caps["id", "minecraft:gunpowder"] % 9, 0)
        recipe = json.loads((ROOT / "kubejs/data/botania/recipe/mana_infusion/flint_to_gunpowder.json").read_bytes())
        self.assertIn({"type": "neoforge:false"}, recipe["neoforge:conditions"])
        self.assertEqual(self.caps["id", "minecraft:bubble_coral_block"], 4)
        self.assertEqual(self.caps["id", "minecraft:music_disc_creator"], 1728)
        self.assertNotIn(("tag", "c:ingots/iron"), self.caps)

    def test_preserves_unrelated_and_lower(self):
        data = {"comment": "local", "entries": [
            {"id": "minecraft:gravel", "emc": 4},
            {"id": "minecraft:coal", "emc": 0},
            {"tag": "c:ingots/iron", "emc": 256},
            {"id": "custom:gear", "emc": 123},
        ]}
        edit_emc_config(data, self.caps)
        self.assertEqual(data["comment"], "local")
        self.assertEqual(data["entries"][:4], [
            {"id": "minecraft:gravel", "emc": 1},
            {"id": "minecraft:coal", "emc": 0},
            {"tag": "c:ingots/iron", "emc": 256},
            {"id": "custom:gear", "emc": 123},
        ])
        before = json.dumps(data, sort_keys=True)
        edit_emc_config(data, self.caps)
        self.assertEqual(before, json.dumps(data, sort_keys=True))

    def test_pack_config_already_capped(self):
        data = json.loads((ROOT / EMC_CONFIG).read_bytes())
        before = json.dumps(data)
        edit_emc_config(data, self.caps)
        self.assertEqual(before, json.dumps(data))

    def test_plan_only_edits_target_config(self):
        raw = b'{"entries":[{"id":"minecraft:coal","emc":128},{"id":"custom:gear","emc":750}]}'
        files = {EMC_CONFIG: raw}
        targets = {EMC_CONFIG: target(EMC_CONFIG), EMC_OVERLAY: self.overlay, EMC_RECIPE: target(EMC_RECIPE)}
        changes, preserved, manifest = [], [EMC_CONFIG, "config/unrelated.toml"], {}
        with tempfile.TemporaryDirectory() as tmp:
            add_emc_balance_changes(Remote(files), targets, changes, preserved, manifest, Path(tmp))
            new = json.loads(targets[EMC_CONFIG].path.read_bytes())
            self.assertEqual(new["entries"][0]["emc"], 32)
            self.assertEqual(new["entries"][1]["emc"], 750)
            self.assertEqual(len(changes), 1)
            self.assertEqual(changes[0].name, EMC_CONFIG)
            self.assertEqual(changes[0].before, hashlib.sha256(raw).hexdigest())
            self.assertEqual(preserved, ["config/unrelated.toml"])
            self.assertEqual(manifest[EMC_CONFIG], targets[EMC_CONFIG].digest)
        self.assertEqual(files[EMC_CONFIG], raw)

    def test_modified_overlay_and_invalid_json_rejected(self):
        for files in ({EMC_OVERLAY: b"local data"}, {EMC_CONFIG: b"not json"}):
            targets = {EMC_CONFIG: target(EMC_CONFIG), EMC_OVERLAY: self.overlay, EMC_RECIPE: target(EMC_RECIPE)}
            changes = []
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                add_emc_balance_changes(Remote(files), targets, changes, [], {}, Path(tmp))
            self.assertEqual(changes, [])


if __name__ == "__main__":
    unittest.main()
