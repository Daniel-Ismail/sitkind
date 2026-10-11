import os
# Set before loading native math libraries. MediaPipe thread pools still require measurement.
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('MKL_NUM_THREADS','1')
import sys,asyncio
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
from qasync import QEventLoop
from sitkind.ui import Window

def main():
    app=QApplication(sys.argv); app.setApplicationName('SitKind'); app.setFont(QFont('Segoe UI',10))
    loop=QEventLoop(app); asyncio.set_event_loop(loop)
    window=Window(preview='--preview' in sys.argv); window.show()
    app.aboutToQuit.connect(loop.stop)
    with loop: loop.run_forever()

if __name__=='__main__':
    if '--self-test' in sys.argv:
        import argparse
        from sitkind.selftest import run
        parser=argparse.ArgumentParser(); parser.add_argument('--self-test',action='store_true'); parser.add_argument('--report',required=True)
        args=parser.parse_args(); raise SystemExit(run(args.report))
    main()
