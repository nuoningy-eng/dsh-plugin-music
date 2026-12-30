"""Smoke-test imports without launching a player, accessing user sessions or the network."""
import tempfile, os, sys
from pathlib import Path
from importlib.metadata import version
with tempfile.TemporaryDirectory() as isolated:
    os.environ["DSH_MUSIC_DATA"]=isolated
    os.environ["DSH_MUSIC_PROFILE"]=isolated
    os.environ['QT_QPA_PLATFORM']='offscreen'
    import engine
    from PyQt6 import QtWebEngineWidgets
    from feeluown.entry_points.run_app import start_app
    from feeluown.mpv import MPV
    from fuo_qqmusic.provider_ui import ProviderUI
    from account_adapter import install
    install()
    m=MPV(config=False,ao='null',vo='null')
    try:
        print(sys.version.split()[0],m.mpv_version)
        if not engine.diskbuffer.configure(m,Path(isolated)/'audio'):
            raise RuntimeError('This build of libmpv does not support the required disk buffer API')
    finally:m.terminate()
    for pkg in ('feeluown','fuo-qqmusic','PyQt6','PyQt6-WebEngine'):
        print(pkg,version(pkg))
