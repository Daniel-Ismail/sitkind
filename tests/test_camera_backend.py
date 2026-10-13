import asyncio
import threading
import unittest
from unittest.mock import Mock, patch
from sitkind.camera_backend import open_camera
from sitkind import permissions

class CameraBackendTests(unittest.TestCase):
    def api(self, cameras):
        api=Mock(CAP_MSMF=1,CAP_DSHOW=2,CAP_ANY=0)
        api.VideoCapture.side_effect=cameras
        return api

    def test_fallback_releases_failed_handle(self):
        failed=Mock(); failed.isOpened.return_value=False
        working=Mock(); working.isOpened.return_value=True
        frame=Mock(size=100); working.read.return_value=(True,frame)
        api=self.api([failed,working])
        cap,image=open_camera(api,2,threading.Event())
        self.assertIs(cap,working); self.assertIs(image,frame)
        failed.release.assert_called_once(); working.release.assert_not_called()
        self.assertEqual(api.VideoCapture.call_args_list[1].args,(2,2))

    def test_both_backends_fail(self):
        cameras=[Mock(),Mock()]
        for cap in cameras: cap.isOpened.return_value=False
        with self.assertRaisesRegex(RuntimeError,'desktop-app access'):
            open_camera(self.api(cameras),0,threading.Event())
        for cap in cameras: cap.release.assert_called_once()

    def test_cancel_does_not_open_device(self):
        stop=threading.Event();stop.set();api=self.api([])
        self.assertEqual(open_camera(api,0,stop),(None,None))
        api.VideoCapture.assert_not_called()

    def test_exception_releases_before_fallback(self):
        broken=Mock();broken.isOpened.side_effect=RuntimeError('driver error')
        working=Mock();working.read.return_value=(True,Mock(size=1))
        cap,_=open_camera(self.api([broken,working]),0,threading.Event())
        self.assertIs(cap,working);broken.release.assert_called_once()

    def test_portable_does_not_initialize_winrt(self):
        with patch.object(permissions.sys,'platform','win32'), patch.object(permissions,'is_packaged',return_value=False):
            asyncio.run(permissions.request_camera())

if __name__=='__main__': unittest.main()
