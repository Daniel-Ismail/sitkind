"""Use the supplied SitKind brand assets for Windows packaging."""
from pathlib import Path
from shutil import copyfile
root = Path(__file__).resolve().parents[1]
source = root / 'assets' / 'branding' / 'windows' / 'msix-assets'
destination = root / 'packaging' / 'Assets'
destination.mkdir(exist_ok=True)
for name in ['StoreLogo', 'Square44x44Logo', 'Square150x150Logo']:
    copyfile(source / f'{name}.scale-100.png', destination / f'{name}.png')
