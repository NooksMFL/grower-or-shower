import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grower19 as g

def p(pid=1,**extra):return {'player_id':pid,'player':'Test Player','positions':'CB',**dict.fromkeys(g.FIELDS,60),**extra}
class Competition(unittest.TestCase):
    def test_entry_saves_all_starting_values_once(self):
        s=g.add_entry(g.empty(),'First',1,p());before=copy.deepcopy(s)
        result=g.collect(s,lambda _:p(overall=61,defense=62),0)
        self.assertEqual(result['players']['1']['baseline'],before['players']['1']['baseline'])
        self.assertEqual(s,before)
        row=g.leaderboard(result)[0];self.assertEqual(row['total'],2);self.assertEqual(row['gains']['overall'],1)
        with self.assertRaises(ValueError):g.add_entry(result,'Other',1,p())
    def test_failed_scan_retains_player_and_completed_time(self):
        s=g.add_entry(g.empty(),'First',1,p());s['last_complete_at']='old'
        def fail(_):raise g.MFLError('Busy')
        r=g.collect(s,fail,0)
        self.assertEqual(r['players'],s['players']);self.assertEqual(r['last_complete_at'],'old');self.assertEqual(len(r['errors']),1)
    def test_incomplete_scan_cannot_zero_attributes(self):
        s=g.add_entry(g.empty(),'First',1,p())
        r=g.collect(s,lambda _:{'player_id':1},0)
        self.assertEqual(r['players'],s['players']);self.assertTrue(r['errors'])
    def test_ties_and_negative_changes(self):
        s=g.add_entry(g.empty(),'A',1,p());s=g.add_entry(s,'B',2,p(2));s=g.add_entry(s,'C',3,p(3))
        s['players']['3']['profile']['pace']=59
        rows=g.leaderboard(s);self.assertEqual([r['rank'] for r in rows],[1,1,3]);self.assertEqual(rows[-1]['total'],-1)
    def test_rejects_wrong_season_and_corrupt_baselines(self):
        with self.assertRaises(g.SavedDataError):g.validate({'version':1,'season':18,'players':{}})
        s=g.add_entry(g.empty(),'A',1,p());del s['players']['1']['baseline']['pace']
        with self.assertRaises(g.SavedDataError):g.validate(s)
    def test_ids_and_duplicates(self):
        self.assertEqual(g.player_id('https://app.playmfl.com/players/337204'),337204)
        with self.assertRaises(ValueError):g.player_id('https://evil.test/1')
        s=g.add_entry(g.empty(),'A',1,p())
        with self.assertRaises(ValueError):g.add_entry(s,'a',2,p(2))
    def test_mfl_profile_shape(self):
        q=g.profile({'metadata':{'firstName':'Test','lastName':'Player','positions':['CB'],**dict.fromkeys(g.FIELDS,63)}},7)
        self.assertEqual(q['player'],'Test Player');self.assertEqual(q['overall'],63)
    def test_stable_revision_required_for_edit(self):
        repo=g.Repository()
        with patch.object(repo,'revision',side_effect=['old','new']),patch.object(repo,'load',return_value=g.empty()):
            with self.assertRaises(g.SavedDataError):repo.read_for_edit()
    def test_empty_app_and_populated_cards_render(self):
        from streamlit.testing.v1 import AppTest
        import streamlit as st
        for state in [g.empty(),g.add_entry(g.empty(),'Name <script>',1,p())]:
            st.cache_data.clear()
            with patch('importlib.reload',side_effect=lambda module:module), patch.object(g.Repository,'load',return_value=state):
                at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run(timeout=20)
                self.assertEqual(list(at.exception),[])
                if state['players']:
                    self.assertTrue(any('Name &lt;script&gt;' in e.proto.body for e in at.get('html')))
    def test_existing_entrypoint_opens_new_season(self):
        from streamlit.testing.v1 import AppTest
        import streamlit as st
        st.cache_data.clear()
        with patch('importlib.reload',side_effect=lambda module:module), patch.object(g.Repository,'load',return_value=g.empty()):
            at=AppTest.from_file(str(Path(__file__).resolve().parents[2]/'season18/app.py')).run(timeout=20)
            self.assertEqual(list(at.exception),[])
            self.assertEqual(at.sidebar.radio[0].value,'Season 19 · Grower or Shower')
    def test_concurrent_save_is_rejected(self):
        from unittest.mock import Mock
        repo=g.Repository();ok=lambda data:Mock(ok=True,json=lambda:data)
        repo.session.get=Mock(return_value=ok({'tree':{'sha':'tree'}}))
        repo.session.post=Mock(side_effect=[ok({'sha':'newtree'}),ok({'sha':'newcommit'})])
        repo.session.patch=Mock(return_value=Mock(status_code=422,ok=False))
        with self.assertRaises(g.SavedDataError):repo.save(g.empty(),'old')
        self.assertFalse(repo.session.patch.call_args.kwargs['json']['force'])

if __name__=='__main__':unittest.main()
