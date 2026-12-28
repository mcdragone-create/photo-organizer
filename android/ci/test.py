"""실제 안드로이드에서 앱을 눌러 보고 파일을 앞뒤로 대조한다."""
import subprocess,json,time,re,os,sys,shutil,urllib.request
import websocket
from PIL import Image,ImageEnhance
OUT=os.environ.get('OUT','out-ci');os.makedirs(OUT,exist_ok=True);PK='kr.photo.manager'
def sh(c):return subprocess.run(['adb','shell',c],capture_output=True,text=True).stdout
def adb(*a):return subprocess.run(['adb',*a],capture_output=True,text=True)
L=[];bad=[]
def fail(t,v,b):
  import traceback;L.append(''.join(traceback.format_exception(t,v,b))[-1500:]);print(L[-1]);shot('오류');open(f'{OUT}/report.txt','w').write('\n'.join(L));open(f'{OUT}/crash.txt','w').write(adb('logcat','-d','-t','1500').stdout)
sys.excepthook=fail
def log(*a):t=' '.join(map(str,a));L.append(t);print(t,flush=True)
def check(n,ok,d=''):log('✅' if ok else '❌',n,d);ok or bad.append(n)
os.makedirs('/tmp/e/Camera',exist_ok=True);os.makedirs('/tmp/e/Kakao',exist_ok=True);os.makedirs('/tmp/e/Down',exist_ok=True);O='/tmp/e/'
def get(u,f):
  for k in range(6):
    try:return urllib.request.urlretrieve(u,f)
    except Exception as e:print('다시 내려받기',e);time.sleep(5*(k+1))
  raise SystemExit('시험 사진을 내려받지 못함')
for n in range(1,7):get(f'https://raw.githubusercontent.com/vladmandic/face-api/master/demo/sample{n}.jpg',f'/tmp/p{n}.jpg')
sh('settings put global hide_error_dialogs 1')  # 가상 폰 홈 화면이 멈췄다는 창이 권한 창을 가린다
def sv(im,p,q=92,t=None,g=0):
  e=Image.Exif()
  if t:e[271]='samsung';e.get_ifd(0x8769)[36867]=t
  if g:e.get_ifd(0x8825).update({1:'N',2:(34.0,56.0,20.0),3:'E',4:(127.0,41.0,45.0)})
  im.convert('RGB').save(p,'JPEG',quality=q,exif=e)
for n in range(1,7):sv(Image.open(f'/tmp/p{n}.jpg'),O+f'Camera/2026010{n}_120000.jpg',92,f'2026:01:0{n} 12:00:00',n==1)
for n in(1,3):shutil.copy(O+f'Camera/2026010{n}_120000.jpg',O+f'Down/받은사진{n}.jpg')
for n in(2,4):im=Image.open(f'/tmp/p{n}.jpg');sv(im.resize((im.width//2,im.height//2)),O+f'Kakao/KakaoTalk_{n}.jpg',70)
im=Image.open('/tmp/p5.jpg');w,h=im.size;sv(ImageEnhance.Brightness(im.crop((30,30,w,h)).resize((w,h))).enhance(1.04),O+'Camera/20260105_120002.jpg',92,'2026:01:05 12:00:02')
ff=lambda *a:subprocess.run(['ffmpeg','-loglevel','error','-y',*a],check=True)
ff('-loop','1','-i','/tmp/p6.jpg','-t','6','-vf','scale=640:512,format=yuv420p','-r','10',O+'Camera/v1.mp4');shutil.copy(O+'Camera/v1.mp4',O+'Down/v1(1).mp4');ff('-i',O+'Camera/v1.mp4','-t','4.8','-vf','scale=320:256,eq=brightness=0.05','-b:v','60k',O+'Kakao/v_kakao.mp4')
D={'Camera':'DCIM/Camera','Kakao':'Pictures/KakaoTalk','Down':'Download'}
def ready():
  # 부팅 직후에는 저장소가 늦게 준비돼 사진이 덜 들어간다
  return sh('mkdir -p /sdcard/Download && touch /sdcard/Download/.r && rm /sdcard/Download/.r && echo ok').strip()=='ok'
for _ in range(90):
  if ready():break
  time.sleep(2)
WANT=sum(len(os.listdir(O+a)) for a in ('Camera','Down','Kakao'))
for _ in range(10):
  for a,b in D.items():sh(f'mkdir -p /sdcard/{b}');adb('push',O+a+'/.',f'/sdcard/{b}/')
  if int(sh('cd /sdcard; find DCIM Pictures Download -type f -not -path "*/.thumbnails/*" | wc -l') or 0)>=WANT:break
  time.sleep(6)
sh('content call --method scan_volume --uri content://media --arg external_primary');time.sleep(4)
def files():
  r=sh('cd /sdcard; find DCIM Pictures Download -type f -not -path "*/.thumbnails/*" | while read f; do sha256sum "$f"; done');return{l[66:].strip():l[:64] for l in r.splitlines() if len(l)>66}
def tap_text(rx,tries=20):
  for _ in range(tries):
    sh('uiautomator dump /sdcard/u.xml');x=sh('cat /sdcard/u.xml');sh('rm /sdcard/u.xml')
    for m in re.finditer(r'<node[^>]*>',x):
      n=m.group(0);t=re.search(r'text="([^"]*)"',n).group(1)
      if re.fullmatch(rx,t,re.I) and 'clickable="true"' in n:
        a=list(map(int,re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"',n).groups()));sh(f'input tap {(a[0]+a[2])//2} {(a[1]+a[3])//2}');return t
    time.sleep(1)
  shot('못찾음');log('창에 있던 글자',re.findall(r'text="([^"]+)"',x));return None
k=[0]
def shot(n):k[0]+=1;open(f'{OUT}/{k[0]:02d}_{n}.png','wb').write(subprocess.run(['adb','exec-out','screencap','-p'],capture_output=True).stdout)
class Page:
  def __init__(s):
    err=''
    for _ in range(40):
      pid=sh(f'pidof {PK}').strip()
      if pid:
        adb('forward','tcp:9333',f'localabstract:webview_devtools_remote_{pid}')
        try:
          j=json.load(urllib.request.urlopen('http://127.0.0.1:9333/json'));s.ws=websocket.create_connection(j[0]['webSocketDebuggerUrl'],suppress_origin=True,timeout=60);s.i=0;return
        except Exception as e:err=repr(e)
      time.sleep(1)
    log('앱 프로세스',sh(f'pidof {PK}').strip() or '없음','마지막 오류',err);shot('연결실패')
    log(sh(f"logcat -d | grep -E 'FATAL|AndroidRuntime|Fatal signal|ANR in|lowmemorykiller|Process {PK}|{PK}.*died|am_crash|chromium.*Renderer' | tail -30"))
    raise SystemExit('앱 화면에 연결하지 못함')
  def js(s,c):
    try:return s._js(c)
    except (websocket.WebSocketConnectionClosedException,BrokenPipeError,ConnectionError):
      log('화면이 다시 만들어져 재연결');time.sleep(5);s.__init__();return s._js(c)  # 안전망
  def _js(s,c):
    s.i+=1;s.ws.send(json.dumps({'id':s.i,'method':'Runtime.evaluate','params':{'expression':c,'awaitPromise':True,'returnByValue':True}}))
    while True:
      r=json.loads(s.ws.recv())
      if r.get('id')==s.i:
        r=r['result']
        if 'exceptionDetails' in r:raise RuntimeError(r['exceptionDetails'])
        return r['result'].get('value')
  def wait(s,c,t=60):
    for _ in range(t*2):
      if s.js(c):return True
      time.sleep(.5)
    log('시간 초과',c);return False
  def tap(s,a):return s.js(f"(()=>{{const b=document.querySelector('{a}');if(!b)return false;b.click();return true}})()")
log('안드로이드',sh('getprop ro.build.version.sdk').strip());before=files();log('시험 파일',len(before));check('시험 파일 준비',len(before)==WANT,f'{len(before)}/{WANT}')
tap_text(r'Wait',2);time.sleep(20);print(adb('install','--no-incremental','-r','out/photo-manager.apk').stdout);sh(f'am start -n {PK}/.Main');time.sleep(5);p=Page();time.sleep(2);shot('첫실행')
p.tap('[data-a=ask]');log('권한 창에서 누름:',tap_text(r'Allow all|Allow'));check('갤러리 연결',p.wait('__t.all.length>0'),p.js('__t.all.length+"개"'));check('사진·영상 모두 읽음',p.js('__t.all.length')==len(before));time.sleep(2);shot('사진')
log('권한 상태',p.js('A.info()'));p.tap('[data-t=alb]');time.sleep(1.5);shot('앨범');p.tap('[data-t=fix]');p.tap('[data-a=scan]');p.wait('!!__t.job',5);p.wait('!__t.job',180);time.sleep(1);shot('결과')
dd=json.loads(p.js("JSON.stringify(__t.all.map(x=>[x.name,new Date(x.taken).toISOString().slice(0,10),x.src]))"));log(dd);check('1월 사진이 1월로 정렬',sum(x[1][:7]=='2026-01' for x in dd)==9)
p.tap('[data-t=time]');time.sleep(1.5);shot('날짜바로잡힘');p.tap('[data-t=fix]')
g=json.loads(p.js('JSON.stringify(__t.g.map(g=>[g.kind,g.keep.path+g.keep.name,g.ps.filter(x=>x!==g.keep).map(x=>x.path+x.name)]))'));[log(' ',x) for x in g]
E=sorted([x[1],*x[2]] for x in g if x[0]=='exact');C='DCIM/Camera/'
check('똑같은 파일 = 정답 3묶음',E==sorted([[C+'20260101_120000.jpg','Download/받은사진1.jpg'],[C+'20260103_120000.jpg','Download/받은사진3.jpg'],[C+'v1.mp4','Download/v1(1).mp4']]))
check('거의 같음 = 정답 2묶음',sorted((x[1],*x[2]) for x in g if x[0]=='sure')==[(C+'20260102_120000.jpg','Pictures/KakaoTalk/KakaoTalk_2.jpg'),(C+'20260104_120000.jpg','Pictures/KakaoTalk/KakaoTalk_4.jpg')])
check('연사는 AI가 고름',sorted(sorted([x[1],*x[2]]) for x in g if x[0]=='pick')==[[C+'20260105_120000.jpg',C+'20260105_120002.jpg']])
check('압축 영상은 사람에게',sorted(sorted([x[1],*x[2]]) for x in g if x[0]=='ask')==[[C+'v1.mp4','Pictures/KakaoTalk/v_kakao.mp4']])
YES=r'Move to trash|Allow|Move|Yes|OK|Restore|Restore from trash|Move out of trash|Modify'
def lost():
  now=files();return[h for h in before.values() if h not in now.values()] ,now
p.tap('[data-a=exact]');time.sleep(2);shot('안드로이드확인창');log('확인 창:',tap_text(YES));p.wait('__t.trash.length===3');time.sleep(1);shot('휴지통후');x,now=lost();check('휴지통 3개, 내용 유실 0',not x and sum('.trashed-' in f for f in now)==3)
check('남긴 원본 그대로',all(now.get(f)==h for f,h in before.items() if f.startswith('DCIM')))
d=p.js('Math.round((Math.min(...__t.trash.map(x=>x.exp))-Date.now())/864e5)');check('자동 삭제까지 30일',d in(29,30,31),d)
p.tap('#toast button');log('확인 창:',tap_text(YES));p.wait('__t.trash.length===0');check('되돌리기 뒤 처음과 100% 같음',files()==before)
time.sleep(11);p.js("document.querySelector('#sheet').hidden=true")
p.tap('[data-a=exact]');time.sleep(2);log('취소 시험:',tap_text(r"Don.?t allow|Deny|Cancel|No"));time.sleep(2);check('확인 창에서 취소하면 그대로',files()==before and p.js('__t.trash.length')==0)
sh(f'appops set {PK} MANAGE_MEDIA allow');sh('input keyevent HOME');time.sleep(1);sh(f'am start -n {PK}/.Main');p.wait("JSON.parse(A.info()).manage",10);time.sleep(2);log('확인 창 생략',p.js('JSON.parse(A.info()).manage'))
p.tap('[data-a=seeSure]');time.sleep(1.5);shot('거의같은목록');p.tap('[data-a=do-sure]');ok=p.wait('__t.trash.length===2',20);check('확인 창 없이 이동',ok);p.tap('[data-a=months]');time.sleep(1.5);shot('월별');p.tap('[data-mo]');time.sleep(1.5);shot('월별보기');p.tap('[data-a=nowMonth]');check('AI 고른 사진 휴지통',p.wait('__t.trash.length===3',20));time.sleep(1.5);p.js('onBack()')
p.tap('[data-a=ask1]');time.sleep(1.5);shot('고르기');p.tap('[data-a=okAsk]');time.sleep(1.5);shot('고르기끝');p.tap('[data-a=doAsk]');p.wait('__t.trash.length===4',20);p.tap('[data-a=exact]');p.wait('__t.trash.length===7',20);time.sleep(1.5);shot('모두정리후');x,now=lost();check('전부 정리한 뒤에도 유실 0',not x,f'남은 파일 {sum(".trashed-" not in f for f in now)}개')
p.tap('[data-a=bin]');time.sleep(1.5);shot('휴지통')
for _ in range(4):
  if not p.js("!!document.querySelector('[data-undo]')"):break
  n=p.js('__t.trash.length');p.tap('[data-undo]');p.wait(f'__t.trash.length<{n}',20)
af=files();check('모두 되돌린 뒤 처음과 100% 같음',af==before,'' if af==before else [f for f in set(af)^set(before)])
p.js('while(document.querySelector("#over").innerHTML)onBack()');p.tap('[data-t=fix]');p.tap('[data-a=ask1]');time.sleep(1);p.tap('[data-a=allAsk]');time.sleep(1);shot('모두버리기끝');p.tap('[data-a=doAsk]');time.sleep(1);shot('통째확인');check('1장도 안 남으면 한 번 더 물음',p.js("!document.querySelector('#sheet').hidden"));p.tap('#sheet .go');check('묶음 통째로(똑같은 복사본 포함 3개) 휴지통',p.wait('__t.trash.length===3',20));time.sleep(1);p.tap('#toast button');p.wait('__t.trash.length===0',20);check('통째로 버린 뒤 되돌리면 100% 같음',files()==before)
sh(f'am force-stop {PK}');sh(f'am start -n {PK}/.Main');p=Page();p.wait('typeof __t!=="undefined"&&__t.all.length>0');time.sleep(2);check('다시 열어도 검사 결과 유지',p.js('__t.g.length')==7)

if os.environ.get('BIG'):
  import random;from PIL import ImageDraw;random.seed(5);os.makedirs('/tmp/e/Big',exist_ok=True)
  for n in range(1300):
    q=Image.new('RGB',(900,675),tuple(random.randrange(256) for _ in 'rgb'));dr=ImageDraw.Draw(q)
    for _ in range(14):
      a,b=random.randrange(800),random.randrange(600);dr.rectangle((a,b,a+random.randrange(60,500),b+random.randrange(60,400)),fill=tuple(random.randrange(256) for _ in 'rgb'))
    q.save(f'/tmp/e/Big/b{n}.jpg');shutil.copy(f'/tmp/e/Big/b{n}.jpg',f'/tmp/e/Big/b{n}(1).jpg')
  sh('mkdir -p /sdcard/DCIM/Big');adb('push','/tmp/e/Big/.','/sdcard/DCIM/Big/');sh('content call --method scan_volume --uri content://media --arg external_primary');time.sleep(5);b2=files()
  sh('input keyevent HOME');time.sleep(1);sh(f'am start -n {PK}/.Main');p.wait('__t.all.length>2600',60);t0=time.time();p.tap('[data-t=fix]');time.sleep(1);shot('대량_검사전');p.tap('[data-a=scan]');time.sleep(3);shot('대량_검사중');p.wait('!!__t.job',5);p.wait('!__t.job',600);log('대량 검사',p.js('__t.all.length'),'개',round(time.time()-t0),'초')
  check('대량: 1,300묶음 + 앞의 3묶음',p.js("__t.g.filter(g=>g.kind==='exact').length")==1303,p.js("JSON.stringify([...new Set(__t.g.map(g=>g.kind))].map(k=>[k,__t.g.filter(g=>g.kind===k).length]))"))
  time.sleep(1);shot('대량_결과');t0=time.time();p.tap('[data-a=exact]');time.sleep(1.5);shot('대량_앱확인창');p.tap('#sheet .go');p.wait('__t.trash.length===1303',300);log('휴지통 이동',round(time.time()-t0),'초');time.sleep(2);shot('대량_휴지통후');n2=files();check('대량: 유실 0',all(h in set(n2.values()) for h in b2.values()),f'휴지통 {sum(".trashed-" in f for f in n2)}개')
  p.tap('#toast button');p.wait('__t.trash.length===0',300);time.sleep(1);check('대량: 되돌린 뒤 100% 같음',files()==b2)
cr=adb('logcat','-d','-b','crash').stdout;check('앱 멈춤 없음',PK not in cr);open(f'{OUT}/crash.txt','w').write(cr[-4000:])
log('실패',bad or '없음');open(f'{OUT}/report.txt','w').write('\n'.join(L));sys.exit(bool(bad))
