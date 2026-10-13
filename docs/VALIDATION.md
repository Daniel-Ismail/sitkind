# Validation record

Validation performed in the authoring Linux environment on 2026-10-11:

| Check | Result |
|---|---|
| Python syntax compilation of all source files | Pass |
| Deterministic calibration/posture/focus/storage tests | 22 passed |
| Actual PySide6 light and dark dashboard rendering | Pass, screenshots inspected; brand clipping corrected |
| MediaPipe Full pose model initialization | Pass |
| Optional MediaPipe face model initialization | Pass |
| Blank RGB frame through Full pose inference | Pass: no person / no invented landmarks |
| Model bundle download and SHA-256 recording | Full and face downloaded and hashed |
| Corrupt/invalid local history handling | Pass |
| Face-transform head-orientation math and sustained/brief tilt policy | Pass on synthetic inputs |
| Background camera-shift and jitter guard | Pass on synthetic scenes |
| Windows dependency install/build | Not run; automated build workflow supplied |
| Windows video-only MediaCapture consent | Not run |
| Real webcam tracking or posture accuracy | Not run |
| Same-movement Full/Heavy/Lite/YOLO evaluation | Not run; harness supplied |
| Whole-app CPU, GPU, memory and power measurements on Windows | Not run |
| Single-file portable EXE | Build script supplied; binary not built |
| MSIX, signing, installation and WACK | Scripts/instructions supplied; not run |
| Strict AppContainer isolation | Not implemented; supplied Store architecture is full-trust desktop |

The blank-frame inference check is a smoke test, not a performance benchmark. No timing from the Linux environment is used to claim the requested Windows CPU target.

The screenshots contain visibly labelled illustrative data, not recorded personal history or measured performance. They render the actual Qt UI, not a separate web mockup.

Native camera driver cancellation, permission behavior across Windows builds, alternate camera-index selection, high DPI/accessibility and notification delivery remain qualification items. See WINDOWS_RELEASE.md.

## Compact dashboard and portable camera update

Five mocked camera tests passed: backend fallback, release after failure, total failure diagnostics, cancellation before opening, and portable startup without WinRT initialization. Dashboard rendered on Linux at 920 × 640 and 1060 × 740; no scrolling container. These checks do not validate physical Windows webcam access. Rebuild the EXE and test on the affected computer.
