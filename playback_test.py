"""Real headless FeelUOwn / mpv control path with test-only silent PCM and no cloud provider."""
import asyncio, os, sys, tempfile, wave, logging, time
from pathlib import Path
from types import SimpleNamespace as Box
import engine
from engine import Engine
from catalog import Catalog
from test_music import track,Fake

sandbox=tempfile.TemporaryDirectory()
base=Path(sandbox.name)
os.environ['FEELUOWN_USER_HOME']=str(base)
os.environ['QT_QPA_PLATFORM']='offscreen'
from feeluown.entry_points.run import _apply_startup_patches,create_cli_parser
_apply_startup_patches()
from feeluown.entry_points.run_app import before_start_app,start_app
from feeluown.utils.compat import PatchedQEventLoop
from feeluown.media import Media
from feeluown.player.metadata import Metadata
from PyQt6.QtWidgets import QApplication
from feeluown.consts import DEFAULT_RCFILE_PATH
with wave.open(str(base/'test.wav'),'wb') as stream:
    stream.setparams((2,2,48000,48000*7,'NONE',''))
    stream.writeframes(bytes(48000*7*4))

done=False
async def exercise(app):
    global done
    try:
        c=Catalog(':memory:')
        r=Fake('fixture',[track(1,'fixture'),track(2,'fixture')])
        c.attach(r);c.refresh('fixture')
        e=Engine.__new__(Engine)
        e.cat=c;e.app=app;e.providers={};e.closing=False
        if os.getenv('SILENT_AO'):app.player._mpv.ao='null'
        assert engine.diskbuffer.configure(app.player._mpv,base/'buffer')
        app.library.song_upgrade=lambda song:song
        app.library.song_prepare_media=lambda *args:Media(str(base/'test.wav'))
        metadata_finished=[]
        release_art=asyncio.Event()
        async def metadata(song):
            if not os.getenv('BASELINE'):
                await asyncio.wait_for(release_art.wait(),3)
            else:
                await asyncio.sleep(.65)
            metadata_finished.append(song.identifier)
            return Metadata({'title':song.title,'artwork':'https://y.gtimg.cn/music/photo_new/T002R800x800M000sample.jpg'})
        app.playlist._metadata_mgr.prepare_for_song=metadata
        if not os.getenv('BASELINE'):e.defer_artwork()
        start=time.perf_counter()
        args=dict(op='play',keys=['fixture:1','fixture:2'],index=1)
        assert (await e.dispatch(args))['queued']==2
        dispatched=time.perf_counter()
        for _ in range(400):
            await asyncio.sleep(.01)
            p=e.player()
            if p.get('position',0)>0:break
        elapsed=time.perf_counter()-start
        assert app.player._mpv.demuxer_cache_state['file-cache-bytes']>0
        print('local PCM ms: enqueue',round(1000*(dispatched-start)),'first moving position',round(1000*elapsed),'metadata done',bool(metadata_finished))
        if not os.getenv('BASELINE'):
            assert p['position']>0 and not metadata_finished
            release_art.set()
            await asyncio.sleep(.8)
            assert metadata_finished==['2'] and e.player()['cover'].endswith('sample.jpg')
            release_art.clear()
            print('anonymous timers',e._timing)
            assert e._timing['queueMs']<=e._timing['mediaPreparedMs']<=e._timing['positionMovingMs']
        print('control',p.get('state'),p.get('codec'),p.get('hz'),p.get('position'))
        assert p['key']=='fixture:2' and p['hz']==48000 and p['state']=='playing'
        for value in ('random','one_loop','sequential','loop'):
            assert (await e.dispatch(dict(op='control',action='mode',value=value)))['mode']==value
            assert len(await e.dispatch(dict(op='queue')))==2
            assert e.player()['key']=='fixture:2'
        print('all four modes and queue OK')
        if not os.getenv('BASELINE'):
            app.playlist.playback_mode=type(app.playlist.playback_mode).random
            old_order=[s.identifier for s in app.playlist.list()]
            for i in [0,1]:
                assert (await e.dispatch(dict(args,index=i)))['queued']==2
                for _ in range(140):
                    await asyncio.sleep(.012)
                    if e.player().get('key')==f'fixture:{i+1}' and e.player()['position']>0:break
                assert e.player().get('key')==f'fixture:{i+1}' and e.player()['state']=='playing'
                assert [s.identifier for s in app.playlist.list()]==old_order
            await asyncio.sleep(.75)
            assert e.player()['cover'].endswith('sample.jpg') and metadata_finished==['2']
            print('same queue, shuffle order, artwork cache and quick switch OK')
        await e.dispatch(dict(op='control',action='pause'))
        await asyncio.sleep(.25)
        assert e.player()['state']=='paused'
        await e.dispatch(dict(op='control',action='toggle'))
        await asyncio.sleep(.25)
        assert e.player()['state']=='playing'
        await e.dispatch(dict(op='control',action='stop'))
        done=True
    finally:
        app.exit()

def launch(app):
    asyncio.create_task(exercise(app))
Path(DEFAULT_RCFILE_PATH).write_text("from __main__ import launch\nconfig.local.MUSIC_FOLDERS=[]\nwhen('app.started',launch)\n",encoding='utf8')
args,config=before_start_app(create_cli_parser().parse_args(['--no-server','--no-window']))
gui=QApplication(['test-music'])
gui.setQuitOnLastWindowClosed(False)
with asyncio.Runner(loop_factory=PatchedQEventLoop) as runner:
    runner.run(start_app(args,config))
assert done
print('queue + decode + pause/resume + stop OK')
