"""Temporary demuxer packets, for the open stream only. No separate downloader."""
import os
import shutil
from pathlib import Path
from trackcache import ROOT

AUDIO = ROOT / 'audio'

def configure(mpv, root=AUDIO):
    try:
        if root.resolve() != root or any(p.is_symlink() or getattr(p,'is_junction',lambda:False)()
                                         for p in (root,root.parent,root.parent.parent)):
            return False
        root.mkdir(parents=True,exist_ok=True)
        if root.resolve()!=root or shutil.disk_usage(root).free < 2*1024**3:
            return False
        from tempfile import TemporaryFile
        with TemporaryFile(dir=root):
            pass
        # Only enable on the tested API. The old Windows build cannot read back packets.
        if 'demuxer-cache-dir' not in mpv.options:
            return False
        mpv.demuxer_cache_dir = str(root)
        if Path(mpv.demuxer_cache_dir)!=root:
            return False
        mpv.cache = 'yes'
        mpv.cache_on_disk = 'yes'
        return mpv.cache_on_disk in (True,'yes')
    except Exception:
        try:
            mpv.cache_on_disk = False
        except Exception:
            pass
        return False
