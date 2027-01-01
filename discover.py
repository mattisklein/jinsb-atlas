"""Look up recently maintained GitHub source indexes. Ignore unrelated links in README files."""
import json
import re
import urllib.request
from urllib.parse import quote
from sync import address, download

def search(known):
    query=quote('jinsb in:name,description,topics archived:false fork:false')
    endpoint='https://api.github.com/search/repositories?q='+query+'&sort=updated&order=desc&per_page=80'
    try:
        req=urllib.request.Request(endpoint,headers={'User-Agent':'JinSB-Atlas/1.0'})
        with urllib.request.urlopen(req,timeout=12) as res:
            repos=json.loads(res.read(2*1024*1024))['items']
    except (OSError,ValueError,KeyError):
        print('GitHub search temporarily unavailable')
        return []
    found=set()
    for repo in repos:
        slug=repo['full_name']
        if not re.fullmatch('[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+',slug) or slug.lower().startswith(('mattisklein/','34306/')):continue
        base='https://raw.githubusercontent.com/'+slug+'/'+repo['default_branch']+'/'
        pages='https://'+slug.replace('/','.github.io/')+'/'
        if any(s.lower().startswith((base.lower(),pages.lower())) for s in known):continue
        if not address(base+'repo.json'):continue
        found.add(base+'repo.json')
        doc=download(base+'README.md',250000,'desc').decode('utf-8','replace')
        for link in re.findall(r'https://[A-Za-z0-9./_-]+\.json',doc):
            if address(link) and link.lower().startswith((base.lower(),pages.lower())) and re.search('/(repo|source|stable(-en)?)\.json$',link):
                found.add(link)
        if len(found)>60:break
    return sorted(found-set(known))
