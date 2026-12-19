import io, json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from deploy_server import Target, add_review_config_changes
from remaining_fixes import *

class Tests(unittest.TestCase):
    def test_settings(self):
        a=b'view-distance=12\r\nsimulation-distance=6\r\nother=custom\r\n'
        b=b'view-distance=8\r\nsimulation-distance=5\r\nother=custom\r\n'
        self.assertEqual(edit_server(a),b)
        self.assertEqual(edit_server(b),b)
        self.assertEqual(edit_server(b'view-distance=4\nsimulation-distance=3\n'),b'view-distance=4\nsimulation-distance=3\n')
        self.assertEqual(edit_voicechat(b'tcp_rate_limit=16\nport=24454\n'),b'tcp_rate_limit=32\nport=24454\n')
        self.assertEqual(edit_voicechat(b'tcp_rate_limit=64\n'),b'tcp_rate_limit=64\n')
        with self.assertRaises(ValueError):edit_voicechat(b'tcp_rate_limit=16\ntcp_rate_limit=64\n')
    def test_tags(self):
        raw=b'{"values":["#miencraft:is_plains","custom:biome"],"replace":false}'
        out=edit_tag(raw,SMOKELEAF)
        self.assertIn("custom:biome",json.loads(out)["values"])
        self.assertNotIn("#miencraft:is_plains",json.loads(out)["values"])
        self.assertEqual(edit_tag(out,SMOKELEAF),out)
        raw=b'{"values":["createbb:brass_call_bell","custom:block"],"replace":false}'
        out=edit_tag(raw,CREATE)
        self.assertIn("custom:block",json.loads(out)["values"])
        self.assertIn({"id":"createbb:brass_call_bell","required":False},json.loads(out)["values"])
        self.assertEqual(edit_tag(out,CREATE),out)
    def test_plan(self):
        data={SERVER:b'view-distance=10\nsimulation-distance=10\n',VOICECHAT:b'tcp_rate_limit=16\n',SMOKELEAF:b'{"values":["#miencraft:is_plains"]}',CREATE:b'{"values":["createbb:brass_call_bell"]}'}
        remote=SimpleNamespace(path=lambda name:name,file_attrs=lambda name:SimpleNamespace(st_size=len(data[name])) if name in data else None,sftp=SimpleNamespace(open=lambda name,mode:io.BytesIO(data[name])))
        changes,preserved,manifest=[],list(data),{}
        targets={name:Target(Path("unused"),"0"*64,0) for name in data if name!=SERVER}
        with tempfile.TemporaryDirectory() as temp:
            add_review_config_changes(remote, targets, changes, preserved, manifest, Path(temp), False, False, True)
            self.assertEqual({c.name for c in changes},set(data))
            self.assertNotIn(SERVER,manifest)
            self.assertNotIn("config/immersive_portals.json",targets)
            self.assertEqual(targets[SERVER].path.read_bytes(),b'view-distance=8\nsimulation-distance=5\n')
if __name__=="__main__":unittest.main()
