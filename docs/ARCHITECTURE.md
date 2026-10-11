# Architecture and reasoning

## Runtime ownership

One UI thread owns widgets, settings, persistence and OS consent preflight. The qasync event loop integrates asynchronous WinRT initialization without blocking Qt. No camera opens before explicit user consent.

A capture thread owns the OpenCV/Media Foundation camera object. It requests 640×480 at 15 FPS and continuously replaces a single frame slot. Inference reads the newest frame at 2–5 Hz. This drains the camera without building a stale-frame queue. One inference worker owns the MediaPipe instances and posture engine. The UI polls a single result slot at 5 Hz; notification flags are latched across overwrites. Frames never cross into the UI. The visible preview is only landmarks.

Stop signals are cooperative. Frames are discarded when older than 600 ms; no fresh frames for 5 s ends monitoring. Missing landmarks interrupt the sustained-change timer. No thread is forcibly killed while native inference is running. The driver gets a bounded join; if it hangs, restarting is disabled and the UI asks the user to exit. A driver that indefinitely blocks is a remaining Windows integration risk. A hardened production version should isolate capture in a child process if qualification finds such drivers.

Minimized operation remains an explicit user-started foreground desktop process. It uses no service, boot startup or automatic resume. Lock/logoff/suspend messages stop the stream. Closing stops and releases resources, then exits.

## Model rationale

MediaPipe Tasks gives 33 pose landmarks and video tracking, including the necessary ears, nose, shoulders and hips. Video-mode tracking can avoid re-running pose detection on every frame. Full is a provisional middle-ground choice; the three bundles share an adapter. Heavy is not presumed better just because the skeleton looks smoother. A YOLO11n-pose ONNX comparison adapter uses the common landmark subset and the exact same posture policy.

The app asks for up to two pose detections and rejects multi-person observations rather than silently changing subjects. This is conservative and may cost some tracking performance compared with a single-person configuration. Benchmark the shipped configuration, including this choice. YOLO comparison uses NMS and likewise rejects multiple surviving people. Single-person classification in an ambiguous frame is still a model limitation.

Full vs Heavy must be compared using the same decoded frames, timestamps, resolution, thresholds, smoothing, sustain window and labels. Models get their own baseline through the same calibration procedure. Face inference is disabled for that shared-pose comparison, then enabled for an additional whole-app resource measurement.

## Calibration math

Let the shoulder midpoint be S and the ear midpoint E. Normalize position differences by visible shoulder span w:

- head drop proxy: `(E_y - S_y) / w`
- sideways head shift: `(E_x - S_x) / w`
- shoulder tilt proxy: `(Lshoulder_y - Rshoulder_y) / w`
- yaw proxy: `(nose_x - E_x) / abs(Lear_x - Rear_x)`
- torso sideways shift, only with visible/calibrated hips: `(S_x - H_x) / w`
- apparent size: shoulder span w

These are image-space ratios, not joint angles. Camera aspect/angle changes require recalibration; the ratios do not reconstruct anatomical geometry.

For each feature over 15 s of reliable upright samples:

`mu = median(x)`

`sigma_robust = 1.4826 * median(abs(x - mu))`

`T_initial = max(feature_floor, 3 * sigma_robust)`

During a second 10 s movement phase:

`T = max(T_initial, min(2 * feature_floor, 0.6 * P90(abs(x - mu))))`

Movement samples widen the tolerated range in a bounded way. Very unstable initial head/yaw measurements restart calibration. Visibility gaps reset the current calibration phase. Sparse face/iris samples are optional and need at least five measurements. Normal operation never overwrites the baseline; users deliberately recalibrate.

An EMA with a 0.55 s time constant filters features. A deviation enters the movement state above 1× personal threshold, clears below 0.7×, and produces an adjustment reminder only after the configured sustain window. Missing observations or long timestamp gaps reset the timer. Head turning suppresses apparent head-drop/side/size assessment, since these are confounded; it does not suppress shoulder or torso changes. Head turns themselves are not bad-posture reminders. Sustained downward/sideways head changes can be flagged after the hold time if visibility stays reliable.

Unknown, calibrating and transient movement time are separated from classified time. The displayed percentage is `within_range / (within_range + sustained_change)`, not a validated health score. The donut exposes all three time buckets to prevent hidden confidence inflation.

## Eye and screen estimates

The face task reports eye-corner, lid and iris positions. Iris position within each eye is compared with the user's baseline. It is displayed as an eye-direction proxy, not screen coordinates. Blink/occlusion or missing face results become unavailable. Pose yaw and face-transform orientation features handle head turning. The face model now supplies a canonical-face transformation matrix, from which relative pitch/yaw/roll features are extracted. These are baseline-relative model estimates, not anatomical neck angles or validated six-degree-of-freedom measurements.

User-entered baseline distance D0 and apparent face width W0 give `D ≈ D0 * W0 / W`. This assumes unchanged focal length and comparable orientation. It estimates distance to the camera, not automatically the screen. The UI must not turn it into a precise safety threshold. Gaze and distance estimates are informational; this version does not diagnose eye strain or emit unvalidated eye-fatigue alerts.

The timer supports the requested 20-20-20 reminder pattern and custom minute intervals. A break button starts a countdown, but cannot prove where the user looks. Presence is not proof of sitting or focused work.

## Privacy and security boundary

- Standard-user `asInvoker` executable; no elevation, drivers or system-wide writes.
- Store package declares only `runFullTrust` and `webcam`; no microphone or file-library capabilities.
- Mutable data goes under the per-user LocalAppData directory; packaged file virtualization may further redirect it. Installation files are treated as immutable.
- Camera frames and landmarks are transient. Aggregates contain date and seconds in each state, with a 90-day retention boundary and delete control.
- No application network code. Developer-only downloads are separate from the shipped entry point.
- Native handles/models are explicitly closed. Managed Python ownership reduces accidental pointer handling, but does not eliminate native dependency vulnerabilities or guarantee secure erasure.
- Full-trust MSIX is not AppContainer. Capability omission is not network enforcement for a medium-integrity process.

Strict AppContainer isolation requires a separate compatibility effort. A suitable follow-on architecture is a native Windows capture/inference component using AppContainer-compatible APIs, a Windows UI host configured explicitly with appContainer trust, and a local-state-only persistence layer. Native dependencies, DLL loading, camera access, threading and notifications must be proven inside that container. This bundle does not pretend that untested manifest changes deliver that isolation.

## Current verification scope

Deterministic tests cover known algorithmic failure modes; they do not establish real-camera detection accuracy. The UI was rendered offscreen in Linux. Windows SDK tools, Windows native permission flows, WACK, signing, webcam hardware, GPU tracing and same-movement recordings were unavailable in the authoring environment. Those are explicit release gates, not inferred passes.

Primary references:

- https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python
- https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker
- https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/app-capability-declarations
- https://learn.microsoft.com/en-us/windows/msix/msix-container
- https://learn.microsoft.com/en-us/uwp/api/windows.media.capture.mediacapture
- https://pyinstaller.org/en/stable/operating-mode.html

## Detection refinements in this revision

The optional face pass now enables facial transformation matrices. Relative pitch and roll join the sustained-deviation policy; yaw suppresses features that become unreliable during head turning. A brief tilt is still tolerated, and no advanced feature bypasses confidence, baseline, hold-time or cooldown rules. Face-derived values are cached for at most 1.25 seconds, then become unavailable.

A 320×240 grayscale background-flow check masks the visible person and the region below their shoulders. It uses up to 80 corners, forward/backward optical-flow consistency, at least 20 surviving tracks and 80% translation agreement. Cumulative displacement beyond 12 pixels requests explicit recalibration. It deliberately reports a *suspected camera-view change*. Low-texture backgrounds, large rotations/zooms, moving backgrounds and incomplete foreground masks remain failure modes. No background evidence means no camera-motion inference. The small grayscale reference lives only in RAM and is released/reset with the session.

These refinements passed deterministic synthetic tests. They are engineering safeguards, not a demonstrated accuracy improvement on a representative webcam dataset. Re-run Full/Heavy/Lite evaluation with face processing and the guard enabled before choosing a release configuration. Added compute must be included in CPU measurements.
