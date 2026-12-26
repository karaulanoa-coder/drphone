#!/usr/bin/env python3
"""Публикует следующую статью из очереди _drafts/queue.json.

Переносит _drafts/<slug> в blog/<slug>, убирает noindex, ставит дату публикации,
добавляет карточку в блог и на главную, запись в sitemap.xml.
Запуск: python3 scripts/publish_next.py [--date YYYY-MM-DD]
"""
import json, os, re, shutil, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]
HOME_MAX = 9  # сколько карточек держим на главной


# ссылки на ещё не вышедшие статьи хранятся как маркеры и превращаются в ссылки при публикации
#   <!--pl:slug|href-->текст<!--/pl-->     — ссылка внутри текста
#   <!--pli:slug|href|заголовок-->         — пункт списка «Читайте также»
def resolve_links():
    published = {d for d in os.listdir("blog") if os.path.isfile(f"blog/{d}/index.html")}
    def inline(m):
        return f'<a href="{m.group(2)}">{m.group(3)}</a>' if m.group(1) in published else m.group(0)
    def item(m):
        return f'<li><a href="{m.group(2)}">{m.group(3)}</a></li>' if m.group(1) in published else m.group(0)
    files = [f"blog/{d}/index.html" for d in published] + [f"_drafts/{d}/index.html" for d in os.listdir("_drafts") if os.path.isdir(f"_drafts/{d}")]
    for p in files:
        t = open(p, encoding="utf-8").read()
        n = re.sub(r"<!--pl:([a-z0-9-]+)\|([^>]*?)-->(.*?)<!--/pl-->", inline, t, flags=re.S)
        n = re.sub(r"<!--pli:([a-z0-9-]+)\|([^|]*?)\|([^>]*?)-->", item, n)
        if n != t:
            open(p, "w", encoding="utf-8").write(n)

today = date.today()
if "--date" in sys.argv:
    today = date.fromisoformat(sys.argv[sys.argv.index("--date") + 1])
iso = today.isoformat()

if "--relink-only" in sys.argv:
    resolve_links()
    sys.exit(0)

queue = json.load(open("_drafts/queue.json", encoding="utf-8"))
if not queue:
    print("Очередь пуста")
    sys.exit(0)
a = queue.pop(0)
slug = a["slug"]

# 1. переносим статью и правим метаданные
shutil.move(f"_drafts/{slug}", f"blog/{slug}")
p = f"blog/{slug}/index.html"
t = open(p, encoding="utf-8").read()
t = t.replace('<meta name="robots" content="noindex">\n', "")
t = re.sub(r'"datePublished": "[^"]+"', f'"datePublished": "{iso}"', t)
t = re.sub(r'"dateModified": "[^"]+"', f'"dateModified": "{iso}"', t)
t = re.sub(r"Обновлено: [а-я]+ \d{4}", f"Обновлено: {MONTHS[today.month - 1]} {today.year}", t)
open(p, "w", encoding="utf-8").write(t)

resolve_links()

# 2. карточки
def card(prefix):
    return (f'      <a class="post" href="{prefix}{slug}/">\n'
            f'        <img class="post-img" src="{prefix}{slug}/{a["img"]}" alt="{a["alt"]}" width="1600" height="900" loading="lazy">\n'
            f'        <span class="cat">{a["cat"]}</span>\n'
            f'        <h3>{a["title"]}</h3>\n'
            f'        <p>{a["card"]}</p>\n'
            f'        <span class="more">Читать →</span>\n'
            f'      </a>\n')

# блог: новая сверху
t = open("blog/index.html", encoding="utf-8").read()
m = re.search(r'      <a class="post" href="', t)
t = t[:m.start()] + card("") + t[m.start():]
open("blog/index.html", "w", encoding="utf-8").write(t)

# главная: новая сверху, лишние снизу убираем (в блоге они остаются)
t = open("index.html", encoding="utf-8").read()
s = t.index('id="blog"')
e = t.index("</section>", s)
block = t[s:e]
m = re.search(r'      <a class="post" href="blog/', block)
block = block[:m.start()] + card("blog/") + block[m.start():]
cards = re.findall(r'      <a class="post" href="blog/.*?</a>\n', block, flags=re.S)
for old in cards[HOME_MAX:]:
    block = block.replace(old, "")
t = t[:s] + block + t[e:]
open("index.html", "w", encoding="utf-8").write(t)

# 3. sitemap
t = open("sitemap.xml", encoding="utf-8").read()
new = f"  <url><loc>https://drphone-mrpl.ru/blog/{slug}/</loc><lastmod>{iso}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n"
anchor = '  <url><loc>https://drphone-mrpl.ru/blog/zamena-razema-zaryadki/</loc>'
t = t.replace(anchor, new + anchor, 1)
t = re.sub(r"(<loc>https://drphone-mrpl.ru/blog/</loc><lastmod>)[^<]+", rf"\g<1>{iso}", t)
t = re.sub(r"(<loc>https://drphone-mrpl.ru/</loc><lastmod>)[^<]+", rf"\g<1>{iso}", t)
open("sitemap.xml", "w", encoding="utf-8").write(t)

json.dump(queue, open("_drafts/queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"Опубликовано: {slug}; в очереди осталось {len(queue)}")
