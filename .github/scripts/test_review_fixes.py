import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

from launch_fixes import edit_sable, edit_jade
from deploy_server import Target, Change, add_review_config_changes, archive_legacy_pack_jars


class ReviewFixTests(unittest.TestCase):
    def test_sable_preserves_other_settings_and_crlf(self):
        raw = b'# custom\r\ndisable_udp_pipeline = false\r\nattempt_udp_networking = true # note\r\nother = 42\r\n'
        expected = raw.replace(b'= false', b'= true').replace(b'= true # note', b'= false # note')
        self.assertEqual(edit_sable(raw), expected)
        self.assertEqual(edit_sable(expected), expected)
        self.assertEqual(tomllib.loads(expected.decode())["other"], 42)

    def test_sable_rejects_missing_settings(self):
        with self.assertRaises(ValueError):
            edit_sable(b'disable_udp_pipeline = false\n')

    def test_jade_preserves_custom_overrides(self):
        raw = b'{"minecraft":{"furnace":true},"other":{"feature":false}}'
        result = edit_jade(raw)
        data = json.loads(result)
        self.assertTrue(data["minecraft"]["furnace"])
        self.assertFalse(data["other"]["feature"])
        self.assertFalse(data["minecraft"]["item_storage"])
        self.assertEqual(data["minecraft"]["item_storage.normal_amount"], 0)
        self.assertTrue(data["minecraft"]["fluid_storage.detailed"])
        self.assertEqual(edit_jade(result), result)
        self.assertIn("minecraft", json.loads(edit_jade(None)))

    def test_jade_rejects_invalid_or_duplicate_keys(self):
        for raw in (b'[]', b'{"minecraft":null}', b'{"minecraft":{},"minecraft":{}}'):
            with self.assertRaises(ValueError):
                edit_jade(raw)

    def test_live_plan_creates_override_and_backs_up_sable(self):
        sable = "config/sable-common.toml"
        jade = "config/jade/server-plugin-overrides.json"
        data = {sable: b'disable_udp_pipeline = false\nattempt_udp_networking = true\ncustom = 7\n'}
        remote = SimpleNamespace(
            path=lambda name: name,
            file_attrs=lambda name: SimpleNamespace(st_size=len(data[name])) if name in data else None,
            sftp=SimpleNamespace(open=lambda name, mode: io.BytesIO(data[name])),
        )
        targets = {sable: Target(Path("unused"), "0" * 64, 0)}
        changes, preserved, manifest = [], [sable], {}
        with tempfile.TemporaryDirectory() as temp:
            add_review_config_changes(remote, targets, changes, preserved, manifest, Path(temp), True, True)
            self.assertEqual({c.name: c.action for c in changes}, {sable: "replace", jade: "install"})
            self.assertNotIn(jade, manifest)
            self.assertIn(sable, manifest)
            self.assertEqual(preserved, [])
            self.assertEqual(tomllib.loads(targets[sable].path.read_text())["custom"], 7)

    def test_retired_mekanism_patch_checks_existing_archive(self):
        old = "mods/mekanismupgradepatch-1.0.0.jar"
        targets = {"mods/Mekanism-1.21.1-10.7.19.85.jar": object()}
        with self.assertRaises(ValueError):
            archive_legacy_pack_jars(None, targets, [Change(old, "archive", "0" * 64)], [], {})
        verified = "89dd4f5c2176e298bebd7f43ddf7c3033d982e2d823768ec8f696612ca83a317"
        archive_legacy_pack_jars(None, targets, [Change(old, "archive", verified)], [], {})

    def test_retired_hexcc_checks_existing_archive(self):
        old = "mods/hexcc-neoforge-0.9.1.jar"
        targets = {"mods/hexcc-neoforge-1.0.1.jar": object()}
        with self.assertRaises(ValueError):
            archive_legacy_pack_jars(None, targets, [Change(old, "archive", "0" * 64)], [], {})
        archive_legacy_pack_jars(None, targets, [Change(old, "archive", "01d2f1575eb78d12f5b91860ac212c3bd791226105f2e6af234e66f332b46a5b")], [], {})

    def test_retired_hexcc_rejects_unknown_jar_without_manifest(self):
        old = "mods/hexcc-neoforge-0.9.1.jar"
        remote = SimpleNamespace(
            path=lambda name: name,
            file_attrs=lambda name: SimpleNamespace(st_size=3) if name == old else None,
            sftp=SimpleNamespace(open=lambda name, mode: io.BytesIO(b"bad")),
        )
        with self.assertRaises(ValueError):
            archive_legacy_pack_jars(remote, {"mods/hexcc-neoforge-1.0.1.jar": object()}, [], [old], {})

    def test_retired_mekanism_patch_rejects_unknown_jar(self):
        old = "mods/mekanismupgradepatch-1.0.0.jar"
        remote = SimpleNamespace(
            path=lambda name: name,
            file_attrs=lambda name: SimpleNamespace(st_size=3) if name == old else None,
            sftp=SimpleNamespace(open=lambda name, mode: io.BytesIO(b"bad")),
        )
        with self.assertRaises(ValueError):
            archive_legacy_pack_jars(remote, {"mods/Mekanism-1.21.1-10.7.19.85.jar": object()}, [], [old], {})


if __name__ == "__main__":
    unittest.main()
