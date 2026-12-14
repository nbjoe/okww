"""Offline tests of third-stage evidence validation."""
import hashlib,json,unittest
from remote_check import verify
from moon_check import summarize

class CheckRemote(unittest.TestCase):
    def setUp(self):
        self.host=['code 0 12345678','down 0 480 810','click 1 0 480 810',
                   'code 1 12345679','done ack=1 errors=0 keys=0 tick=123']
        self.guest=[json.dumps(dict(index=i,mode='roi',digits=str(12345678+i),ms=42+i*100))
                    for i in range(2)]+['ocr complete 1']

    def test_matched(self):
        self.assertEqual(2,len(verify(self.host,self.guest,'roi',1)))

    def test_partial(self):
        with self.assertRaises(ValueError):verify(self.host[:-1],self.guest,'roi',1)

    def test_same_parity_wrong_digit(self):
        self.guest[0]=self.guest[0].replace('12345678','12345668')
        with self.assertRaises(ValueError):verify(self.host,self.guest,'roi',1)

    def test_wrong_press(self):
        self.host[1]='down 0 1440 810'
        with self.assertRaises(ValueError):verify(self.host,self.guest,'roi',1)

    def test_mixed_frame(self):
        rows=[json.dumps(dict(seq=i,digest=hashlib.sha256(str(12345678+j).encode()).hexdigest(),
                              capture=1,ocr=35)) for i,j in [(0,0),(0,0),(0,1),(1,1)]]
        rows.append(json.dumps(dict(finished=True,reads=4,seconds=.5)))
        result=summarize(self.host,rows)
        self.assertEqual(result['exact'],3)
        self.assertEqual(result['mismatches_observed_source'],[(0,1)])
        self.assertEqual(result['confirmed_twice'],1)
        self.assertEqual(result['distinct'],2)
