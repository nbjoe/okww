"""Offline tests of third-stage evidence validation."""
import hashlib,json,unittest
from remote_check import verify,verify_keys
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

    def test_digit_pair(self):
        host=['key 0 0 56 100','key 0 1 -56 135','done ack=1 errors=0 keys=1 tick=98']
        rows=[dict(digits='12345678'),{}]
        verify_keys(host,rows,'digits')
        self.assertEqual(rows[1]['keys'],[(56,100),(-56,135)])

    def test_missing_release(self):
        with self.assertRaises(ValueError):
            verify_keys(['key 0 0 56 100','done ack=1 errors=0 keys=1 tick=98'],
                        [dict(digits='12345678'),{}],'digits')

    def test_keypad_left(self):
        with self.assertRaises(ValueError):
            verify_keys(['key 0 0 65430 7','key 0 1 -65430 50','done ack=1 errors=0 keys=1 tick=98'],
                        [dict(digits='12345673'),{}],'matrix')

    def test_reversed_chord_release(self):
        events=[f'key 0 {i} {k} {i*10}' for i,k in enumerate((100,102,-100,-102))]
        with self.assertRaises(ValueError):
            verify_keys(events+['done ack=1 errors=0 keys=2 tick=98'],[dict(digits='12345677'),{}],'matrix')

    def test_mixed_frame(self):
        rows=[json.dumps(dict(seq=i,digest=hashlib.sha256(str(12345678+j).encode()).hexdigest(),
                              capture=1,ocr=35)) for i,j in [(0,0),(0,0),(0,1),(1,1)]]
        rows.append(json.dumps(dict(finished=True,reads=4,seconds=.5)))
        result=summarize(self.host,rows)
        self.assertEqual(result['exact'],3)
        self.assertEqual(result['mismatches_observed_source'],[(0,1)])
        self.assertEqual(result['confirmed_twice'],1)
        self.assertEqual(result['distinct'],2)
