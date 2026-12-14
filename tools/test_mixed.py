"""Offline failure cases for the VNC mixed-input audit."""
import json,unittest
from remote_check import verify_mix
from remote_ocr import align_cursor,position_for_card,Displaced
from unittest.mock import Mock

class CursorGuard(unittest.TestCase):
    def test_pause_rechecks_exact_card(self):
        align=Mock(side_effect=[Displaced('drift'),0])
        refresh=Mock(return_value=(5,'12345678'))
        self.assertEqual(position_for_card(align,refresh,lambda:True,5,'12345678',lambda _:None),(0,1))
        refresh.assert_called_once()

    def test_no_resume_on_changed_card(self):
        align=Mock(side_effect=Displaced('drift'))
        with self.assertRaisesRegex(RuntimeError,'challenge changed'):
            position_for_card(align,lambda:(5,'12345679'),lambda:True,5,'12345678',lambda _:None)
        align.assert_called_once()

    def test_realign(self):
        sent=[]
        positions=iter([0,1])
        attempts=align_cursor(lambda:True,lambda:True,sent.append,lambda:next(positions),1,lambda _:None)
        self.assertEqual((attempts,sent),(1,[1,1]))

    def test_no_retarget_on_focus_loss(self):
        states=iter([True,False])
        sent=[]
        with self.assertRaisesRegex(RuntimeError,'no longer ready'):
            align_cursor(lambda:next(states),lambda:True,sent.append,lambda:1,1,lambda _:None)
        self.assertEqual(sent,[1])

    def test_bounded_retries(self):
        sent=[]
        with self.assertRaisesRegex(RuntimeError,'displaced'):
            align_cursor(lambda:True,lambda:True,sent.append,lambda:0,1,lambda _:None)
        self.assertEqual(sent,[1,1,1])

def evidence(mode):
    host=['connected','code 0 11111112','mixed 0 0 50 0 0 128','mixed 0 1 1 480 810 152',
          'mixed 0 2 -1 480 810 194','mixed 0 3 -50 0 0 205','code 1 22222221',
          'endstate 0 0 0','reset 0 0 0','done ack=1 errors=0 keys=1 tick=32']
    guest=[json.dumps(dict(index=i,mode=mode,digits=s,ms=40+300*i))
           for i,s in enumerate(('11111112','22222221'))]+['ocr complete 1']
    if mode in ('fault','focus'):guest.append('cancelled 0')
    return host,guest

class MixedEvidence(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(len(verify_mix(*evidence('mixed'),'mixed',1)),2)

    def test_focus_order(self):
        h,g=evidence('focus')
        h[4:6]=['mixed 0 2 -50 0 0 194','mixed 0 3 -1 480 810 205']
        verify_mix(h,g,'focus',1)
        h[5]='mixed 0 3 -50 0 0 205'
        with self.assertRaises(ValueError):verify_mix(h,g,'focus',1)

    def test_invalid_stream(self):
        for i,line in [(3,'mixed 0 1 1 1440 810 152'),(5,''),(7,'endstate 1 50 0'),
                       (8,''),(9,'done ack=1 errors=1 keys=1 tick=11')]:
            with self.subTest(line=line):
                h,g=evidence('mixed')
                h[i]=line
                with self.assertRaises(ValueError):verify_mix(h,g,'mixed',1)

    def test_missing_exception(self):
        h,g=evidence('fault')
        with self.assertRaises(ValueError):verify_mix(h,g[:-1],'fault',1)

    def test_early_soak(self):
        h,g=evidence('soak')
        g[1]=g[1].replace('340','240')
        with self.assertRaises(ValueError):verify_mix(h,g,'soak',1)

    def test_snapshot_is_not_complete(self):
        h,g=evidence('soak')
        self.assertEqual(len(verify_mix(h[:-3],g[:-1],'soak',1,partial=True)),2)
        with self.assertRaises(ValueError):verify_mix(h[:-3],g[:-1],'soak',1)

    def test_cut_must_have_both_sides(self):
        h,g=evidence('drop')
        h=h[:4]+['cut 0 50 1','endstate 2 50 1','reset 0 0 0','done ack=0 errors=0 keys=1 tick=48']
        g=[g[0],'disconnect observed 0']
        verify_mix(h,g,'drop',1)
        with self.assertRaises(ValueError):verify_mix(h,g[:-1],'drop',1)
        with self.assertRaises(ValueError):verify_mix(h[:4]+h[5:],g,'drop',1)

    def test_releases_may_not_swap_in_soak(self):
        h,g=evidence('soak')
        h[4:6]=['mixed 0 2 -50 0 0 194','mixed 0 3 -1 480 810 205']
        with self.assertRaises(ValueError):verify_mix(h,g,'soak',1)
