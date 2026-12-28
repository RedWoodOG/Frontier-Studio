import unittest
from concurrent.futures import ThreadPoolExecutor
from studio_window import WindowGate

class LaunchTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.visible=False
        self.gate=WindowGate(lambda:self.visible,lambda:self.now)
        self.calls=[]
    def run_one(self,route='/'):
        return self.gate.request(route,self.calls.append)
    def test_nine_simultaneous(self):
        with ThreadPoolExecutor(max_workers=9) as pool:
            results=list(pool.map(self.run_one,['/']*9))
        self.assertEqual(results.count('opened'),1)
        self.assertEqual(self.calls,['/'])
    def test_minimized_or_throttled(self):
        self.run_one()
        self.now=3600
        self.visible=True
        self.assertEqual(self.run_one(),'reused')
    def test_closed(self):
        self.run_one()
        self.gate.heartbeat('one')
        self.gate.heartbeat('one',True)
        self.assertEqual(self.run_one(),'opened')
    def test_route(self):
        self.run_one()
        self.run_one('/?panel=setup')
        self.assertEqual(self.gate.heartbeat('one'),'/?panel=setup')
        self.assertIsNone(self.gate.heartbeat('one'))
        self.assertEqual(len(self.calls),1)
    def test_crash(self):
        self.run_one()
        self.gate.heartbeat('one')
        self.now=13
        self.assertEqual(self.run_one(),'opened')
    def test_start_fails(self):
        with self.assertRaises(OSError):
            self.gate.request('/',lambda r:(_ for _ in ()).throw(OSError()))
        self.assertEqual(self.run_one(),'opened')
