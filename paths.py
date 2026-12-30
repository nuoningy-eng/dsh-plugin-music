"""Portable runtime paths. Configuration belongs to the local OS user."""
import os
from pathlib import Path
BASE=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")/"DSHMusic"
DATA=Path(os.environ.get("DSH_MUSIC_DATA") or BASE/"data").expanduser().absolute()
RUNTIME=Path(os.environ.get("DSH_MUSIC_RUNTIME") or BASE/"runtime").expanduser().absolute()
CACHE=Path(os.environ.get("DSH_MUSIC_CACHE") or BASE/"cache").expanduser().absolute()
PROFILE=Path(os.environ.get("DSH_MUSIC_PROFILE") or DATA/"player").expanduser().absolute()
LIBMPV=Path(os.environ.get("DSH_MUSIC_MPV") or RUNTIME/"libmpv-2.dll").absolute()
