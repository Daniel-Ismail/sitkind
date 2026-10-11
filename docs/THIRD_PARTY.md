# Third-party release obligations

This source bundle is an engineering handoff, not a completed third-party legal-notice package.

- **PySide6 / Qt:** LGPLv3/GPLv3/commercial terms depending on components. This app uses Qt Core, Gui and Widgets; no QFluentWidgets or Qt Charts dependency. Review notices, license copies, source/relinking/modified-library requirements and Store distribution constraints. A one-file bundler does not remove LGPL obligations. If the intended proprietary distribution cannot satisfy them, obtain an appropriate Qt commercial license or change the UI stack before release.
- **MediaPipe and its models:** Review the actual code and model licenses/model cards for the versions shipped. Preserve applicable notices. `models.lock.json` records versioned model URLs and SHA-256 hashes; it is not a license grant.
- **OpenCV, NumPy, psutil, qasync, PyWinRT, PyInstaller and their native/transitive dependencies:** Collect the corresponding license texts and notices from the resolved Windows build environment. Review the PyInstaller distribution exception and native redistributables.
- **YOLO11n-pose:** Optional benchmark input only. Review Ultralytics AGPL/Enterprise licensing and your model rights before export, evaluation or distribution. It is not included in the runtime bundle. Do not infer that using ONNX removes model-license obligations.
- **Fonts:** The app requests installed Segoe UI/Segoe UI Variable. No Microsoft font files are redistributed.
- **Reference images:** Used only as supplied design inspiration; not shipped in the application or source ZIP.

Before release, produce a dependency inventory/SBOM, include required license texts in the distributed package, review code-signing key handling, and scan the exact frozen binaries. Current direct version pins are not a blanket security certification.

References:
- https://doc.qt.io/qtforpython-6/licenses.html
- https://github.com/google-ai-edge/mediapipe
- https://docs.ultralytics.com/models/yolo11/
- https://www.ultralytics.com/license
