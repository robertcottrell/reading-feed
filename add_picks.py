#!/usr/bin/env python3
"""Add articles to the feed and rebuild feed.xml, index.html and PICKS.md.

Usage: python3 add_picks.py new.json
new.json is a list of objects with: title, publication, url, author,
date (YYYY-MM-DD, when the article was published), description and
words (approximate length as a whole number, or null if it cannot be judged).
The description should be 50 to 60 words. The length is added to the end of the description, so do not write it there.
Keep new.json outside this folder. Nothing is written if any entry is invalid.
"""
import html, json, re, sys
import xml.etree.ElementTree as E
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime

BASE = 'https://robertcottrell.github.io/reading-feed/'
TITLE = 'Overlooked Reads'
ABOUT = 'Good recent articles from a wide range of publications.'
KEEP = 50
DC, ATOM = 'http://purl.org/dc/elements/1.1/', 'http://www.w3.org/2005/Atom'
h = html.escape
key = lambda u: re.sub(r'^https?://(www\.)?', '', u).split('?')[0].split('#')[0].rstrip('/').lower()

items = []
for i in E.parse('feed.xml').iter('item'):
    pub = parsedate_to_datetime(i.findtext('pubDate'))
    items.append(dict(title=i.findtext('title'), url=i.findtext('guid'), author=i.findtext(f'{{{DC}}}creator'),
                      date=i.findtext(f'{{{DC}}}date') or pub.date().isoformat(), added=pub,
                      description=i.findtext('description')))
picks = open('PICKS.md', encoding='utf-8').read()
seen = {key(u) for u in re.findall(r'\]\((https?://[^)\s]+)\)', picks)}
now = datetime.now(timezone.utc).replace(microsecond=0)
rows = []
for n, a in enumerate(json.load(open(sys.argv[1], encoding='utf-8'))):
    for f in ('title', 'publication', 'url', 'author', 'date', 'description'):
        if not str(a.get(f, '')).strip():
            sys.exit(f'Missing {f}: {a}')
    w = a.get('words')
    if 'words' not in a or (w is not None and (type(w) is not int or not 100 <= w <= 100000)):
        sys.exit(f'words must be a whole number or null: {a["title"]}')
    if not 45 <= len(a['description'].split()) <= 65:
        sys.exit(f'Description must be 50 to 60 words, not {len(a["description"].split())}: {a["title"]}')
    if not re.fullmatch(r'https?://[^\s()<>"]+', a['url']):
        sys.exit(f'Bad link: {a["url"]}')
    if date.fromisoformat(a['date']) > now.date() + timedelta(days=1):
        sys.exit(f'Date is in the future: {a["title"]}')
    if key(a['url']) in seen:
        sys.exit(f'Already picked: {a["url"]}')
    seen.add(key(a['url']))
    length = f' (about {max(100, round(w, -2)):,} words)' if w else ''
    title = f'{a["title"]} ({a["publication"]})'
    items.append(dict(title=title, url=a['url'], author=a['author'], date=a['date'],
                      added=now - timedelta(minutes=n), description=a['description'].strip() + length))
    rows.append(f'- {a["date"]} | [{title}]({a["url"]}) | {a["author"]}\n')
items = sorted(items, key=lambda x: x['added'], reverse=True)[:KEEP]

feed = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:dc="{DC}" xmlns:atom="{ATOM}">
  <channel>
    <title>{h(TITLE)}</title>
    <link>{BASE}</link>
    <atom:link href="{BASE}feed.xml" rel="self" type="application/rss+xml"/>
    <description>{h(ABOUT)}</description>
    <language>en</language>
    <lastBuildDate>{format_datetime(now, usegmt=True)}</lastBuildDate>
'''
page = ''
for x in items:
    feed += f'''    <item>
      <title>{h(x["title"], False)}</title>
      <link>{h(x["url"])}</link>
      <guid isPermaLink="true">{h(x["url"])}</guid>
      <dc:creator>{h(x["author"], False)}</dc:creator>
      <dc:date>{x["date"]}</dc:date>
      <pubDate>{format_datetime(x["added"].astimezone(timezone.utc), usegmt=True)}</pubDate>
      <description>{h(x["description"], False)}</description>
    </item>
'''
    d = date.fromisoformat(x['date'])
    page += f'<li><a href="{h(x["url"])}">{h(x["title"])}</a><br><small>{h(x["author"])}, {d.day} {d:%B %Y}</small><p>{h(x["description"])}</p></li>\n'
feed += '  </channel>\n</rss>\n'
E.fromstring(feed.encode())
old = open('index.html', encoding='utf-8').read()
head = old[:old.index('<h1>')]
open('feed.xml', 'w', encoding='utf-8').write(feed)
open('index.html', 'w', encoding='utf-8').write(
    f'{head}<h1>{h(TITLE)}</h1>\n<p>{h(ABOUT)} <a href="feed.xml">Subscribe to the RSS feed</a>.</p>\n<ul>\n{page}</ul></body></html>\n')
top, _, rest = picks.partition('\n- ')
open('PICKS.md', 'w', encoding='utf-8').write(top + '\n' + ''.join(rows) + ('- ' + rest if rest else ''))
print(f'Added {len(rows)}; feed now has {len(items)}.')
