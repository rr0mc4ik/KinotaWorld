import json
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from launch_fixes import edit_auth, edit_dimdoors, world_directory


class LaunchFixTests(unittest.TestCase):
    def test_auth_changes_only_timeout(self):
        raw = b'{\n  "loginTimeout": 60,\n  "maxLoginAttempts": 5\n}\n'
        result = edit_auth(raw)
        self.assertEqual(result, raw.replace(b'60', b'180'))
        self.assertEqual(json.loads(result)["maxLoginAttempts"], 5)

    def test_auth_keeps_longer_timeout(self):
        raw = b'{\n  "loginTimeout": 300\n}'
        self.assertEqual(edit_auth(raw), raw)

    def test_auth_rejects_duplicate_keys(self):
        with self.assertRaises(ValueError):
            edit_auth(b'{"loginTimeout": 60, "loginTimeout": 90}')

    def test_dimdoors_preserves_comments_and_other_settings(self):
        raw = b'{\n  // local setting\n  limbo: {\n    defaultToWorldSpawn: true,\n    limboReturnDistanceMin: 100,\n    limboReturnDistanceMax: 200,\n    hardcoreLimbo: false,\n  },\n}\n'
        expected = raw.replace(b': 100', b': 0').replace(b': 200', b': 32')
        self.assertEqual(edit_dimdoors(raw), expected)
        self.assertEqual(edit_dimdoors(expected), expected)

    def test_dimdoors_rejects_unsafe_target(self):
        with self.assertRaises(ValueError):
            edit_dimdoors(b'{limbo: {defaultToWorldSpawn: false}}')

    def test_world_directory(self):
        self.assertEqual(world_directory(b'# server\nlevel-name=My World\nother=1\n'), "My World")
        self.assertEqual(world_directory(b'# server\n'), "world")
        with self.assertRaises(ValueError):
            world_directory(b'level-name=../world\n')
        with self.assertRaises(ValueError):
            world_directory(b'level-name=world\nlevel-name=other\n')

    def test_live_merge_keeps_world_out_of_manifest(self):
        from deploy_server import Target, add_launch_fixes
        dim = "config/dimdoors-config.json5"
        auth = "custom/serverconfig/DirectAuth-config.json"
        data = {
            "server.properties": b"level-name=custom\n",
            auth: b'{\n  "loginTimeout": 60,\n  "maxLoginAttempts": 5\n}\n',
            dim: b'{\n limbo: {\n defaultToWorldSpawn: true,\n limboReturnDistanceMin: 100,\n limboReturnDistanceMax: 200,\n },\n}\n',
        }
        remote = SimpleNamespace(
            path=lambda name: name,
            file_attrs=lambda name: SimpleNamespace(st_size=len(data[name])) if name in data else None,
            sftp=SimpleNamespace(open=lambda name, mode: io.BytesIO(data[name])),
        )
        targets = {dim: Target(Path("unused"), "0" * 64, 0)}
        changes, preserved, manifest = [], [dim], {}
        with tempfile.TemporaryDirectory() as temp:
            add_launch_fixes(remote, targets, changes, preserved, manifest, Path(temp))
            self.assertEqual({c.name for c in changes}, {auth, dim})
            self.assertNotIn(auth, manifest)
            self.assertIn(dim, manifest)
            self.assertEqual(preserved, [])
            self.assertIn(b'"loginTimeout": 180', targets[auth].path.read_bytes())


if __name__ == "__main__":
    unittest.main()
