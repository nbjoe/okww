"""Offline regression checks for interruptions and mismatched result files."""
import json
from pathlib import Path
import tempfile
import unittest
from soak_check import audit,DIR,names,rows,verify_feedback
class ArchiveTests(unittest.TestCase):
    def test_incomplete_segment(self):
        with tempfile.TemporaryDirectory(dir=DIR.parent.parent/'cache') as d:
            f=Path(d)/'test.jsonl'
            f.write_bytes(b'{"complete":1}\r\n{"next":')
            self.assertEqual(rows(f),([{'complete':1}],True))
            f.write_bytes(b'{"bad":\n{"complete":1}\n')
            with self.assertRaises(ValueError):rows(f)
    def test_wrong_group(self):
        for key in ['1080roi/../../a','1080roi-2','720','1080 roi','']:
            with self.assertRaises(ValueError):names(key)
    def test_recorded_interruption(self):
        report=audit('1080roi')
        self.assertFalse(report['complete'])
        self.assertFalse(report['clean_input'])
        self.assertEqual(report['capture']['blocks'],17)
        self.assertEqual(report['capture']['distinct'],24455)
        self.assertEqual(report['capture']['other_presses'],4)
        self.assertEqual(report['ocr']['count_at_last_checkpoint'],1080)
        self.assertEqual(report['ocr']['correct_at_last_checkpoint'],1080)
    def test_consistency(self):
        with tempfile.TemporaryDirectory(dir=DIR.parent.parent/'cache') as d:
            f=Path(d)/'stability1080roi-intervals.jsonl'
            f.write_text('{"elapsed":30,"valid":3,"samples":3,"invalid":1}\n')
            with self.assertRaisesRegex(ValueError,'invalid frame counts'):audit('1080roi',Path(d))
    def test_verify_click(self):
        obs=[[1.0,'paint',10],[1.030,'press',1770,426],[1.040,'release',1770,426]]
        actions={'start':1,'end':2,'sent':[[1.020,1.010,10]],'visual_ack_ms':[60.0]}
        data=dict(duration=1,source_fps=1,sent=1,visual_ack=1,
                  from_capture_start_to_press_ms=[20]*3,from_paint_to_press_ms=[30]*3,from_send_to_visible_ack_ms=[60]*3)
        self.assertTrue(verify_feedback(actions,obs,data)['all_pairs_verified'])
        obs[1][2]=0
        self.assertFalse(verify_feedback(actions,obs,data)['all_pairs_verified'])
        obs[1][2]=1770
        obs.append([1.090,'press',1770,426])
        self.assertFalse(verify_feedback(actions,obs,data)['all_pairs_verified'])
    def test_incomplete_checkpoint(self):
        snapshots=sorted((DIR/'checkpoints').glob('1080retryroi-*'))
        self.assertTrue(snapshots)
        for folder in snapshots:
            data=audit('1080retryroi',folder)
            self.assertFalse(data['complete'])
            self.assertGreater(data['capture']['distinct'],0)
    def test_restored_results(self):
        if not (DIR/'ocr-1080retryroi-final.json').is_file():
            self.skipTest('paired retry results are not available')
        report=audit('1080retryroi')
        self.assertTrue(report['complete'])
        self.assertTrue(report['overlap_verified'])
        self.assertTrue(report['clean_input'])
        self.assertEqual(report['feedback']['ordered_pairs'],100)
        for snap in (DIR/'checkpoints').glob('1080retryroi-*'):
            for item in snap.glob('*-intervals.jsonl'):
                self.assertTrue((DIR/item.name).read_bytes().startswith(item.read_bytes()))
    def test_spread_feedback(self):
        if not (DIR/'ocr-1080spreadroi-final.json').is_file():
            self.skipTest('distributed click trial still running')
        result=audit('1080spreadroi')
        self.assertTrue(result['complete'] and result['overlap_verified'] and result['clean_input'])
        feedback=result['feedback']
        self.assertTrue(feedback['all_intervals_covered'])
        self.assertEqual([g['count'] for g in feedback['groups']],[20]*5)
        self.assertGreater(feedback['last_click_s']-feedback['first_click_s'],590)
        self.assertEqual(result['capture']['matched'],result['capture']['distinct'])
        for snap in (DIR/'checkpoints').glob('1080spreadroi-*'):
            for item in snap.glob('*-intervals.jsonl'):
                self.assertTrue((DIR/item.name).read_bytes().startswith(item.read_bytes()))
if __name__=='__main__':unittest.main(verbosity=2)
