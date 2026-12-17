import sys
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grower19 as g

def response(code=200,data=None):
    r=Mock(ok=code==200,status_code=code)
    r.json.return_value=data
    return r
class FeedFallback(unittest.TestCase):
    def test_expired_token_and_public_api_limit_fall_back_to_raw(self):
        repo=g.Repository('private-token');repo.session.get=Mock(return_value=response(401))
        with patch('requests.get',side_effect=[response(403),response(data=g.empty())]) as read:
            self.assertEqual(repo.load(),g.empty())
        self.assertIn('raw.githubusercontent.com',read.call_args.args[0])
        self.assertNotIn('Authorization',read.call_args.kwargs['headers'])
    def test_edit_does_not_use_cdn_fallback(self):
        repo=g.Repository('bad-token');repo.session.get=Mock(return_value=response(401))
        with patch('requests.get') as public:
            with self.assertRaises(g.SavedDataError):repo.load(public_fallback=False)
            public.assert_not_called()
    def test_failed_reads_never_produce_empty_replacement(self):
        repo=g.Repository();repo.session.get=Mock(return_value=response(403))
        with patch('requests.get',return_value=response(503)):
            with self.assertRaises(g.SavedDataError):repo.load()
    def test_refresh_keeps_last_good_table_when_all_reads_fail(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        state=g.add_entry(g.empty(),'Saved entrant',1,{'player_id':1,'player':'Saved player',**dict.fromkeys(g.FIELDS,60)})
        st.cache_data.clear()
        with patch('importlib.reload',side_effect=lambda module:module),patch.object(g.Repository,'load',side_effect=[state,g.SavedDataError('Unavailable')]):
            at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
            at.button[0].click().run()
        self.assertEqual(list(at.exception),[])
        self.assertTrue(any('Saved player' in e.proto.body for e in at.get('html')))
        self.assertTrue(any('last saved results' in e.value for e in at.warning))
if __name__=='__main__':unittest.main()
