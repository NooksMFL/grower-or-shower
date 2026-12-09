import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grower19 as g

class DeploymentReload(unittest.TestCase):
    def test_cached_old_module_is_reloaded_for_all_nine_players(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        snapshot = json.loads(Path(__file__).with_name('season19_snapshot.json').read_text())
        self.assertEqual(len(snapshot['players']), 9)
        del g.performance  # Reproduce the older imported module in the live traceback.
        st.cache_data.clear()
        response = Mock(ok=True)
        response.json.return_value = snapshot
        session = Mock()
        session.headers = {}
        session.get.return_value = response
        with patch('requests.Session', return_value=session):
            at = AppTest.from_file(str(Path(__file__).resolve().parents[2] / 'season18/app.py')).run(timeout=20)
        self.assertEqual(list(at.exception), [])
        self.assertTrue(callable(g.performance))
        html = '\n'.join(e.proto.body for e in at.get('html'))
        for row in snapshot['players'].values():
            self.assertIn(row['profile']['player'], html)
            self.assertIn(str(row['player_id']) + '/photo.webp', html)

if __name__ == '__main__':
    unittest.main()
