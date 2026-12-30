"""Only synthetic silence in an isolated temporary directory."""
import tempfile, wave, time
from pathlib import Path
import engine
import os
if os.getenv('TEST_MPV'):os.environ['MPV_DYLIB_PATH']=os.environ['TEST_MPV']
from feeluown.mpv import MPV
import diskbuffer
def check(parent=None):
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        base=Path(tmp).resolve()
        audio=base/'audio'
        pcm=base/'silence.wav'
        with wave.open(str(pcm),'wb') as f:
            f.setparams((2,2,48000,0,'NONE',''))
            f.writeframes(bytes(48000*4*15))
        m=MPV(config=False,ao='null',vo='null',log_handler=lambda l,c,t:print(l,c,t) if l in ('error','fatal','warn') or 'cache' in t.lower() and 'bytes' not in t else None,loglevel='warn')
        try:
            ok=diskbuffer.configure(m,audio)
            print(m.mpv_version,'disk config',ok,m.cache_on_disk,m.demuxer_cache_unlink_files)
            assert ok
            assert Path(m.demuxer_cache_dir)==audio and m.demuxer_cache_unlink_files=='immediate'
            m.play(str(pcm))
            for i in range(50):
                time.sleep(.06)
                size=(m.demuxer_cache_state or {}).get('file-cache-bytes',0)
                if size and (m.time_pos or 0)>.25:break
            print('buffer bytes',size,'position',m.time_pos, 'pause',m.pause,'idle',m.idle_active, 'waiting',m.paused_for_cache)
            assert size>0 and (m.time_pos or 0)>.2
            m.stop()
            for i in range(50):
                if not list(audio.iterdir()):break
                time.sleep(.05)
            assert not list(audio.iterdir()),'cache remained'
            print('closed and cleared')
            blocked=base/'blocked'
            blocked.write_text('fixture')
            assert not diskbuffer.configure(m,blocked)
            assert m.cache_on_disk in (False,'no')
            m.play(str(pcm))
            for i in range(50):
                time.sleep(.05)
                if (m.time_pos or 0)>.25:break
            assert m.time_pos>.2 and not (m.demuxer_cache_state or {}).get('file-cache-bytes')
            print('unavailable disk, memory playback OK')
            m.stop()
        finally:
            m.terminate()
if __name__=='__main__':
    check()
