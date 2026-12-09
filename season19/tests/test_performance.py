import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grower19 as g

def record(season='Season 19',kind='LEAGUE',name='Spark'):
    return {'competition':{'season':{'name':season},'type':kind,'name':name},'stats':{'nbMatches':2,'goals':3,'assists':1,'rating':15.5,'time':10800}}
class MatchStats(unittest.TestCase):
    def test_only_season19_league_and_cup(self):
        result=g.performance([record(),record(kind='CUP'),record('Season 18'),record(kind='FRIENDLY'),record(name='Pre-season Cup'),record(name='Arena')])
        self.assertEqual(result,{'appearances':4,'goals':6,'assists':2,'minutes':360,'average_rating':7.75})
    def test_missing_is_unknown_empty_is_zero(self):
        self.assertIsNone(g.performance(None)['appearances'])
        self.assertEqual(g.performance([])['appearances'],0)
        self.assertIsNone(g.performance([])['average_rating'])
    def test_missing_goals_not_guessed(self):
        r=record();del r['stats']['goals'];self.assertIsNone(g.performance([r])['goals'])
    def test_record_error_preserves_previous_matches_and_baseline(self):
        p={'player_id':1,'player':'Test',**dict.fromkeys(g.FIELDS,60)}
        state=g.add_entry(g.empty(),'Test',1,p);state['players']['1']['records']=[record()]
        def fail(_):raise g.MFLError('Busy')
        result=g.collect(state,lambda _:p,0,fail)
        self.assertEqual(result['players']['1']['records'],[record()]);self.assertEqual(result['players']['1']['baseline'],state['players']['1']['baseline'])
        self.assertTrue(result['errors'])
if __name__=='__main__':unittest.main()
