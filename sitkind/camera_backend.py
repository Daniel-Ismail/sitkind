"""Try supported Windows camera backends, releasing each failed handle."""
import time


def open_camera(cv2, index, stop_event, windows=True):
    backends = [('Media Foundation', cv2.CAP_MSMF), ('DirectShow', cv2.CAP_DSHOW)] if windows else [('Default', cv2.CAP_ANY)]
    failures = []
    for name, backend in backends:
        if stop_event.is_set():
            return None, None
        cap = None
        keep = False
        try:
            cap = cv2.VideoCapture(index, backend)
            if not cap.isOpened():
                failures.append(f'{name}: could not open camera {index}')
                continue
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 15)
            deadline = time.monotonic() + 3
            while not stop_event.is_set() and time.monotonic() < deadline:
                ok, frame = cap.read()
                if ok and frame is not None and frame.size:
                    keep = True
                    return cap, frame
                stop_event.wait(.05)
            failures.append(f'{name}: opened but returned no frames')
        except Exception as exc:
            failures.append(f'{name}: {exc}')
        finally:
            if cap is not None and not keep:
                cap.release()
    if stop_event.is_set():
        return None, None
    raise RuntimeError(
        f'Could not read camera {index}. In Windows Camera settings, enable camera '
        'access and desktop-app access. Close other apps using the webcam, check '
        'its privacy shutter, or select another camera index in Preferences.\n\n'
        + '\n'.join(failures))
