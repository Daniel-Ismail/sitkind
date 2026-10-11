"""Runs on the Qt/qasync GUI thread after explicit, per-session user consent."""
import sys

async def request_camera():
    if sys.platform != 'win32':
        raise RuntimeError('Live monitoring is supported on Windows. UI preview works on other systems.')
    from winrt.windows.media.capture import MediaCapture, MediaCaptureInitializationSettings, StreamingCaptureMode
    capture = MediaCapture()
    try:
        config = MediaCaptureInitializationSettings()
        config.streaming_capture_mode = StreamingCaptureMode.VIDEO  # Never request microphone
        await capture.initialize_async(config)
    except Exception as exc:
        raise RuntimeError('Windows could not grant camera access. Check Settings > Privacy & security > Camera, '
                           'enable camera/desktop-app access, and close other camera apps. '
                           'No device, a busy device, or a policy restriction can also cause this.') from exc
    finally:
        capture.close()
