"""Runs on the Qt/qasync GUI thread after explicit, per-session user consent."""
import sys
import ctypes

def is_packaged():
    """Package identity distinguishes MSIX from the portable desktop build."""
    length = ctypes.c_uint32(0)
    code = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
    if code == 15700:  # APPMODEL_ERROR_NO_PACKAGE
        return False
    if code in (0, 122):  # success / buffer required
        return True
    raise RuntimeError(f"Could not determine Windows package identity ({code}).")


async def request_camera():
    if sys.platform != 'win32':
        raise RuntimeError('Live monitoring is supported on Windows. UI preview works on other systems.')
    # Desktop capture itself is subject to Windows camera privacy controls.
    # Do not open an unrelated WinRT camera first for the portable EXE.
    if not is_packaged():
        return
    from winrt.windows.media.capture import MediaCapture, MediaCaptureInitializationSettings, StreamingCaptureMode
    capture = MediaCapture()
    try:
        config = MediaCaptureInitializationSettings()
        config.streaming_capture_mode = StreamingCaptureMode.VIDEO  # Never request microphone
        await capture.initialize_async(config)
    except Exception as exc:
        raise RuntimeError('Windows could not grant camera access. Check Settings > Privacy & security > Camera, '
                           'enable camera/desktop-app access, and close other camera apps. '
                           f'No device, a busy device, or a policy restriction can also cause this. Details: {exc}') from exc
    finally:
        capture.close()
