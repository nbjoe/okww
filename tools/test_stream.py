import json
import unittest

import numpy as np

from stream_geometry import View
from stream_probe import decode
from stream_check import check
from game_check import observation,phases
from viewer_device import window_config
from passive_view import seconds_to_stop
from unittest.mock import patch


class StreamTests(unittest.TestCase):
    def test_private_profile(self):
        with self.assertRaises(ValueError):window_config('Other - Moonlight')
        cfg=window_config('OKWW-TEST - Moonlight')
        self.assertFalse(cfg['start_exe'])
        self.assertEqual(cfg['hwnd_class'],'SDL_app')
        self.assertEqual(cfg['capture_method'],['BitBlt_RenderFull'])

    def test_cutoff(self):
        with patch('passive_view.time.time',return_value=500):
            self.assertEqual(seconds_to_stop(550),50)
            for value in (495,500,22101):
                with self.assertRaises(ValueError):seconds_to_stop(value)

    def test_native_measurements(self):
        row=dict(at=100,seconds=1,frames=1,changes=0,hits=1,reads=1,labels=6,
                 perfect=1,connect=1,invalid=0,finished=False,capture_ms=[1],match_ms=[2],ocr_ms=[3])
        last=dict(row,at=160,seconds=61,frames=118,changes=117,hits=117,reads=3,labels=17,
                  perfect=2,connect=3,finished=True)
        watch=[dict(at=n,chars=0) for n in range(98,163,2)]
        total=observation([row,last],160,watch)
        self.assertEqual(total['label_pct'],94.444)
        for key,val in [('hits',119),('labels',18),('finished',False),('changes',118),('at',150)]:
            with self.assertRaises(ValueError):
                observation([row,dict(last,**{key:val})],160,watch)

    def test_foreground_contrast(self):
        steps=[dict(local=[x,613],hover=[x,613]) for x in (1470,1538)]
        probe=steps+[dict(switch_to_card=True),dict(card=True)]+steps
        points=[dict(phase='game',pos=[0,0])]+[dict(phase='card',pos=[x,908]) for x in (2036,2136)]
        result=phases(probe,points)
        self.assertFalse(result['game']['matched'])
        self.assertTrue(result['card']['matched'])
        with self.assertRaises(ValueError):phases(probe,points[:-1])

    def test_card(self):
        buf=np.zeros((1080,1920,3),dtype='uint8')
        for i in range(16):
            x=round(960+1728*(.1225+i*.05-.5))
            buf[443 if (42*256+22)&(1<<i) else 529,x,0]=255
        self.assertEqual(decode(buf,42),(1728,22))
        self.assertIsNone(decode(buf,43))
        buf[443:530,:,0]=255
        self.assertIsNone(decode(buf,42))

    def test_crop(self):
        view=View((2560,1600),(1920,1080),(320,224,2240,1304))
        self.assertEqual(view.bounds,(312,151,1608,880))
        self.assertEqual(view.crop(np.empty((1080,1920,3))).shape,(729,1296,3))
        self.assertEqual(view.to_stream(960,540),(960,515))
        self.assertEqual(view.to_stream(1919,1079),(1607,879))
        with self.assertRaises(ValueError):view.to_stream(1920,1080)
        with self.assertRaises(ValueError):view.crop(np.empty((540,960)))
        with self.assertRaises(ValueError):View((800,600),(1280,720),(-1,0,799,600))

    def test_letterbox(self):
        view=View((1920,1080),(1920,1200),(0,0,1920,1080))
        self.assertEqual(view.bounds,(0,60,1920,1140))

    def test_cleanup_must_not_pass_as_native_release(self):
        rows=[dict(kind='ready')]
        for i,k in enumerate(['g','left','left','g']):
            rows.append(dict(kind='event',count=i+1,key=k,down=i<2,repeat=False,t=i*.05))
        rows.append(dict(kind='end',held=[],count=4))
        probe='\n'.join(json.dumps(dict(ack=i,width=1728)) for i in (0,2))+'\ndisconnect 77'
        clean=dict(held=[])
        self.assertEqual(check(rows,probe,clean,clean,'drop')['events'],4)
        with self.assertRaises(ValueError):
            check(rows,probe,dict(held=[1]),clean,'drop')
        with self.assertRaises(ValueError):
            check(rows,probe+'Traceback',clean,clean,'drop')
        with self.assertRaises(ValueError):
            check(rows[:-1],probe,clean,clean,'drop')
