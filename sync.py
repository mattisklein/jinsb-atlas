"""Build the Atlas metadata index. Upstream files are parsed only as untrusted JSON."""
import collections
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.parse as url
import urllib.request as http
from http.client import HTTPException

RAW = 'raw.githubusercontent.com'
EXTERNAL = {'jinsb.mommy.wiki', 'jinsb.killed.wtf', 'repo.ya-ebal.mom', 'jinsb.scot.wtf',
            'repo.rin.pink', 'dangdi.dev'}
SELF = 'https://raw.githubusercontent.com/mattisklein/jinsb-source/main/repo.json'
LIMIT = 2 * 1024 * 1024
ID = re.compile(r'[A-Za-z0-9_-][A-Za-z0-9._-]{0,99}')
HEX = re.compile('[a-f0-9]{64}')
RISK = re.compile(r'bypass|keylog|phishing|crack(?:ed)?\b|steal(?:er)?\b|anti.?ban|stealth.?login|dump.?key|premium.?unlock|disable.?ssl|ipad.?login|hide.?jailbreak|越狱检测|付费解锁|绕过|会员解锁|窃取',re.I)
TOPICS = [
 ('AppData',r'app[ ._-]?(?:data|infos?)|appdatapanel|appmanager'),
 ('DuoBar',r'duobar|duocluster|duo.?status|duoindicator'),
 ('Dock-Hintergrund',r'dock.*(?:alpha|transparent|clear|glass|background)|(clear|transparent|glass|hide|clean|no).*dock'),
 ('Dock-Animation',r'dockmotion|dockbounce|jellydock|dockwave'),
 ('Schwebendes Dock',r'ipaddock|ipad.*dock|floatingdock'),
 ('Dock-Layout',r'dock5|dockplus|dockiconcount|infinidock|orbitdock|arcdock|dockcustomizer|docklayout'),
 ('Sekundenanzeige',r'(?:time|clock|status|bar).*second|seconds|secondplus|secondclock|secondtime|seconds?\.bar|sekunden'),
 ('Akkustand',r'batterypercent|batterypill|alkaline|batpercent|percentbattery|battpercent|batterybar'),
 ('Akkufarben',r'batterycolor|batterytint|colorbattery'),
 ('Netztempo',r'trollspeed|nethud|netspeed|network.?speed|trafic|trafficspeed'),
 ('Cask',r'cask|scrollanim|listanim'),
 ('App-Fenster',r'pullover|milkyway|floatwindow|freeform|cornerfloat|floatcorner'),
 ('Ordner',r'classicfolders|folderenhancer|foldercustomizer|foldercontroller|folderplus'),
 ('App-Beschriftung',r'iconlabels?|hidelabel|nolabel|labelalpha'),
 ('Schneefall',r'snowfall|snowflake|snowtweak'),
 ('Hintergrundvideo',r'(?:video|live).*wallpaper|wallpaper.*video'),
 ('Liedtexte',r'lyrics?'),
 ('Themes',r'snowboard|icontheme|themesplus'),
 ('Kamerasymbol',r'camerabutton|cameraquick'),
 ('Lautstärkeanzeige',r'volumehud|volumebar|volumeui'),
 ('Home-Balken',r'homebar|homeindicator|grabber'),
 ('Startbildschirm',r'atria|homescreenlayout|homelayout'),
 ('Dynamic Island',r'islandnotify|notifyisland|islandnotif|notitoisland|bannerisland'),
 ('App-Umschalter',r'grid.*switcher|switcher.*grid'),
 ('Badges ausblenden',r'nobadge|hidebadge'),
 ('App-Badges',r'colorbadge|badgetint|badge tint|0xbadge|badgeomizer|rainbowbadge'),
 ('Nachrichtenrückruf',r'antirevoke|norecall|antirecall'),
 ('Bildrate',r'120hz|120fps|perf120|promotion'),
 ('Home-Bildschirm-Effekte',r'gravitation|gravity'),
 ('Kontrollzentrum',r'cc18|controlcenter18|legacycc|control center ios 18'),
 ('Always-On-Display',r'alwaysondisplay|\baod\b'),
 ('Sperrbildschirmuhr',r'lockclock|flexclock|lsclock|locktime'),
 ('Wetter',r'weather'),
 ('Schwebende Figur',r'pixelpet|whalepet|desktop.pet|shimeji'),
]
def clean(value, size=120):
    if not isinstance(value,(str,int,float)) or isinstance(value,bool): return ''
    return ' '.join(re.sub('[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]',' ',str(value)).split())[:size]

def address(s):
    if not isinstance(s,str) or len(s)>750 or not re.fullmatch(r'https://[A-Za-z0-9.-]+/[A-Za-z0-9._%/+@~()=-]+',s): return False
    p=url.urlsplit(s)
    host=p.hostname or ''
    if host not in EXTERNAL | {RAW} and not re.fullmatch(r'[a-z0-9-]+\.github\.io',host): return False
    path=url.unquote(p.path)
    if any(x in ('.','..') for x in path.split('/')) or '\\' in path or '%' in path or '?' in path: return False
    if host==RAW and len(path.split('/'))<5: return False
    return 'mattisklein/jinsb-atlas/' not in path.lower() and 'mattisklein.github.io/jinsb-atlas/' not in s.lower()

def resolve(feed, path):
    if not isinstance(path,str) or not path or len(path)>750 or path.startswith('//'): return ''
    try: dest=url.urljoin(feed,path)
    except ValueError: return ''
    return dest if address(dest) else ''

class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def download(link,limit,kind):
    if not address(link): return b''
    try:
        req=http.Request(link,headers={'User-Agent':'JinSB-Atlas/1.0 (metadata sync)'})
        with http.build_opener(NoRedirect).open(req, timeout=14) as res:
            data=res.read(limit+1)
            if res.status==200 and len(data)<=limit: return data
    except (OSError,ValueError,HTTPException): pass
    return b''

def parse(data):
    try:
        j=json.loads(data)
        if isinstance(j,dict): return j
    except (ValueError,TypeError,RecursionError): pass
    return {}

def manifest(feed):
    j=parse(download(feed, 12*1024*1024,'man'))
    ps=j.get('packages')
    if not isinstance(ps,list) or len(ps)>4000: return None
    valid=[p for p in ps if isinstance(p,dict) and ID.fullmatch(clean(p.get('id'))) and clean(p.get('version'))]
    return valid or None

def ver(s):
    return [(0,int(x)) if x.isascii() and x.isdigit() else (1,x) for x in re.findall(r'[0-9]+|[^0-9]+',s[:96])]

def image(data):
    return data.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff',b'GIF8')) or (data[:4]==b'RIFF' and data[8:12]==b'WEBP')

def topic(p):
    i=p['id'].lower()
    if 'snowboard.jinsb' in i: return ''
    terms=[i.rsplit('.',1)[-1],p['name'].lower()]
    if i in {'com.jbjfnb666.batterybuddy','com.houdini27.drift','io.github.justaiden9.drift'}: return i
    if i in {'com.skylo.batterybuddy','com.port.batteryface'}: return 'Akku-Gesicht'
    if 'glassisland' in i: return 'Island-Glas'
    if 'doubletaplock' in i: return 'Doppeltipp zum Sperren'
    if 'paddock' in i: return 'Schwebendes Dock'
    if 'popoutbezel' in i: return 'PopoutBezel'
    if 'appdata' in i: return 'AppData'
    if 'mattisklein.seconds' in i: return 'Sekundenanzeige'
    if 'cask' in i: return 'Cask'
    if re.search('locktimeout|lockscreen.?timeout|lowbattery|weatherprobe|hideclock|lockbattery|lsseconds|cc.*label|nodockdots|labelbadge',i): return ''
    for group,pattern in TOPICS:
        if re.search(pattern,' '.join(terms)): return group
    return ''

def symbol(p):
    s=(p['name']+' '+p['id']+' '+p['section']).lower()
    for icon,pattern in [('clock','clock|time|seconds|uhr'),('battery','battery|batterie|akku'),
                         ('music','song|music|lyric|audio|sound'),('lock','lock|sperr'),
                         ('grid','dock|icon|home|folder|appdata|grid'),('status','status|island|hud|wifi|network')]:
        if re.search(pattern,s): return icon
    return 'app' if p.get('app') else 'tweak'

def entry(feed,p,old):
    i=clean(p['id'])
    if i.startswith('io.github.mattisklein.') and feed!=SELF: return None
    v=clean(p['version'],96)
    f=resolve(feed,p.get('file'))
    h=clean(p.get('sha256')).lower()
    if not f or (h and not HEX.fullmatch(h)):return None
    if old:
        if old['origin']!=feed: return None
        if ver(v)<=ver(old['version']): return old
    if RISK.search(' '.join(clean(p.get(k),1200) for k in ('id','name','description'))):return None
    raw=download(f,LIMIT,'files')
    if not raw or len(raw)>LIMIT: return None
    sha=hashlib.sha256(raw).hexdigest()
    if h and h!=sha: return None
    package=parse(raw)
    if 'origin' in package:return None
    if not isinstance(package.get('script'),str) or not package['script'].strip(): return None
    if package.get('id',i)!=i or clean(package.get('version',v))!=v: return None
    if 'source' in package and package['source']!=feed:return None
    name=clean(p.get('name'),85) or i
    author=clean(p.get('author') or package.get('author'),72) or url.urlsplit(feed).path.split('/')[1]
    result=dict(id=i,name=name,version=v,author=author,section=clean(p.get('section'),55) or 'Tweaks',file=f,sha256=sha,origin=feed)
    for k in ['app','only']:
        goal=clean(package.get(k) or p.get(k),150)
        if goal and (k=='app' and not re.fullmatch('[a-zA-Z0-9._-]{1,150}',goal) or k=='only' and goal not in ('bar','duo')):return None
        if k in p and k in package and p[k]!=package[k]:return None
        if goal:result[k]=goal
        if old and old.get(k)!=result.get(k): return None
    icon=resolve(feed,p.get('icon'))
    if icon and image(download(icon,2*LIMIT,'icons')):
        result['icon']=icon
    else: result['icon']='icons/'+symbol(result)+'.png'
    return result

# Only reviewed, ID-specific names may reach JinSB. Translated upstream
# labels remain available to the reviewer in pending.json, never as defaults.
def valid_label(value,sections):
    if not isinstance(value,list) or len(value)!=2:return False
    name,section=value
    if not isinstance(section,str) or section not in sections:return False
    if not isinstance(name,str) or not name or clean(name,85)!=name:return False
    if not re.fullmatch(r'[ -~×·•’–—]+',name) or not re.search('[a-zA-Z0-9]',name):return False
    # ASCII alone is not a language test. Reject known untranslated labels
    # as well as common localized suffixes, even if they have no accents.
    return not re.search(r'(?i)\b(?:atajos|silencio|activador|captura silenciosa|cerrar todo|heure et date|horloge|trong|tieng viet|zh-cn|zh-tw)\b',name)

def english_labels(intake):
    allowed=set(load('sections.json',[]))
    labels=load('english.json',{})
    for i,value in labels.items():
        if not ID.fullmatch(i) or not valid_label(value,allowed):
            raise ValueError(f'Invalid English metadata for {i}')
    for i,value in intake.get('english',{}).items():
        if i not in labels and ID.fullmatch(i) and valid_label(value,allowed):
            labels[i]=value
    return labels

def present(rows,de,labels):
    # This applies to every row, including cached releases and failed fetches.
    # Variant references must use the final titles, too.
    for p in rows:
        p['name'],p['section']=labels[p['id']]
    describe(rows,de)
    rows.sort(key=lambda p:(p['name'].casefold(),p['id']))

def describe(rows,de):
    grouped=collections.defaultdict(list)
    counts=collections.Counter(de[p['id']] for p in rows)
    for p in rows:
        category=topic(p)
        key=category or ''.join(c for c in p['name'].lower() if c.isalnum())
        if not category and counts[de[p['id']]]>1:key=de[p['id']]
        if key:
            target=p.get('app','') if key!='AppData' else ''
            grouped[(key,target)].append(p)
    for p in rows:
        p['description']=de[p['id']]
    for group in grouped.values():
        group.sort(key=lambda p:p["id"])
        if len(group)<2:continue
        for p in group:
            rest=[q for q in group if q['id']!=p['id']]
            examples=[]
            for q in sorted(rest,key=lambda x:(x['author']==p['author'],x['name'].casefold())):
                label=q['name']
                if len(label)>37:
                    label=re.split(r'[（(·]',label)[0].strip()
                    if len(label)>37:label=label[:36].rstrip()+'…'
                if label==p['name'] or sum(q['name']==other['name'] for other in group)>1:
                    creator=re.split(r'[（(·,、/|]',q['author'])[0].strip()[:22] or q['id'].split('.')[0]
                    # Keep attribution intact in 'author'. In German text, use
                    # the package ID to disambiguate non-Latin creator names.
                    if not creator.isascii():
                        creator=q['id']
                    label+=' ('+creator+')'
                if label not in examples:examples.append(label)
                if len(examples)==2: break
            info='Eine ähnliche Variante' if len(rest)==1 else f'{len(rest)} ähnliche Varianten'
            p['description']+=' '+info+(' wie ' if len(rest)>2 else ' · ')+' und '.join(examples)+'.'

def build(feeds,de,previous,complete,labels,retired=None):
    # Refresh the pinned providers first. A failed request never elects a new provider.
    old={p['id']:p for p in previous}
    if set(old)-set(labels):
        raise ValueError('Missing approved English metadata for published packages')
    retired=retired or {}
    pins={p['origin'] for p in previous}
    selected=[u for u in feeds if complete or u in pins]
    candidates=collections.defaultdict(list)
    unreadable=set()
    seen=set()
    pending={}
    with cf.ThreadPoolExecutor(12) as pool:
        for feed,ps in zip(selected,pool.map(manifest,selected)):
            if ps is None:
                unreadable.add(feed)
                continue
            for p in ps:
                i=clean(p['id'])
                if i in retired and feed!=retired[i]['origin']:continue
                if i in old and feed==old[i]['origin'] and not resolve(feed,p.get('file')):
                    unreadable.add(feed)
                    continue
                if i.startswith('io.github.mattisklein.') and feed!=SELF:continue
                if de.get(i)=='SKIP':continue
                if not resolve(feed,p.get('file')):continue
                if i in old and feed!=old[i]['origin']:continue
                if not de.get(i) or i not in labels:
                    pending.setdefault(i,dict(origin=feed,name=clean(p.get('name')),section=clean(p.get('section')),summary=clean(p.get('description'),420)))
                    continue
                candidates[i].append((feed,p))
                seen.add(i)
        def pick(i):
            prev=old.get(i)
            options=candidates[i]
            first=options[0][0]
            options.sort(key=lambda t:(t[0]==first,ver(clean(t[1].get('version')))),reverse=True)
            for u,p in options:
                result=entry(u,p,prev)
                if result and i in retired:
                    last=retired[i]
                    if any(last.get(k)!=result.get(k) for k in ('app','only')):continue
                    if ver(result['version'])<ver(last['version']):continue
                    if ver(result['version'])==ver(last['version']) and last['sha256']!=result['sha256']:continue
                if result:return result
            return prev
        rows=[p for p in pool.map(pick,sorted(candidates)) if p]
    # Do not destroy the live catalogue because of an outage or incomplete upstream response.
    if selected and len(unreadable)>max(3,len(selected)*0.35):raise RuntimeError('Too many providers unreachable')
    for i,p in old.items():
        if i not in seen and p['origin'] in unreadable and de.get(i) not in ('SKIP',None):
            rows.append(p)
    if previous and len(rows)<len(previous)*0.92:raise RuntimeError('Large drop in package count')
    present(rows,de,labels)
    return rows,pending,unreadable

def load(name,default):
    return json.loads(Path(name).read_text('utf-8')) if Path(name).exists() else default

def save(name,obj,compact=False):
    if compact:
        text=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    else:
        text=json.dumps(obj,ensure_ascii=False,indent=2)
    if len(text.encode())>8*1024*1024: raise ValueError('Catalog size guard')
    path=Path(name)
    path.with_suffix('.tmp').write_text(text+'\n',encoding='utf-8')
    path.with_suffix('.tmp').replace(path)

def additions(log,rows,now):
    pkgs={p['id']:p['name'] for p in rows}
    feeds=sorted({p['origin'] for p in rows})
    if not log: return dict(ids=sorted(pkgs),origins=feeds,events=[])
    for event in log['events']:
        for i in event['packages']:
            if i in pkgs:event['packages'][i]=pkgs[i]
    new=sorted(set(pkgs)-set(log['ids']))
    providers=sorted(set(feeds)-set(log['origins']))
    if new or providers:
        log['events'].append(dict(at=now,packages={i:pkgs[i] for i in new},sources=providers))
        log['events']=log['events'][-120:]
        log['ids']=sorted(set(log['ids'])|set(pkgs))
        log['origins']=sorted(set(log['origins'])|set(feeds))
    return log

def run(full=False):
    intake=load('intake.json',{})
    initial=Path('sources.txt').read_text('utf-8').splitlines()+intake.get('sources',[])
    feeds=list(dict.fromkeys(u for u in initial if address(u) and u.endswith('.json')))
    de=load('de.json',{})
    for i,s in intake.get('de',{}).items():
        if i not in de and ID.fullmatch(i) and isinstance(s,str) and 2<len(clean(s,301))<=300:
            de[i]=clean(s,300)
    old=load('repo.json',{}).get('packages',[])
    full=full or not old
    if full and '--discover' in sys.argv:
        from discover import search
        candidates=search(feeds)
        feeds.extend(candidates)
    log=load('history.json',None)
    retired=(log or {}).get('retired',{})
    labels=english_labels(intake)
    rows,pending,failed=build(feeds,de,old,full,labels,retired)
    if not rows:raise RuntimeError('Empty catalog')
    providers={p['origin'] for p in rows}
    catalog=dict(name='Atlas · JinSB',description=f'{len(rows)} Tweaks aus {len(providers)} Quellen · Deutsche Beschreibungen und Originaldownloads. Fremde Skripte wurden nicht ausgeführt oder auf Sicherheit geprüft.',icon='icons/atlas.png',packages=rows)
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    save('repo.json',catalog,True)
    log=additions(log,rows,now)
    ids={p['id'] for p in rows}
    for p in old:
        if p['id'] not in ids:
            retired[p['id']]={k:p[k] for k in ('origin','version','sha256','app','only') if k in p}
    if retired:
        log['retired']={i:v for i,v in retired.items() if i not in ids}
    save('history.json',log)
    queue=load('pending.json',{})
    queue={k:v for k,v in queue.items() if de.get(k)!='SKIP' and (not de.get(k) or k not in labels) and
           (v['origin'] in failed or (not full and v['origin'] not in {p['origin'] for p in old}))}
    queue.update(pending)
    save('pending.json',dict(sorted(queue.items())))
    if full:
        added=[u for u in feeds if u not in initial and u not in failed and any(x['origin']==u for x in rows+list(queue.values()))]
        if added:
            with Path('sources.txt').open('a',encoding='utf-8') as f:f.write(''.join(u+'\n' for u in added))
    print(len(rows),'packages,',len(providers),'origins,',len(failed),'unavailable sources,',len(pending),'untranslated candidates')
    return rows

if __name__=='__main__':run('--full' in sys.argv)
