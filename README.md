# SitKind

A local Windows posture-awareness application, with a real Qt desktop dashboard, MediaPipe inference, personal calibration, and separate portable and Microsoft Store packaging paths.

**Delivery status: engineering prototype, not a certified or clinically validated release.** Core tests and offscreen UI rendering were run in Linux. Windows camera consent, device lifecycle, frozen executables, MSIX installation, WACK, model accuracy and target-device CPU/GPU performance still need Windows validation. No Windows executable or measured model-comparison results are supplied. A Windows runner is still required; the supplied GitHub Actions workflow can build the EXE in a dedicated repository.

## Included

- PySide6 desktop UI with light/dark themes, Segoe UI preference, daily bars, session donut, landmark-only preview and tray controls. Reference images informed the spacing, purple accent, cards and layout; their artwork is not redistributed.
- MediaPipe Tasks Pose Lite/Full/Heavy adapters; Full is the provisional default. Optional face/iris processing runs approximately once per second.
- In-memory webcam capture with a capacity-one frame slot, independent inference thread, capacity-one result slot and adaptive 2–5 Hz inference scheduling.
- Head pitch/yaw/roll features from the face model and a background optical-flow guard that requests recalibration after a suspected camera-view shift.
- Fifteen seconds of upright baseline plus ten seconds of comfortable movement calibration; robust median/MAD thresholds, bounded personal movement allowances, time-based smoothing, persistence and hysteresis.
- Explicit upper-body-only assessment if hips are missing or were not calibrated. Low-confidence, missing, out-of-frame or multiple-person results become unassessed.
- Brief movement suppression; 12-second default sustain window and 120-second reminder cooldown. Head-turn-confounded features are excluded while shoulders/torso can still be assessed.
- Head direction and iris-position **proxies**, plus user-calibrated camera distance estimates. These do not diagnose eye strain or measure precise screen gaze.
- Configurable focus intervals with a manual 20-second break timer; unknown observations are not scored as good posture.
- Local daily time totals, 90-day retention and Clear History. No video, images or landmarks are written to disk by the app.
- Same-video benchmark tool, YOLO11n-pose ONNX comparison adapter, portable build script, MSIX manifest, asset generator, signing and Store instructions.
- Windows CI workflow with source and frozen-EXE dependency/model smoke tests; supplied but not run here.

## Important deployment distinction

The Store package is a **packaged full-trust desktop application** (`runFullTrust` + `webcam`), not an AppContainer application. This is a supported Microsoft Store architecture; MSIX is not itself proof of strict sandbox isolation. The portable executable also runs with the ordinary user's permissions.

If “sandboxing” means mandatory kernel-enforced AppContainer isolation and an enforced network prohibition, this version does **not** meet that stricter requirement. A separately qualified AppContainer host and compatible capture/inference dependencies are needed. Do not simply change the manifest trust level and assume Python, Qt and native inference DLLs still work. See `docs/ARCHITECTURE.md` for the tradeoff and release gates.

There is no invented generic `backgroundExecution` capability. The user-started desktop process continues while minimized, has a tray presence, and exits when closed. It does not install a service or restart itself. Lock/suspend stops monitoring; the user must start again. This does not require UWP background-task registration or the `backgroundMediaRecording` capability.

## Run from source on Windows

Use Windows 10 build 19041 or newer / Windows 11, CPython **3.11 x64**, and a webcam. The developer needs Python; end users of the packaged application do not.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python tools\prepare_models.py --all
python -m pytest -q
python main.py
```

Model download is a **developer-only** step from Google's versioned model endpoints. Downloads and hashes are recorded in `models/models.lock.json`. Commit/review that lock for release; existing locked models must match. Runtime inference never downloads a model. Models are not included in the source ZIP; they become embedded in the built portable EXE and are shipped inside the MSIX.

Select the camera index before starting. Measure eye-to-camera distance and enter it before calibration. Camera and screen must be approximately co-located for this to approximate screen distance. Sit comfortably upright facing the camera, then follow the movement prompt. Do not calibrate while deliberately slouching. Recalibrate after moving the camera, changing seating position, or changing camera zoom.

The app asks for consent each session. The portable EXE opens the selected camera directly through OpenCV, subject to Windows desktop camera privacy settings. Only the MSIX variant uses a video-only Windows `MediaCapture` preflight. Capture tries Media Foundation, then DirectShow if opening or initial frame acquisition fails. OS consent prompt behavior depends on Windows version, packaging and existing grants; an unpackaged desktop app cannot guarantee a per-app UWP-style dialog. The privacy-settings button opens the Windows camera settings page. Permission denial, missing models, missing/busy cameras, disconnection and loss of frames are surfaced rather than bypassed.

For a guided local build, double-click **`Build-EXE.cmd`** on a Windows build PC with Python 3.11 x64 installed. It installs build dependencies, downloads models, runs tests, creates the EXE and checks frozen model loading. The end user only needs the resulting EXE. This script has not been executed on Windows here.

`python main.py --preview` opens the real UI without webcam access. `python tools/ui_preview.py` renders labelled design screenshots with illustrative data. Those images are not performance evidence.

## Build the portable executable

From the activated environment on Windows:

```powershell
.\packaging\build.ps1 -Mode Portable
```

Output: `dist\portable\SitKind.exe`. Double-click as a standard user. Python, Qt, MediaPipe, native DLLs and model assets are bundled. No administrator installer, runtime package manager, updater or cloud account is required.

PyInstaller one-file executables extract bundled libraries to a per-user temporary directory when opened. “One file” does not mean zero temporary disk use, zero startup delay or a tiny binary. Runtime/model size is substantial even though inference is duty-cycled. An abnormal termination can leave extraction files. Never request elevation for this executable. Production Authenticode signing is recommended; unsigned downloads may trigger SmartScreen.

## Build and publish MSIX

Use the **onedir** build inside MSIX, avoiding self-extraction from an installed immutable package:

```powershell
.\packaging\build.ps1 -Mode Store
.\packaging\package.ps1 `
  -IdentityName 'YOUR.PARTNERCENTER.IDENTITY' `
  -Publisher 'CN=YOUR-PARTNERCENTER-PUBLISHER-ID' `
  -PublisherDisplayName 'Your company' `
  -Version '0.1.0.0'
```

Run packaging in a Windows SDK developer shell where `MakeAppx.exe` is available. Use the **exact** identity and publisher values from Partner Center. Output: `dist\SitKind.msix`.

See **`docs/WINDOWS_RELEASE.md`** for the complete certificate, test installation, WACK and Store submission procedure. A valid schema/build is not certification. The app and all bundled native binaries must pass the applicable Desktop Bridge tests before release.

## Model decision

| Candidate | Engineering rationale | Measured result here |
|---|---|---|
| MediaPipe Lite | Lowest-compute candidate; test whether occlusion and head changes suffer | Not measured |
| MediaPipe Full | Provisional balance; relevant ears, shoulders and hips; temporal tracking | Not measured |
| MediaPipe Heavy | Challenger for better detection, only worth the compute if event accuracy improves | Not measured |
| YOLO11n-pose ONNX CPU | Lightweight alternative, 17-keypoint overlap supports shared posture policy; separate license review | Not measured |

Full is selected as the initial engineering default, **not as a demonstrated benchmark winner**. Published model timings on unrelated hardware cannot establish an under-8% background footprint on a user's PC. The benchmark measures the same movements for every candidate, and the acceptance decision prioritizes missed sustained changes and false reminders over a smooth skeleton. See `docs/BENCHMARK.md`.

## Source map

| File | Responsibility |
|---|---|
| `main.py` | Qt/qasync GUI event loop |
| `sitkind/permissions.py` | Video-only Windows camera consent preflight |
| `sitkind/capture.py` | Bounded capture/inference workers and CPU telemetry |
| `sitkind/vision.py` | Pose/face model loading and landmark extraction |
| `sitkind/core.py` | Features, calibration, persistence, cooldowns and focus timer |
| `sitkind/ui.py` | Dashboard, chart painting, session controls, alerts and lock/suspend handling |
| `sitkind/storage.py` | Daily aggregates only |
| `tools/benchmark.py` | Same-replay evaluation, including raw YOLO ONNX adapter |
| `packaging/` | Portable build, Store build, manifests and MSIX assembly |
| `tests/` | Deterministic behavior tests |

## Limits and next qualification steps

A frontal RGB webcam cannot establish spinal alignment, lumbar loading or reliable forward-head depth. Distance depends on camera position, zoom and head rotation; iris location is not a calibrated gaze point. Hips visible to a model do not prove the user is sitting. Focus duration is an observed-presence timer, not a validated sitting/eye-fatigue measurement. Baseline-relative “within range” is not a clinical good-posture classification.

The CPU budget is a target, not a guarantee. Capture/driver cost, face inference, UI redraws, model threading and CPU generation matter. The app starts at 5 Hz and backs down toward 2 Hz if normalized process CPU exceeds 8%; it cannot force slow hardware to meet the budget. Capture has its own requested 15 Hz, which some cameras ignore.

No cloud client, telemetry, image logging or runtime update checker is implemented. A full-trust process is not network-blocked merely because the manifest omits `internetClient`. Verify the actual release with network tracing. Native memory is disposed promptly but OS paging/crash dumps and allocator copies are not guaranteed securely erased.

PySide6/Qt, MediaPipe, OpenCV and model licensing must be reviewed and notices distributed. YOLO is benchmark-only and not bundled. See `docs/THIRD_PARTY.md`.
