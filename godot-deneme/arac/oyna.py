"""oyna.py <ad> <en> <boy> <ölçek> [uid]: sunucuya girer, giriş dosyasını yazar, masaüstü aracını açar; komutları stdin'den aktarır."""
import sys,json,urllib.request,os,subprocess
S=os.environ['SE_DENEME']; A='http://127.0.0.1:5071'
ad,en,boy,ol=sys.argv[1:5]; uid=sys.argv[5] if len(sys.argv)>5 else None
import http.cookiejar
cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
r=op.open(urllib.request.Request(A+('/uygulama/gir' if uid else '/uygulama/yeni'),data=json.dumps({'uid':uid} if uid else {}).encode(),headers={'Content-Type':'application/json'}))
g=json.load(r); os.makedirs(S+'/mas',exist_ok=True); f=f'{S}/mas/{ad}.json'; json.dump(g,open(f,'w'))
print('UID',g['imparatorluk']['uid'],flush=True)
c='; '.join(f'{x.name}={x.value}' for x in cj)+'; Path=/'
b=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dokum/target/release/se_dokum'); os.chdir(S+'/mas'); os.execv(b,['se_masaustu',f,c,en,boy,ol])
