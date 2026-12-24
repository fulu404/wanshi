"""Copy new, already public editions at build time. Never use any owner credentials."""
import json, sys, datetime, re
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from build import render, validate

FEED='https://wanshi-reading-room.darkden1.chatgpt.site/api/editions'
def fetch(date=None):
    target=FEED+('?date='+date if date else '')
    with urlopen(Request(target,headers={'Accept':'application/json'}),timeout=20) as res:
        if res.geturl()!=target or res.status!=200 or res.headers.get_content_type()!='application/json':
            raise ValueError('Expected the public JSON endpoint')
        data=json.loads(res.read(3_000_000))
    return data

def pick(item,fields):
    return {k:item[k] for k in fields.split() if isinstance(item.get(k),str)}
def clean(ed):
    output={'date':ed['date'],'items':[]}
    for item in ed['items']:
        article=pick(item,'url date linkLabel title original author topic kind source summary reason')
        r=item['reading']
        article['reading']={**pick(r,'title summary translation license'),
                            'sections':[pick(s,'title text') for s in r['sections']]}
        output['items'].append(article)
    return validate(output)
def merge(current,request,day):
    known={row['date']:row for row in current}
    first=request()
    if first.get('limited') or not first.get('edition') or not first.get('dates'):
        raise ValueError('Archive unavailable')
    dates=first['dates']
    if not all(isinstance(d,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',d) and datetime.date.fromisoformat(d) for d in dates):
        raise ValueError('Invalid dates')
    if first['edition']['date']!=max(dates) or max(dates)<max(known):
        raise ValueError('Source is older than the snapshot')
    for d in sorted(set(dates)-known.keys()):
        if d>day:continue
        response=first if first['edition']['date']==d else request(d)
        if response.get('limited') or response['edition']['date']!=d:
            raise ValueError('Incomplete archive')
        known[d]=clean(response['edition'])
    return [known[k] for k in sorted(known,reverse=True)]

def update(path,request,day,write_page):
    previous=json.loads(path.read_text())
    try:
        updated=merge(previous,request,day)
        write_page(updated)
    except Exception as exc:
        print('::warning::No new issue copied. Using previous complete snapshot. Reason: '+type(exc).__name__,file=sys.stderr)
        write_page(previous)
        return False
    if updated!=previous:
        temp=path.with_suffix('.pending')
        temp.write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n')
        temp.replace(path)
        return True
    return False
if __name__=='__main__':
    today=datetime.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()[:10]
    update(Path('archive.json'),fetch,today,render)
