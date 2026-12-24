"""Build a self-contained reader. The only included information is from published articles."""
from pathlib import Path
from html import escape
from urllib.parse import urlsplit
import json, datetime, re, sys

def e(v):
    return escape(str(v),quote=True)

def url(raw):
    parsed=urlsplit(raw)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Expected a public HTTPS source')
    return e(raw)

def validate(ed):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',ed['date']) or not 3<=len(ed['items'])<=8:
        raise ValueError('Incomplete edition')
    datetime.date.fromisoformat(ed['date'])
    for a in ed['items']:
        url(a['url'])
        for k in ('title','author','original','topic','source','kind','summary','reason'):
            if not isinstance(a[k],str) or not a[k].strip():
                raise ValueError('Missing metadata')
        r=a['reading']
        if len(r['sections'])<2 or any(not s['title'].strip() or not s['text'].strip() for s in r['sections']):
            raise ValueError('Incomplete reading')
        if r.get('translation'): url(r['license'])
    return ed

def render(editions):
    out=Path('portable/dist')
    out.mkdir(parents=True,exist_ok=True)
    images=json.loads(Path('images.json').read_text())
    figures={'【图一】':('graham','Loudacris','3.0'),'【图二】':('argument_hierarchy','Scott Alexander','4.0'),'【图三】':('fractal_disagreement','Scott Alexander','4.0')}
    cards,stories,dates=[],[],[]
    seen=set()
    for ed in sorted(editions,key=lambda x:x['date'],reverse=True):
        validate(ed)
        date=ed['date']
        if date in seen: raise ValueError('Duplicate edition')
        seen.add(date)
        d=datetime.date.fromisoformat(date)
        dates.append(f'<option value="{date}">{d.year} 年 {d.month} 月 {d.day} 日</option>')
        for j,a in enumerate(ed['items'],1):
            aid='r'+date.replace('-','')+'-'+str(j)
            r=a['reading']
            name=e(a['title'])
            full=bool(r.get('translation'))
            label='读中文全译' if full else '读中文导读'
            kicker=e(a['topic']+' · '+a['kind'])
            author=e(' · '.join(dict.fromkeys(x for x in [a['author'],a['source']] if x)))
            meta=author+(' · '+e(a['date']) if a.get('date') else '')
            save=f'<button class="enhance" data-save="{aid}">收藏</button>'
            cards.append(f'''<section class="card" data-id="{aid}" data-topic="{e(a['topic'])}" data-date="{date}">
<p class="kicker">{kicker}</p><h3><a href="#{aid}">{name}</a></h3><p class="meta">{author} · 选于 {date}</p>
<p class="excerpt">{e(a['summary'])}</p><div class="options"><a class="primary" href="#{aid}">{label}</a>{save}</div></section>''')
            story=[f'''<article id="{aid}">
<div class="tools"><a href="#home" class="back">返回目录</a><button class="size enhance">大字</button>{save}<button class="share" hidden>分享本篇</button></div>
<p class="kicker">{kicker} · {date}</p><h2>{e(r.get('title',a['title']))}</h2><p class="meta">{meta}</p>
<p class="original" lang="en">{e(a['original'])}</p>
<div class="jump"><a href="#{aid}_summary">摘要</a><a href="#{aid}_guide">理解与导读</a>''']
            if full:story.append(f'<a href="#{aid}_translation">中文全译</a>')
            story.append(f'''</div><h3 id="{aid}_summary">摘要</h3><p>{e(r.get('summary',a['summary']))}</p>
<p class="note"><b>选读理由</b>{e(a['reason'])}</p><h3 id="{aid}_guide">理解与导读</h3>''')
            for s in r['sections']:
                story.append(f'<h4>{e(s["title"])}</h4>')
                for para in s['text'].split('\n\n'):
                    if para.strip():story.append('<p>'+e(para)+'</p>')
            if full:
                story.append(f'<section class="translation"><h3 id="{aid}_translation">中文全译</h3>')
                feature='slatestarcodex.com/2018/05/08/varieties-of-argumentative-experience/' in a['url']
                if feature:story.append('<p class="small">译者注　依据英文正文翻译。原图附中文说明，第三方推文采用转述。争议性例句为作者用于分析辩论方式的材料。</p>')
                for paragraph in re.split(r'\n\n+',r['translation']):
                    p=e(paragraph)
                    if paragraph.startswith('# '):
                        story.append('<h4>'+p[2:]+'</h4>')
                    elif feature and paragraph[:4] in figures:
                        fig,credit,v=figures[paragraph[:4]]
                        story.append(f'<figure><img src="{images[fig]}" alt="{p}"><figcaption>{p}　<a href="https://creativecommons.org/licenses/by/{v}/" rel="noreferrer noopener">{credit} · CC BY {v}</a></figcaption></figure>')
                    elif p.strip():story.append('<p>'+p+'</p>')
                story.append('</section>')
            story.append(f'''<footer><p class="meta">{author} · {e(a['original'])}</p>
<a href="{url(a['url'])}" target="_blank" rel="noopener noreferrer">{e(a.get('linkLabel') or '查看原文')}</a>''')
            if full:story.append(f'<a href="{url(r["license"])}" target="_blank" rel="noopener noreferrer">原作授权与使用说明</a>')
            story.append('<a href="#home">返回目录</a></footer></article>')
            stories.append('\n'.join(story))
    if not stories:raise ValueError('Empty issue list')
    values={'COVER':images['opening-cover'],'DATES':'\n'.join(dates),'CARDS':'\n'.join(cards),'STORIES':'\n'.join(stories)}
    html=re.sub('__(COVER|DATES|CARDS|STORIES)__',lambda m:values[m[1]],Path('reader.html').read_text())
    (out/'index.html').write_text(html)
    print(f'{len(dates)} editions, {len(stories)} stories, {len(html.encode())} bytes')

if __name__=='__main__':
    render(json.loads(Path('archive.json').read_text()))
