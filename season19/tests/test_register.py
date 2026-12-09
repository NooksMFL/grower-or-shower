import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grower19 as g
from register import register

class RegistrationTests(unittest.TestCase):
    def test_repeated_queue_never_refreshes_baseline(self):
        p={'player_id':701915,'player':'Example',**dict.fromkeys(g.FIELDS,60)}
        entries=[{'entrant':'Shootz','player_id':701915}]
        first=register(g.empty(),entries,lambda _:p)
        def forbidden(_):raise AssertionError('Registered player must not be fetched again')
        self.assertEqual(register(first,entries,forbidden),first)
    def test_duplicate_owner_is_rejected(self):
        p={'player_id':701915,'player':'Example',**dict.fromkeys(g.FIELDS,60)}
        state=register(g.empty(),[{'entrant':'Shootz','player_id':701915}],lambda _:p)
        with self.assertRaises(ValueError):register(state,[{'entrant':'Other','player_id':701915}])

if __name__=='__main__':unittest.main()
