# Windows builds, signing and Store submission

## 1. Reproducible build environment

Build on Windows x64 with Python 3.11 x64, the Windows SDK (MakeAppx, SignTool and WACK), and a clean virtual environment. PyInstaller does not cross-compile Windows executables from Linux. This project has not yet been built on Windows.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python tools\prepare_models.py --all
python -m pytest -q
python -m pip freeze > requirements-windows-resolved.txt
```

Review the resolved versions, dependency security advisories and model checksums. The supplied direct pins are an explicit starting configuration, not a claim that every transitive/native dependency has been qualified. Keep a reviewed lock and a build artifact inventory for each release. The downloadable source omits binaries/models, which are fetched only at build preparation.

## 2. Portable build

```powershell
.\packaging\build.ps1 -Mode Portable
.\dist\portable\SitKind.exe
```

The build script invokes PyInstaller with `--onefile --windowed --noupx`, collects MediaPipe model/task support and WinRT modules, embeds model assets, and uses `asInvoker` plus PerMonitorV2 awareness in the PE manifest.

End users do not install Python or request administrator rights. The EXE extracts its native components to the standard per-user temporary directory and saves only aggregate history under per-user LocalAppData. Do not set a shared writable extraction directory or elevate this EXE. A runtime VC dependency missed by the freezer would violate the no-runtime-install requirement; verify on a clean VM with neither Python nor development runtimes installed before shipping.

Sign production portable releases using your organization's code-signing service or certificate. With an existing suitable certificate/private key in CurrentUser\My:

```powershell
SignTool.exe sign /fd SHA256 /sha1 YOUR_CERTIFICATE_THUMBPRINT /s My `
  /tr YOUR_CA_RFC3161_TIMESTAMP_URL /td SHA256 dist\portable\SitKind.exe
SignTool.exe verify /pa /v dist\portable\SitKind.exe
```

The timestamp URL and thumbprint must come from your actual signing provider. Do not store PFX files/passwords in the repository. Signing does not automatically eliminate SmartScreen reputation warnings.

## 3. Store package build

Reserve the app in Partner Center and copy the package name and publisher identity exactly. The manifest template deliberately contains placeholders that the packaging script replaces.

```powershell
.\packaging\build.ps1 -Mode Store
.\packaging\package.ps1 `
  -IdentityName 'YourActualPackageName' `
  -Publisher 'CN=YourActualPartnerCenterPublisherId' `
  -PublisherDisplayName 'Your Company' `
  -Version '0.1.0.0'
```

Result: `dist\SitKind.msix`. The x64 one-directory application sits at `SitKind\SitKind.exe` inside MSIX. Assets are generated at the exact sizes declared. No online bootstrapper or self-updater is packaged. Increment the four-part package version for subsequent submissions according to Partner Center requirements. This bundle is x64 only; ARM64 requires a separate qualified runtime/dependency build.

Capabilities:

```xml
<Capabilities>
  <rescap:Capability Name="runFullTrust" />
  <DeviceCapability Name="webcam" />
</Capabilities>
```

`rescap` is `http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities`. The entry point is `Windows.FullTrustApplication`.

The package declares webcam for visibility and privacy management. It never requests a microphone. The MSIX camera preflight uses video-only `MediaCapture.InitializeAsync` after user consent. The portable EXE does not perform that separate preflight; it opens the selected camera directly under Windows privacy enforcement, trying Media Foundation then DirectShow for driver compatibility. Windows may not show a new system dialog when access is already granted; desktop privacy behavior varies by OS build. Test both allow and deny paths in the packaged and portable variants.

No generic “background execution” permission exists for this desktop behavior. Monitoring continues while the user-started process is minimized. `backgroundMediaRecording` relates to different media/background scenarios and is not added speculatively. No background-task extension is registered. App close ends monitoring; the tray does not secretly retain a closed session.

**This is medium-integrity/full-trust MSIX, not AppContainer.** `runFullTrust` requires the corresponding Store justification. State that it supports the Qt desktop UI, local camera/inference processing and tray lifecycle, with no elevation or service. Omitting internet capabilities does not firewall a full-trust application.

## 4. Local signing and installation for a test VM

An MSIX must be signed and trusted to install normally. The certificate Subject must match the manifest Publisher exactly. For a development-only package with `Publisher='CN=SitKind Development'`, create a test certificate:

```powershell
$devCert = New-SelfSignedCertificate `
  -Type Custom -Subject 'CN=SitKind Development' `
  -KeyUsage DigitalSignature -FriendlyName 'SitKind test signing' `
  -CertStoreLocation 'Cert:\CurrentUser\My' `
  -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3','2.5.29.19={text}')

.\packaging\package.ps1 -IdentityName 'SitKind.Development' `
  -Publisher 'CN=SitKind Development' `
  -PublisherDisplayName 'SitKind Development'

SignTool.exe sign /fd SHA256 /sha1 $devCert.Thumbprint /s My dist\SitKind.msix
Export-Certificate -Cert $devCert -FilePath dist\SitKind-dev.cer
```

On the isolated test machine, import the public certificate into the machine's TrustedPeople store. This developer trust setup requires an elevated shell; **it is not an end-user portable installation step**:

```powershell
Import-Certificate -FilePath dist\SitKind-dev.cer -CertStoreLocation 'Cert:\LocalMachine\TrustedPeople'
```

Back in a normal user shell:

```powershell
Add-AppxPackage -Path dist\SitKind.msix
SignTool.exe verify /pa /v dist\SitKind.msix
```

Never distribute the development private key. Use a trusted production certificate/service for independent MSIX distribution. Microsoft signs Store-distributed packages; a developer self-signed certificate is not the trust mechanism for Store customers. Rebuild with the actual Partner Center identity for submission.

## 5. WACK and device verification

Use the current Windows SDK's applicable **Desktop Bridge** test workflow. From an elevated developer test shell in an active user session:

```powershell
$kit = "${env:ProgramFiles(x86)}\Windows Kits\10\App Certification Kit\appcert.exe"
$package = (Resolve-Path dist\SitKind.msix).Path
$report = Join-Path (Get-Location) 'dist\wack-report.xml'
& $kit reset
& $kit test -appxpackagepath $package -reportoutputpath $report
```

Alternatively use Windows App Cert Kit's interactive UI and select the installed package. Review all applicable results. Native DLL security, unsupported APIs, launch/exit behavior, package resources and runtime errors may require changes; none are waived merely because Python or Qt is used. A successful MakeAppx run checks packaging, not WACK or Store policy acceptance.

Windows release checklist:

- [ ] Standard-user portable launch on a clean machine with no Python/dev runtime; no elevation prompt.
- [ ] Packaged launch, update and uninstall; no writes into the installed package.
- [ ] Fresh permission request, previous allow, deny, revocation while running, policy denial and camera absent/busy.
- [ ] USB unplug, camera-driver failure, rapid start/stop, alternate camera index and virtual-camera behavior.
- [ ] Minimize/restore, lock/logoff/suspend/resume and exit release the camera as described.
- [ ] Native session notification registration verified on 64-bit Windows.
- [ ] Capture request/actual rate measured; latest-frame latency bounded on target webcams.
- [ ] 100/125/150/200% DPI, keyboard navigation, screen reader labels and high-contrast accessibility review.
- [ ] System-tray notifications and chime behavior under Windows Focus Assist; do not depend on notification delivery for safety.
- [ ] Whole-app CPU/RAM/GPU measurements on low-end and representative hardware.
- [ ] Held-out annotated replay benchmark, including false reminders and missed changes.
- [ ] Network trace confirms no application-initiated external requests during runtime.
- [ ] Filesystem trace confirms no frames/landmarks written and history delete/retention works.
- [ ] Dependency/model licenses, notices and security review; no developer certificates or recordings in package.
- [ ] Applicable WACK tests pass; save XML/HTML reports with release artifacts.

## 6. Partner Center submission

1. Reserve the app and use its precise package identity/publisher in the package.
2. Create a submission and upload the release MSIX.
3. Supply accurate descriptions, screenshots of the real UI, age rating and support/contact details.
4. Publish a privacy policy explaining local webcam processing, no frame upload/recording, aggregate local history, retention/deletion and how to stop/revoke camera use.
5. Explain `runFullTrust` and webcam use in capability/reviewer notes. Describe explicit opt-in, minimized behavior and lock/suspend stopping.
6. Supply reviewer instructions: start a session, accept camera access, complete upright/movement calibration, change posture for longer than the hold time, and stop the session.
7. Include WACK results where requested, then submit for Microsoft certification. Resolve certification feedback before claiming Store compliance.

The privacy-policy URL is Store metadata. The app does not need a network connection to operate.

References:

- https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/app-capability-declarations
- https://learn.microsoft.com/en-us/windows/msix/package/signing-package-overview
- https://learn.microsoft.com/en-us/windows/uwp/debug-test-perf/windows-app-certification-kit
- https://pyinstaller.org/en/stable/operating-mode.html

## Optional automated Windows build

The included `.github/workflows/windows-build.yml` runs on a Windows GitHub Actions runner after the contents of this project are placed at a repository root. It installs dependencies, runs policy tests, downloads/validates models, creates both build variants, runs a **frozen portable EXE smoke test**, and uploads the unsigned EXE plus unsigned development MSIX. It does not publish to the Store or use signing secrets.

The smoke-test command is also available locally:

```powershell
python main.py --self-test --report source-smoke.json
Start-Process -Wait -FilePath dist\portable\SitKind.exe `
  -ArgumentList '--self-test --report portable-smoke.json'
Get-Content portable-smoke.json
```

This checks native dependency import/model initialization and synthetic blank-frame inference without opening a camera. A successful CI build does not validate webcam permissions, camera drivers, AppContainer isolation, real posture accuracy, CPU targets or WACK. This workflow has been supplied but has **not been executed** in the authoring environment. The generated MSIX requires signing/trust before ordinary test installation.
