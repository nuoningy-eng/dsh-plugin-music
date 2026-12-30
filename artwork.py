"""Optional artwork worker. Only a fixed visual brief leaves the device."""
import os, base64, hashlib, json, threading, io, secrets
from pathlib import Path
from urllib.parse import urlsplit
import requests
from paths import CACHE

SCENES={
    'rain': ('#537E99','Rain on a cobalt tram window at night, amber streetlights'),
    'road': ('#BB6B36','A burnt orange winding road under long shadows, low setting sun'),
    'dawn': ('#C95E78','Coral morning sky, drifting white linen, soft sunlight'),
    'forest': ('#168067','Jade pine forest, shafts of pale light and mist, quiet lake'),
    'club': ('#864DB6','Abstract rhythmic violet light, blurred stage beams, high energy'),
    'sea': ('#0085AA','Distant teal sea, solitary white sail, wide calm horizon'),
    'ink': ('#596176','Minimalist ink mountains, paper grain, a silver moon'),
    'city': ('#475FD1','Cobalt apartment rooftops at twilight, glowing windows'),
}
def scene(data):
    key=data.get('scene')
    if isinstance(key,str) and key in SCENES:return key
    return list(SCENES)[int(data['created'])%len(SCENES)]

def service():
    try:
        u=urlsplit(os.getenv('DSH_MUSIC_IMAGE_URL',''))
        if not u.hostname or u.username or u.password or u.fragment or u.query:return ''
        if u.scheme=='https' or (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1','::1')):
            return u.hostname if os.getenv('DSH_MUSIC_IMAGE_MODEL') else ''
    except ValueError:pass
    return ''

def file_for(owner,stamp):
    digest=hashlib.sha256((owner+'|'+str(int(stamp))).encode()).hexdigest()
    return CACHE/'covers'/(digest+'.jpg')

def read(owner,stamp):
    path=file_for(owner,stamp)
    try:
        if not path.is_symlink() and path.stat().st_size<=512000:
            return base64.b64encode(path.read_bytes()).decode('ascii')
    except OSError:pass
    return None

def render(theme):
    from PIL import Image
    if not service():raise ValueError('未配置生图服务')
    brief=SCENES[theme][1]+'. Original abstract editorial record sleeve, bold screen print, limited colors, atmospheric. No text, lettering, logos or people.'
    body=dict(model=os.environ['DSH_MUSIC_IMAGE_MODEL'],prompt=brief,size='1024x1024',n=1)
    token=os.getenv('DSH_MUSIC_IMAGE_KEY')
    headers={'Authorization':'Bearer '+token} if token else {}
    with requests.post(os.environ['DSH_MUSIC_IMAGE_URL'],json=body,headers=headers,
                       stream=True,timeout=(10,150),allow_redirects=False) as r:
        if r.status_code!=200:raise ValueError('生图请求失败')
        buf=bytearray()
        for chunk in r.iter_content(65536):
            buf.extend(chunk)
            if len(buf)>16000000:raise ValueError('图片过大')
    raw=base64.b64decode(json.loads(buf)['data'][0]['b64_json'],validate=True)
    with Image.open(io.BytesIO(raw),formats=('JPEG','WEBP','PNG')) as img:
        if img.width*img.height>16777216:raise ValueError('尺寸过大')
        img.thumbnail((640,640))
        out=io.BytesIO()
        img.convert('RGB').save(out,format='JPEG',quality=82)
        return out.getvalue()

class Artwork:
    def __init__(self):
        self.lock=threading.Lock()
        self.pending=set()
        self.failed=False
    def enqueue(self,owner,editions,allowed):
        if not service() or not allowed():return
        jobs=[]
        with self.lock:
            for ep in editions[:5]:
                path=file_for(owner,ep['created'])
                if not path.exists() and path not in self.pending:
                    self.pending.add(path)
                    jobs.append((path,scene(ep)))
        if not jobs:return
        def draw():
            self.failed=False
            for path,theme in jobs:
                try:
                    if self.failed or not allowed():continue
                    data=render(theme)
                    if not allowed():continue
                    path.parent.mkdir(parents=True,exist_ok=True)
                    tmp=path.with_suffix('.'+secrets.token_hex(6)+'.tmp')
                    tmp.write_bytes(data)
                    tmp.replace(path)
                except Exception:self.failed=True
                finally:
                    with self.lock:self.pending.discard(path)
        threading.Thread(target=draw,daemon=True).start()
