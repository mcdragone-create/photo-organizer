import asyncio,io,json,hashlib,os,random,datetime as dt,sys
from PIL import Image,ImageDraw,ImageEnhance
from playwright.async_api import async_playwright
W=os.environ.get('OUT','/tmp/shots');os.makedirs(W,exist_ok=True);T=os.environ.get('SRC','/tmp/src/')
random.seed(3);F={};rows=[];i=[100]
def enc(im,q=88):
    b=io.BytesIO();im.convert('RGB').save(b,'JPEG',quality=q);return b.getvalue()
def add(b,name,path,taken,exif=1,vid=0,dur=0,size=None,wh=None):
    i[0]+=1;im=Image.open(io.BytesIO(b));w,h=wh or im.size;F[i[0]]=(b,im);rows.append([i[0],name,path,size or len(b),int(taken.timestamp()*1000),exif,w,h,'video/mp4' if vid else ('image/png' if name.endswith('png') else 'image/jpeg'),int(taken.timestamp()*1000),0,vid,dur]);return i[0]
now=dt.datetime(2026,12,20,15,0)
C='DCIM/Camera/';K='Pictures/KakaoTalk/'
base=[Image.open(T+f'p{n}.jpg') for n in range(1,7)]+[Image.open(T+'china.jpg')]
truth={}
for n,im in enumerate(base):
    t=now-dt.timedelta(days=n*9,hours=n);b=enc(im,95);a=add(b,f'2026{t:%m%d}_{t:%H%M%S}.jpg',C,t)
    if n in(0,2,4):truth.setdefault('exact',[]).append((a,add(b,f'2026{t:%m%d}(1).jpg','Download/',now,0)))
    if n in(1,2,3):truth.setdefault('sure',[]).append((a,add(enc(im.resize((im.width//2,im.height//2)),70),f'KakaoTalk_{n}.jpg',K,now,0)))
    if n in(5,6):
        w,h=im.size;c=im.crop((int(w*.02),int(h*.02),w,h)).resize((w,h));truth.setdefault('ask',[]).append((a,add(enc(ImageEnhance.Brightness(c).enhance(1.04),95),f'b{n}.jpg',C,t+dt.timedelta(seconds=2))))
for k,n in enumerate((0,2,4)):
    t=now-dt.timedelta(days=35+k*30);im=base[n];w,h=im.size;a=add(enc(im,95),f'c{k}.jpg',C,t);truth.setdefault('pick',[]).append((a,add(enc(ImageEnhance.Brightness(im.crop((int(w*.015),0,w,h)).resize((w,h))).enhance(1.03),95),f'c{k}b.jpg',C,t+dt.timedelta(seconds=1))))
for k,path in enumerate(('DCIM/여행/광양/','DCIM/여행/제주/','Pictures/가족/광양/')):
    add(enc(Image.new('RGB',(400,300),(40+k*80,120,200-k*60))),f'trip{k}.jpg',path,now-dt.timedelta(days=200+k))
for k in range(4): # 내용이 다른 채팅 캡처: 묶이면 안 됨
    im=Image.new('RGB',(1080,2300),'#dfe8ee');g=ImageDraw.Draw(im)
    for y in range(12):
        x=60 if random.random()<.5 else 420;g.rounded_rectangle((x,150+y*170,x+500+random.randint(-150,80),270+y*170),30,fill='#fff' if x==60 else '#ffe14d');g.text((x+30,190+y*170),''.join(random.choice('abcdefgh ') for _ in range(18)),fill='#222',font_size=40)
    add(enc(im),f'Screenshot_{k}.png','DCIM/Screenshots/',now-dt.timedelta(days=k,minutes=5))
v=enc(base[3].resize((1280,965)));a=add(v,'v1.mp4',C,now-dt.timedelta(days=3),1,1,65000,48_000_000);truth['vask']=[(a,add(enc(base[3].resize((640,482)),60),'kakao_v.mp4',K,now,0,1,65010,9_000_000))]
truth['vexact']=[(a,add(v,'v1(1).mp4','Download/',now,0,1,65000,48_000_000))]
add(enc(Image.new('RGB',(640,360),(6,6,8))),'dark.mp4',C,now-dt.timedelta(days=4),1,1,5000,3_000_000) # 비교하지 못하는 영상
for k in range(260): # 양 채우기
    im=Image.effect_noise((60,45),90).convert('RGB').resize((400,300)) if k%2 else Image.radial_gradient('L').rotate(k*7).resize((400,300)).convert('RGB');im=Image.blend(im,Image.new('RGB',(400,300),(random.randint(0,255),random.randint(0,255),random.randint(0,255))),.5)
    for _ in range(6):ImageDraw.Draw(im).rectangle(sorted([random.randint(0,390),random.randint(0,390)])[:1]+[random.randint(0,100)]+[395,random.randint(110,290)],fill=(random.randint(0,255),random.randint(0,255),random.randint(0,255)))
    add(enc(im),f'z{k}.jpg',C,now-dt.timedelta(days=60+k//5,minutes=k))
def lum(c):return .299*c[0]+.587*c[1]+.114*c[2]
def look(id):
    t=F[id][1].convert('RGB').copy();t.thumbnail((256,256));P=lambda w,h:list(t.resize((w,h),Image.BOX).getdata())
    p,q,c,g=P(9,8),P(8,9),P(4,4),[lum(x) for x in P(128,128)];h=v=0
    for y in range(8):
        for x in range(8):h=h<<1|(lum(p[y*9+x])>lum(p[y*9+x+1]));v=v<<1|(lum(q[y*8+x])>lum(q[y*8+8+x]))
    L=[4*g[y*128+x]-g[y*128+x-1]-g[y*128+x+1]-g[y*128-128+x]-g[y*128+128+x] for y in range(1,127) for x in range(1,127)];m=sum(L)/len(L)
    sg=f'{h:016x}{v:016x},'+''.join('%02x%02x%02x'%x for x in c)+','+''.join('%02x'%int(lum(x)) for x in P(16,16))+','+str(round(sum(x*x for x in L)/len(L)-m*m))
    q=next(x for x in rows if x[0]==id);return f'V{q[12]};{sg};{sg}' if q[11] else sg+','
trashed=set()
STUB="""window.__st=JSON.parse(localStorage.st||'{}');__st['asked.json']='1';window.A={info:()=>JSON.stringify({access:window.__acc||'all',manage:!!window.__mg,canManage:true,sdk:36,model:'SM-F966N',version:'1.2'}),ask(){window.__acc='all';onAppResume()},settings(){},manage(){window.__mg=1;onAppResume()},stop(){window.__stop=1},get:n=>__st[n]||'',save(n,t){__st[n]=t;localStorage.st=JSON.stringify(__st);return true},awake(){},copy(t){window.__copied=t},play(i){window.__played=i},
scan:async(k,j)=>{const ids=JSON.parse(j);window.__stop=0;for(let i=0;i<ids.length;i+=40){if(window.__stop)break;const c=ids.slice(i,i+40),r=await(await fetch('/mock/'+k+'?'+c)).json();onNative('scan',{kind:k,n:Math.min(ids.length,i+40),of:ids.length,r})}onNative('scanDone',{kind:k,stopped:!!window.__stop})},
trash:async j=>{const d=JSON.parse(j);window.__trashcalls=(window.__trashcalls||0)+1;await fetch('/mock/trash?'+d);onNative('opDone',{op:'trash',done:d,failed:[],cancelled:false})},restore:async j=>{const d=JSON.parse(j);await fetch('/mock/restore?'+d);onNative('opDone',{op:'restore',done:d,failed:[],cancelled:false})}};"""
async def route(r):
    u=r.request.url.split('https://app.local')[1];p,_,q=u.partition('?')
    if p=='/api/list':
        t='trashed=1' in q;return await r.fulfill(json=[x[:10]+[int((now+dt.timedelta(days=30)).timestamp()*1000) if t else 0]+x[11:] for x in rows if (x[0] in trashed)==t])
    if p[:6]in('/thumb','/view/'):
        im=F[int(p.split('/')[-1])][1].copy();im.thumbnail((320,320) if 'thumb' in p else (1000,1000));return await r.fulfill(body=enc(im),content_type='image/jpeg')
    if p.startswith('/mock/'):
        ids=[int(x) for x in q.replace('%2C',',').split(',')];k=p[6:]
        if k=='trash':trashed.update(ids)
        elif k=='restore':trashed.difference_update(ids)
        return await r.fulfill(json={str(x):(hashlib.sha256(F[x][0]).hexdigest() if k=='sha' else look(x)) for x in ids} if k in('sha','look') else {})
    await r.fulfill(path=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','assets')+p,content_type='text/html' if p.endswith('html') else 'text/javascript')
async def main():
  async with async_playwright() as pw:
    b=await pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']);c=await b.new_context(viewport={'width':411,'height':860},has_touch=True,locale='ko-KR',timezone_id='Asia/Seoul',device_scale_factor=1.5);p=await c.new_page()
    E=[];p.on('pageerror',lambda e:E.append(str(e)));p.on('console',lambda m:E.append(m.text) if m.type=='error' else None)
    await p.route('**/*',route);await p.add_init_script(STUB+"if(!localStorage.seen)window.__acc='none';")
    n=[0]
    async def S(x):n[0]+=1;await p.wait_for_timeout(350);await p.screenshot(path=f'{W}/{n[0]:02d}_{x}.png')
    async def A(a):await p.click(f'[data-a="{a}"]');await p.wait_for_timeout(250)
    await p.goto('https://app.local/index.html');await p.wait_for_timeout(500);await S('첫실행');await p.evaluate("localStorage.seen=1");await A('ask');await S('사진')
    await p.click('[data-t=alb]');await S('앨범');await p.click('[data-t=fix]');await S('정리_검사전');await A('scan');await p.wait_for_timeout(300);await S('정리_검사중')
    for _ in range(400):
        if await p.evaluate("!__t.job"):break
        await p.wait_for_timeout(200)
    await S('정리_결과');g=json.loads(await p.evaluate("JSON.stringify(__t.g.map(g=>[g.kind,g.keep.id,g.ps.map(p=>p.id)]))"));print('묶음',g);print('정답',truth)
    await A('seeExact');await S('똑같은_목록');await A('back');await A('seeSure');await S('거의같은_목록');await p.click('[data-off] >> nth=0');await S('거의같은_빼기');await p.click('[data-off] >> nth=0');await A('back')
    if await p.query_selector('[data-a=months]'):
        await A('months');await S('월별_목록');await p.click('[data-mo] >> nth=0');await S('월별_보기');await p.click('[data-moff] >> nth=0');await S('월별_빼기');await p.click('[data-moff] >> nth=0')
        await p.click('.pair div [data-pv] >> nth=0');await S('남길사진_바꾸기');await p.click('[data-kp]');await S('바꾼_뒤');await A('okMonth');await S('확인_뒤')
        while await p.query_selector('[data-a=okMonth]'):await A('okMonth')
        await S('월별_다확인');await p.evaluate("onBack()");await S('정리_확인한것');print('휴지통 전',len(trashed))
        J="JSON.stringify(__t.g.filter(g=>g.kind==='pick').map(g=>[g.keep.id,g.ps.map(p=>p.id),JSON.stringify(Object.keys(JSON.parse(A.get('dec.json')).seen))]))"
        print('전',await p.evaluate(J));await A('doSeen');await p.wait_for_timeout(500);
        if await p.is_visible('#sheet'):await p.click('#sheet .go')
        print('AI 고름 정리',len(trashed),sorted(trashed));print('후',await p.evaluate(J));await S('AI정리_뒤');await p.evaluate("closeAll?0:0") if False else None
        await p.click('#toast button');await p.wait_for_timeout(700);print('AI 되돌림 뒤',len(trashed),await p.evaluate("(()=>{const d=JSON.parse(A.get('dec.json'));return [Object.keys(d.off).length,__t.g.filter(g=>g.kind==='pick').length]})()"))
        await S('되돌린_뒤')
        if await p.query_selector('#over [data-mo]'):await p.click('[data-mo] >> nth=0');await S('되돌린_달');await p.evaluate("onBack()")
        while await p.query_selector('#over [data-a=back]'):await A('back')
        if await p.is_visible('#toast button'):await p.click('#toast button');await p.wait_for_timeout(500)
        print('되돌린 뒤',len(trashed))
    await A('ask1');await S('고르기1');await p.click('.th >> nth=0');await S('고르기1_모두버림막기');await A('okAsk');await S('고르기2');
    if await p.query_selector('[data-a=prev]'):await A('prev');await A('okAsk');await A('back');await S('정리_이어서');await A('ask1')
    while await p.query_selector('[data-a=okAsk]'):await A('okAsk')
    await S('고르기끝');await A('back');await A('exact');await S('휴지통후');
    if await p.is_visible('#sheet'):await p.click('#sheet button >> nth=0')
    print('휴지통',len(trashed));await p.click('#toast button');await p.wait_for_timeout(500);print('되돌린 뒤',len(trashed));await A('exact');await A('bin');await S('휴지통');await A('back')
    await p.evaluate("window.__mg=1;onAppResume()");await p.click('[data-t=time]');await p.wait_for_timeout(400)
    await p.evaluate("""async()=>{const c=[...document.querySelectorAll('.c')][2],r=c.getBoundingClientRect(),o=[...document.querySelectorAll('.c')][6].getBoundingClientRect();const t=(x,y)=>new Touch({identifier:1,target:c,clientX:x,clientY:y});c.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:[t(r.x+5,r.y+5)]}));await new Promise(r=>setTimeout(r,450));c.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,cancelable:true,touches:[t(o.x+9,o.y+9)]}));c.dispatchEvent(new TouchEvent('touchend',{bubbles:true}))}""");await S('끌어서_선택');await A('unsel')
    await p.click('.c >> nth=0');await S('크게보기');await p.evaluate("onBack()");k=await p.query_selector('#knob');bb=await k.bounding_box();await p.mouse.move(bb['x']+10,bb['y']+20);await p.mouse.down();await p.mouse.move(bb['x']+10,500);await S('날짜손잡이');await p.mouse.up()
    await p.set_viewport_size({'width':760,'height':860});await S('펼침_사진');await p.click('[data-t=fix]');await S('펼침_정리');await A('ask1');await S('펼침_고르기');await A('back')
    await p.set_viewport_size({'width':411,'height':860})
    await p.click('[data-t=alb]');await S('앨범_3개');await p.click('[data-cols="4"]');await S('앨범_4개');await p.select_option('#sort','new');await S('앨범_최신')
    for k in ('name','new','old','count','size'):
        await p.select_option('#sort',k);print('정렬',k,await p.eval_on_selector_all('#p-alb .al','e=>e.map(x=>x.childNodes[1].textContent.replace("▣ ","")+x.childNodes[2].textContent.replace("▣ ",""))'))
    await p.select_option('#sort','name')
    if await p.query_selector('[data-grp]'):
        await p.click('[data-grp] >> nth=0');await S('폴더그룹_안');await p.click('#up')
    await A('pickStart');await p.click('[data-al="DCIM/Screenshots/"]');await p.click('[data-al="Pictures/KakaoTalk/"]');await S('그룹_고르기');await A('togroup');await p.fill('#gname','모음');await S('그룹_이름');await p.click('#gok');await S('그룹_결과');await p.click('[data-grp="모음"]');await S('그룹_안')
    await A('pickStart');await p.click('[data-al="Pictures/KakaoTalk/"]');await A('ungroup');await S('그룹_빼기')
    await p.click('[data-t=fix]');await S('모두전_정리')
    await p.evaluate("Object.keys(localStorage).length");await p.evaluate("(()=>{const d=JSON.parse(A.get('dec.json'));d.off={};d.seen={};d.all={};A.save('dec.json',JSON.stringify(d))})()");await p.reload();await p.wait_for_timeout(900);await p.click('[data-t=fix]');await A('months');await p.click('[data-mo] >> nth=0');await p.click('[data-mall] >> nth=0');await S('모두버림');await p.click('[data-moff] >> nth=0');await S('모두남김');await p.click('[data-mall] >> nth=0')
    before=len(trashed);await A('nowMonth');await S('통째_확인창');print('확인창',await p.is_visible('#sheet'),'누르기 전 이동',len(trashed)-before);await p.click('#sheet .go');await p.wait_for_timeout(700);print('통째 정리',len(trashed)-before);await S('통째_뒤');await p.click('#toast button');await p.wait_for_timeout(700);print('되돌린 뒤 남음',len(trashed)-before)
    while await p.query_selector('#over [data-a=back]'):await A('back')
    await p.click('[data-t=fix]');await A('months');await p.click('[data-mo] >> nth=0');await A('keepMonth');await S('이달_모두남김');await p.click('#toast button');await S('이달_되돌림');print('이달 되돌림 확인',await p.evaluate("Object.keys(JSON.parse(A.get('dec.json')).seen).length"))
    while await p.query_selector('#over [data-a=back]'):await A('back')
    await p.evaluate("(()=>{const d=JSON.parse(A.get('dec.json'));d.ask={};A.save('dec.json',JSON.stringify(d))})()");await p.reload();await p.wait_for_timeout(900);await p.click('[data-t=fix]');await A('ask1');await S('하나씩_버튼');await A('allAsk');await S('하나씩_토스트');await p.click('#toast button');print('되돌린 뒤 정한 묶음',await p.evaluate("Object.keys(JSON.parse(A.get('dec.json')).ask).length"));await A('allAsk')
    while await p.query_selector('[data-a=okAsk]'):await A('okAsk')
    before=len(trashed);await A('doAsk');print('하나씩 통째 확인창',await p.is_visible('#sheet'));await p.click('#sheet .go');await p.wait_for_timeout(700);print('하나씩 통째 정리',len(trashed)-before)
    await p.reload();await p.wait_for_timeout(900);await p.click('[data-t=fix]');print('다시 열어도 결과',await p.evaluate("__t.g.length"));print('오류',E);await b.close()
asyncio.run(main())
