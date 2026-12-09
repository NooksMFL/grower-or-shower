import os
import sys
import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
import pandas as pd
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backend as b


def tables(at):
    class Parser(HTMLParser):
        def __init__(self):super().__init__();self.rows=[];self.row=[];self.cell=None
        def handle_starttag(self,tag,attrs):
            if tag=='tr':self.row=[]
            if tag in ('td','th'):self.cell=''
        def handle_data(self,data):
            if self.cell is not None:self.cell+=data
        def handle_endtag(self,tag):
            if tag in ('td','th') and self.cell is not None:self.row.append(self.cell.strip());self.cell=None
            if tag=='tr' and self.row:self.rows.append(self.row)
    result=[]
    for element in at.get('html'):
        if 'mfl-data-table' not in element.proto.body and 'class="gos-progress"' not in element.proto.body:continue
        parser=Parser();parser.feed(element.proto.body)
        if not parser.rows:continue
        frame=pd.DataFrame(parser.rows[1:],columns=parser.rows[0]).replace('—',pd.NA)
        for column in frame:
            try:frame[column]=pd.to_numeric(frame[column])
            except (TypeError,ValueError):pass
        result.append(frame)
    return result


class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / 'ui.sqlite3')
        self.env = patch.dict(os.environ, {'COMPETITIONS_DB': self.path, 'ADMIN_PASSWORD': '', 'SCORING_CONFIRMED': 'false'})
        self.env.start()
        self.network = patch.object(b.requests, 'request')
        response = self.network.start().return_value
        response.status_code = 503
        response.ok = False
        response.headers = {'content-type': 'application/json'}
        import streamlit as st
        st.cache_resource.clear()

    def tearDown(self):
        import streamlit as st
        st.cache_resource.clear()
        self.env.stop()
        self.network.stop()
        self.tmp.cleanup()

    def test_empty_app_renders_all_entries_without_network(self):
        with patch.object(b.requests, 'request') as request:
            at = AppTest.from_file(str(ROOT / 'season18_archive.py')).run()
        at.button(key='open_grower').click().run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.metric[0].value, '12')
        self.assertEqual(at.metric[2].value, '0 / 12')
        self.assertEqual(len(tables(at)[0]), 12)
        self.assertFalse(request.called)

    def test_cards_use_native_html_and_rendering_keeps_saved_baselines(self):
        store=b.Store(self.path)
        entry=b.entrants()[0]
        player={'player_id':entry['player_id'],'player':'<Bad & Name>', 'positions':'ST',
                'club':'Club & City','club_known':True,'age':20,**dict.fromkeys(b.FIELDS,60)}
        with patch.object(b,'utcnow',return_value='2026-11-03T12:00:00+00:00'):
            store.save_profile(entry['player_id'],player)
        before=store.backup()
        at=AppTest.from_file(str(ROOT/'season18_archive.py')).run()
        at.button(key='open_grower').click().run()
        self.assertEqual(list(at.exception),[])
        cards=[e.proto.body for e in at.get('html') if 'class="player gos-player"' in e.proto.body]
        self.assertEqual(len(cards),len(b.entrants()))
        markup=''.join(cards)
        self.assertIn('&lt;Bad &amp; Name&gt;',markup)
        self.assertIn('Club &amp; City',markup)
        self.assertNotIn('<Bad & Name>',markup)
        self.assertEqual(store.backup(),before)

    def test_tables_and_backups_do_not_use_broken_frontend_modules(self):
        at=AppTest.from_file(str(ROOT/'season18_archive.py')).run()
        at.button(key='open_grower').click().run()
        self.assertFalse(at.exception)
        self.assertFalse(at.dataframe)
        self.assertFalse(at.get('download_button'))
        self.assertEqual(len(tables(at)),2)
        frames=[e.proto.srcdoc for e in at.get('iframe')]
        self.assertTrue(any('URL.createObjectURL' in frame for frame in frames))
        self.assertTrue(any('Competition backup JSON' in e.proto.body for e in at.get('html')))

    def test_front_page_choices_and_return_navigation(self):
        at = AppTest.from_file(str(ROOT / 'season18_archive.py')).run()
        self.assertEqual(at.title[0].value, 'Competitions')
        self.assertEqual(len(tables(at)), 0)
        self.assertEqual({x.label for x in at.button}, {'Grower or Shower', 'Top Boy'})
        at.button(key='open_grower').click().run()
        self.assertEqual(at.title[0].value, 'Grower or Shower')
        at.button(key='back_to_competitions').click().run()
        self.assertEqual(at.title[0].value, 'Competitions')
        at.button(key='open_topboy').click().run()
        self.assertEqual(at.title[0].value, 'Top Boy')
        self.assertFalse(any('Sponsor' in x.label for x in at.button))

    def test_top_boy_has_seventeen_entries_and_separate_league_table(self):
        at = AppTest.from_file(str(ROOT / 'season18_archive.py')).run()
        at.button(key='open_topboy').click().run()
        self.assertEqual(list(at.exception), [])
        table_html = next(m.proto.body for m in at.get('html') if '<table class="tb-league-table"' in m.proto.body)
        self.assertEqual(table_html.count('<tr'), 18)
        self.assertIn('/90399/photo.webp', table_html)
        self.assertIn('>AVG</abbr>', table_html)
        self.assertEqual(len(tables(at)[0]), 17)
        self.assertIn('Points', tables(at)[0].columns)
        self.assertEqual(set(tables(at)[0].Entrant), {'Ricky', 'Hawkeye', 'Minty', 'iKenny', 'Nooks', 'Krystian', 'Rhythm', 'ClarkyIsland', 'hcy', 'BaldSherlock', 'Doineann', 'Dan', 'mmewse', 'Daz Shootz', 'Eddie', 'ShadyM', 'Mike'})
        self.assertTrue(tables(at)[0].Points.isna().all())
        self.assertEqual(len(b.Store(self.path).latest()), 0)

    def test_loaded_players_show_baselines_and_gains(self):
        store = b.Store(self.path)
        for entry in b.entrants():
            p = {'player_id': entry['player_id'], 'player': entry['entrant'] + ' Player',
                 'positions': 'CF', 'age': 20, 'club': 'Test Club', 'club_known': True,
                 **dict.fromkeys(b.FIELDS, 50)}
            with patch.object(b, 'utcnow', return_value='2026-10-30T12:00:00+00:00'):
                store.save_profile(entry['player_id'], p)
            with patch.object(b, 'utcnow', return_value='2026-11-05T12:00:00+00:00'):
                store.save_profile(entry['player_id'], {**p, 'overall': 52, 'shooting': 54})
        at = AppTest.from_file(str(ROOT / 'season18_archive.py')).run()
        at.button(key='open_grower').click().run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.metric[2].value, '12 / 12')
        self.assertEqual(at.tabs[0].label,'Progress table')
        progress=next(t for t in tables(at) if 'OVR +/−' in t.columns)
        self.assertTrue((progress['OVR +/−'] == 2).all())
        self.assertTrue((progress['ATTR +/−'] == 4).all())
        cards=[e.proto.body for e in at.get('html') if 'class="player gos-player"' in e.proto.body]
        self.assertEqual(len(cards),12)
        self.assertTrue(all('+2</span>' in card and '+4</span>' in card and '±0</span>' in card for card in cards))

    def test_organiser_can_save_verified_top_boy_score(self):
        with patch.dict(os.environ, {'ADMIN_PASSWORD': 'test-password'}):
            at = AppTest.from_file(str(ROOT / 'season18_archive.py')).run()
            at.button(key='open_topboy').click().run()
            at.text_input(key='topboy_admin_password').set_value('test-password')
            at.run()
            self.assertEqual(list(at.exception), [])
            at.selectbox[1].set_value('Spark')
            at.number_input[0].set_value(68.0)
            at.checkbox[1].check()
            for widget, value in zip(at.number_input[1:4], (2, 3, 4)):
                widget.set_value(value)
            at.text_area[0].set_value('League + cup checked, all four wins with an appearance.')
            submit = next(x for x in at.button if x.label == 'Save organiser review')
            submit.click()
            at.run()
            self.assertEqual(list(at.exception), [])
            table = next(t for t in tables(at) if 'Points' in t.columns)
            self.assertEqual(table.Points.max(), 23)
            self.assertEqual(table.iloc[0]['Eligibility'], 'Within cap')
            self.assertEqual(len(b.Store(self.path).latest()), 0)


if __name__ == '__main__':
    unittest.main()

