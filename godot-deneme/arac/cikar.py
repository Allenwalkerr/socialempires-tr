"""Köyü gerçek oyunda açar, sahneyi döker, çizimleri tek tek saydam PNG'ye alır."""
import subprocess,sys,json,os,time,collections
S=os.path.dirname(os.path.abspath(__file__)); uid,C=sys.argv[1],sys.argv[2]; os.makedirs(C,exist_ok=True)
p=subprocess.Popen([sys.executable,S+'/oyna.py','cik','1140','900','1',uid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
def ver(k):
    p.stdin.write(k+'\n'); p.stdin.flush(); cikti=[]
    while True:
        s=p.stdout.readline()
        if not s: raise SystemExit('öldü: '+k)
        s=s.rstrip()
        if s.startswith('TAMAM '+k): return cikti
        if s.startswith('HATA'): print(s); return cikti
        cikti.append(s)
def betik(L):
    open(C+'/b.txt','w').write('\n'.join(L)); return ver(f'betik {C}/b.txt')
t0=time.time()
ver('bekle 9000'); ver('boyut 2000 1250 1'); ver('tam 1'); ver('bekle 5000')
def dok(f='sahne'):
    ver(f'dok {C}/{f}.json'); return json.load(open(f'{C}/{f}.json'))['a'][0]['a'][0]['a'][0]
b=dok(); h=b['a'][0]; K='0/0/0/0/'
dusman=[i for i,c in enumerate(h['a']) if c['a'] and c['a'][0]['c']=='PeanaEnemyFillMC']
ver(f'resim {C}/ruffle.png') if not dusman else betik([f'gizle {K}{i}' for i in dusman]+[f'resim {C}/ruffle.png'])
print('dusman',len(dusman),'sure',round(time.time()-t0))
# tekil çizimler
def icler(o):
    r=[o['n']] if o['t']=='film' and o['n']>1 else []
    for c in o['a']: r+=icler(c)
    return r
U=collections.OrderedDict(); birlik={}; L=[]; m={}
for i,c in enumerate(h['a']):
    if not c['a'] or i in dusman: continue
    s=c['a'][0]; u=s['u'].split('/')[-1]; yon=s['n']>=25
    if yon: birlik.setdefault(s['c'],i)
    else: U.setdefault((s['c'],s['k']),(i,s))
json.dump({'dusman':dusman,'birlik':birlik,'U':[[*k,i] for k,(i,s) in U.items()]},open(C+'/liste.json','w'))
# binalar: duran hâl ve hareket
oyn=[]
for (ad,k),(i,s) in U.items():
    ol=1.5 if ad=='terreno' else 2
    L.append(f'ciz {K}{i}/0 {ol} {C}/b_{ad}_{k}.png'); m[len(L)-1]=f'b_{ad}_{k}'
    if any(n>1 for c in s['a'] for n in icler(c)): oyn.append((ad,k,i))
yer={}
def al(L,m):
    n=0
    for s in betik(L):
        if s.startswith('CIZ'): yer[m[n]]=list(map(float,s.split()[1:])); n+=1
        elif s.startswith('HATA'): print(s); n+=1
al(L,m); print('bina',len(L),'hareketli aday',[o[0] for o in oyn],round(time.time()-t0))
for t in range(50):
    L=[];m={}
    for ad,k,i in oyn: L.append(f'ciz {K}{i}/0 2 {C}/h_{ad}_{k}_{t:03}.png'); m[len(L)-1]=f'h_{ad}_{k}_{t:03}'
    al(L,m); ver('adim 2')
print('hareket',round(time.time()-t0))
# birlikler: 5 yön x (dur, yürü)
b=dok('sahne2'); h2=b['a'][0]
for ad,i in birlik.items():
    assert h2['a'][i]['a'][0]['c']==ad,(ad,h2['a'][i]['a'][0]['c'])
    Y=f'{K}{i}/0'; L=[];m={}
    for f in range(1,11):
        n=int(ver(f'birlik {Y} {f} 0')[-1].split()[1]); n=min(n,40)
        for t in range(0,n,2 if n>6 else 1): 
            L+= [f'birlik {Y} {f} {t}',f'ciz {Y} 2 {C}/u_{ad}_{f:02}_{t:02}.png']
    n=0; q=[l.split()[3].split('/')[-1][:-4] for l in L if l[0]=='c']
    for s in betik(L):
        if s.startswith('CIZ'): yer[q[n]]=list(map(float,s.split()[1:])); n+=1
    print(ad,n,round(time.time()-t0),flush=True)
json.dump(yer,open(C+'/yer.json','w')); p.stdin.write('son\n'); p.stdin.flush()
