import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import json
import os
import external_api_bridge as b
import bridge_install

class Tests(unittest.TestCase):
    def setUp(self):
        self.s = {'enabled': True,'url':'https://example.com/api','allowed_fields':['q']}
    def test_disabled(self):
        with self.assertRaises(b.BridgeError): b.request_service({}, {})
    def test_unknown_field(self):
        with self.assertRaises(b.BridgeError): b.request_service(self.s, {'url':'https://other.com'})
    def test_https_only(self):
        with self.assertRaises(b.BridgeError): b.request_service(dict(self.s,url='http://example.com'), {})
    def test_post_denied(self):
        with self.assertRaises(b.BridgeError): b.request_service(dict(self.s,method='POST'), {})
    def test_missing_key(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(b.BridgeError): b.request_service(dict(self.s,key_env='BRIDGE_TEST_KEY'), {})
    def test_fixed_field(self):
        with self.assertRaises(b.BridgeError): b.request_service(dict(self.s,fixed_fields={'q':'fixed'}), {'q':'override'})
    def mock_response(self, opener, raw):
        r=opener.return_value.open.return_value.__enter__.return_value
        r.headers.get_content_type.return_value='application/json'
        r.read.return_value=raw
    @patch.object(b,'build_opener')
    def test_get(self, opener):
        self.mock_response(opener,b'{"ok":true}')
        self.assertEqual(b.request_service(self.s,{'q':'a&b'}),{'ok':True})
        req=opener.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url,'https://example.com/api?q=a%26b')
    @patch.object(b,'build_opener')
    def test_post_key(self, opener):
        self.mock_response(opener,b'{"ok":true}')
        with patch.dict(os.environ,{'BRIDGE_TEST_KEY':'test-only'}):
            b.request_service(dict(self.s,method='POST',allow_read_only_post=True,key_env='BRIDGE_TEST_KEY'),{'q':'hello'})
        req=opener.return_value.open.call_args.args[0]
        self.assertEqual(req.get_header('Authorization'),'Bearer test-only')
        self.assertEqual(json.loads(req.data),{'q':'hello'})
    @patch.object(b,'build_opener')
    def test_size(self, opener):
        self.mock_response(opener,b'x'*(b.MAX_BYTES+1))
        with self.assertRaises(b.BridgeError): b.request_service(self.s,{})
    def test_redirect_denied(self):
        self.assertIsNone(b.NoRedirect().redirect_request(None,None,302,'',{},'https://other.com'))
    def test_list_and_unknown(self):
        with patch.object(b,'config',return_value={'sample':self.s}):
            self.assertIn('sample', b.run({'action':'list'}))
            self.assertIn('Unknown',b.run({'action':'call','service':'bad'}))
    def test_install_preserves_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); (base/'app/plugins').mkdir(parents=True)
            bridge_install.install_bridge(base)
            self.assertTrue((base/'app/plugins/external_api_bridge.py').is_file())
            cfg=base/'bridge-services.json'; cfg.write_text('custom')
            bridge_install.install_bridge(base)
            self.assertEqual(cfg.read_text(),'custom')

if __name__=='__main__': unittest.main()
