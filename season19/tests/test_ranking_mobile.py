import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grower19 as g
import grower19_view as view
class RankingAndMobile(unittest.TestCase):
    def test_ovr_gain_takes_priority_then_attributes_then_shared_rank(self):
        state=g.empty()
        for i,name in enumerate(['Nooks','Rhythm','ShadyM','Other'],1):
            state=g.add_entry(state,name,i,{'player_id':i,'player':name,**dict.fromkeys(g.FIELDS,60)})
        for pid,ovr,defence in [('1',3,13),('2',1,1),('3',1,1),('4',0,20)]:
            state['players'][pid]['profile']['overall']+=ovr
            state['players'][pid]['profile']['defense']+=defence
        rows=g.leaderboard(state)
        self.assertEqual([r['entrant'] for r in rows],['Nooks','Rhythm','ShadyM','Other'])
        self.assertEqual([r['rank'] for r in rows],[1,2,2,4])
        self.assertEqual(rows[3]['total'],20)
    def test_mobile_summary_contains_identity_and_ovr_without_full_table(self):
        state=g.add_entry(g.empty(),'A < B',1,{'player_id':1,'player':'Some Player','positions':'CM','age':21,**dict.fromkeys(g.FIELDS,60)})
        html=view.leaderboard_html(g.leaderboard(state))
        self.assertIn('A &lt; B',html)
        self.assertIn('OVR GAIN',html)
        self.assertIn('<details><summary>',html)
        self.assertIn('@media(max-width:760px)',html)
        self.assertIn('.desktop-results{display:none!important}',html)
if __name__=='__main__':unittest.main()
