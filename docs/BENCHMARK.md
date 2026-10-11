# Model comparison protocol

No Full/Heavy/YOLO replay benchmark has been run in this delivery. The supplied unit tests use synthetic landmarks and must not be described as model-accuracy evidence.

## Recording and labels

Use explicitly consented local developer recordings. The shipping app never records them. Record at least three repetitions of each condition using the same clip for all candidates:

1. At least 16 seconds facing the camera comfortably upright, then 11 seconds of small comfortable turns/leans for calibration.
2. Normal keyboard work, short downward looks, head turns, reaching, temporary sideways leans.
3. Deliberate sustained head lowering, sideways leaning and body position changes, held well beyond 12 seconds.
4. Desk-obscured hips, partial face/shoulder occlusion, poor lighting, glasses, leaving/re-entering the frame and a second person entering.
5. Normal work long enough to estimate false reminders per hour; a 30-second clip is insufficient.

Record different subjects and cameras. Keep held-out subjects for evaluation; tuning and evaluating on the same person overstates generality. Two reviewers should independently label events and resolve disagreements. “Poor” is the protocol's predefined sustained-change label, not a medical diagnosis.

Labels JSON is an array of non-overlapping intervals:

```json
[
  {"start":0,"end":16,"label":"baseline"},
  {"start":16,"end":27,"label":"motion"},
  {"start":27,"end":60,"label":"good"},
  {"start":60,"end":65,"label":"transient"},
  {"start":65,"end":80,"label":"good"},
  {"start":80,"end":105,"label":"poor"},
  {"start":105,"end":130,"label":"good"},
  {"start":130,"end":140,"label":"occluded"},
  {"start":140,"end":150,"label":"away"}
]
```

Labels annotate results; they do not tell the engine when to calibrate. It still requires 25 seconds of valid observations. Inspect `calibration_completed` and the timeline; an uncalibrated replay is invalid for model selection.

## Commands

Run candidates separately, in randomized order, on the same Windows PC and power plan. Close unrelated applications and allow thermals to settle. Repeat each run at least three times. Store CPU model, RAM, OS, camera, resolution, power profile, model hashes and dependency lock with results.

```powershell
python tools\prepare_models.py --all
New-Item -ItemType Directory -Force results | Out-Null
python tools\benchmark.py --engine full --video recordings\work.mp4 --labels recordings\labels.json --realtime --out results\full.json
python tools\benchmark.py --engine heavy --video recordings\work.mp4 --labels recordings\labels.json --realtime --out results\heavy.json
python tools\benchmark.py --engine lite --video recordings\work.mp4 --labels recordings\labels.json --realtime --out results\lite.json
```

YOLO is optional developer tooling, not a runtime dependency. Obtain a correctly licensed YOLO11n-pose model from Ultralytics. Export raw ONNX with **batch 1, 640 input, dynamic=False, nms=False**, then place it at `models/yolo11n-pose.onnx`. Do not use a detection-only model or post-NMS output. The decoder validates the expected `[1,56,N]` tensor.

```powershell
python -m pip install onnxruntime==1.20.1
python tools\benchmark.py --engine yolo --model-file models\yolo11n-pose.onnx --video recordings\work.mp4 --labels recordings\labels.json --realtime --out results\yolo.json
```

The YOLO adapter directly uses ONNX Runtime, with CPUExecutionProvider and one inter/intra-op thread. Runtime MediaPipe also explicitly selects CPU. A GPU-use claim still requires OS measurement: GPU driver/camera/UI work is outside model-delegate selection.

## What the tool reports

| Metric | Interpretation |
|---|---|
| Inference median / p95 | Model call latency, excludes decode and pacing |
| Normalized CPU percent | Process CPU seconds / wall seconds / logical CPU count × 100, comparable to total-capacity Task Manager convention |
| Effective FPS | Completed inference frames divided by elapsed wall time |
| Peak sampled RSS | Whole-process resident memory sampled during replay |
| Tracking dropout fraction | Unusable required landmarks in visible, labelled periods |
| Missed poor events | No sustained-adjust state inside an annotated event |
| Detection delay | First sustained-adjust time minus event onset |
| False reminders | Notification timestamps outside labelled poor events |
| False reminders / replay hour | False reminders divided by total clip duration |
| Stable feature frame delta | A stability indicator on labelled normal-work segments; never sufficient alone |

The tool emits a timeline for review. Notification recall is not confused with detection recall: cooldown deliberately suppresses repeated reminders while the state may still detect an event. Check short ambiguous events manually. Unlabelled periods should not be left in evaluation clips, because reminders there cannot be reliably scored.

Paced replay includes decode, inference, policy, pacing and measurement overhead but excludes the GUI and actual webcam driver. It is **not a full-app background CPU measurement**. Unpaced mode is throughput testing and must not be used to claim a background utilization budget. RSS is sampled, not an OS high-water guarantee.

## Selection and release targets

Start with these explicit engineering acceptance targets; refine against users and labelled data before release:

- At least 95% detection of protocol-defined sustained changes with reliable visibility.
- At most 1 false reminder per hour of held-out normal work.
- Detection delay consistent with the sustain window; no unexplained extra lag above 3 seconds after that window.
- Unknown/occluded periods do not generate posture reminders.
- Ten minutes of warmed-up **whole-app** operation: target average normalized CPU ≤5%, p95 ≤8%, no growing memory trend, and no continuously queued frames. Declare CPU model and power plan.
- Compare median and variability across repeated runs and users. Measure visible and minimized UI separately, face estimates on/off, and actual camera stream rate.

Use Windows Performance Recorder / Analyzer and GPUView (or equivalent OS counters) for CPU-thread, GPU-engine, camera and graphics contributions. Attach traces and a table of measured values. Do not enter invented zeros for GPU utilization.

Select the cheapest model that satisfies event-detection and false-reminder gates. Keep Full only if its accuracy gain over Lite matters. Choose Heavy only if it demonstrably improves event outcomes enough to justify measured cost. Consider YOLO only after equivalent event evaluation and license clearance. The current project defaults to Full pending those results.

## Evaluate the advanced pipeline too

After the shared-pose comparison, repeat MediaPipe runs with `--advanced` to enable face orientation and the scene-change guard:

```powershell
python tools\benchmark.py --engine full --advanced --video recordings\work.mp4 --labels recordings\labels.json --realtime --out results\full-advanced.json
```

In this mode the reported inference timing also includes the scene guard. A suspected camera-view shift intentionally moves the engine into a recalibration-required state; inspect the timeline and use a separate calibrated clip for each camera setup. The replay harness does not simulate clicking Recalibrate mid-clip. YOLO comparison remains on the shared pose-only policy, so do not conflate those results with the advanced MediaPipe configuration.
