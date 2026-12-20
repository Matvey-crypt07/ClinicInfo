"""Публичные данные. В запрос не попадают поля журнала и пароль."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from pathlib import Path
from datetime import datetime
import os
import tempfile

URL = 'https://overpass.private.coffee/api/interpreter'
BOXES = {'Новосибирск': '54.78,82.73,55.22,83.24',
         'Барнаул': '53.24,83.57,53.44,83.87',
         'Томск': '56.39,84.86,56.59,85.12'}
LIMIT = 8 * 1024 * 1024


def builtin(city='Новосибирск'):
    data = Path(__file__).with_name('catalog.json')
    return [row for row in json.loads(data.read_text(encoding='utf-8')) if row[1].startswith(city+',')]


def parse(payload, city):
    data = json.loads(payload)
    if not isinstance(data, dict) or data.get('remark') or not isinstance(data.get('elements'), list):
        raise ValueError('Неполный ответ сервера')
    found = {}
    for item in data['elements']:
        if not isinstance(item, dict):
            continue
        tag, kind, oid = item.get('tags'), item.get('type'), item.get('id')
        if not isinstance(tag, dict) or kind not in ('node', 'way', 'relation') or type(oid) != int:
            continue
        def get(key):
            value = tag.get(key)
            return ' '.join(value.split()) if isinstance(value, str) else ''
        name = get('name:ru') or get('name')
        addr = get('addr:full')
        street = get('addr:street') or get('addr:place')
        if not addr and street and get('addr:housenumber'):
            addr = ', '.join([get('addr:city') or city, street, get('addr:housenumber')])
        if not name or not addr or '|' in name + addr:
            continue
        if len(name.encode()) > 127 or len(addr.encode()) > 191:
            continue
        own = {'private': 2, 'government': 1, 'state': 1}.get(get('ownership'), 0)
        source = f'https://www.openstreetmap.org/{kind}/{oid}'
        found[(name.casefold(), addr.casefold())] = [name, addr, own, source]
    if not found:
        raise ValueError('Нет подходящих записей с полными адресами')
    return [found[key] for key in sorted(found)]


def cache_path(city):
    return Path('osm_' + str(list(BOXES).index(city)) + '.json')


def cached(city):
    data = json.loads(cache_path(city).read_bytes())
    return parse(data['response'], city), data['date']


def refresh(city, fetch=urlopen):
    # Один запрос по команде пользователя. Сначала разбираем ответ, затем меняем кэш.
    bbox = BOXES[city]
    query = ('[out:json][timeout:20];('
             f'nwr["amenity"~"^(clinic|hospital)$"]["name"]({bbox});'
             f'nwr["healthcare"="clinic"]["name"]({bbox}););out tags 1000;')
    request = Request(URL, data=urlencode({'data': query}).encode('ascii'),
                      headers={'User-Agent': 'ClinicInfo/2.0 (desktop educational directory)',
                               'Accept': 'application/json'})
    with fetch(request, timeout=25) as reply:
        raw = reply.read(LIMIT+1)
    if len(raw) > LIMIT:
        raise ValueError('Слишком большой ответ')
    text = raw.decode('utf-8')
    rows = parse(text, city)
    stamp = datetime.now().strftime('%d.%m.%Y %H:%M')
    dest = cache_path(city)
    save_json(dest,{'date':stamp,'response':text})
    return rows, stamp


def save_json(dest, data):
    fd, temp = tempfile.mkstemp(dir=dest.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(temp, dest)
    finally:
        Path(temp).unlink(missing_ok=True)


from html.parser import HTMLParser
import re

CONTACTS = 'https://www.zdravitsa.ru/clinics/'
CONTACTS_CACHE = Path('contacts.json')


class ContactParser(HTMLParser):
    """Соединяет заголовок филиала со следующим адресом на странице сети."""
    def __init__(self):
        super().__init__()
        self.mode = self.name = self.buf = ''
        self.entries = {}

    def handle_starttag(self, tag, attrs):
        if tag != 'div':
            return
        classes = dict(attrs).get('class', '') or ''
        if 'contacts__item-title' in classes.split():
            self.mode, self.buf, self.name = 'name', '', ''
        elif 'contacts__item-address' in classes.split():
            self.mode, self.buf = 'addr', ''

    def handle_data(self, data):
        if self.mode:
            self.buf += data

    def handle_endtag(self, tag):
        if tag != 'div' or not self.mode:
            return
        value = ' '.join(self.buf.split())
        if self.mode == 'name':
            self.name = value
        elif self.name and value:
            title = self.name
            org = re.split(r'\s+на\s+|, ул\.',title,maxsplit=1)[0].strip()
            if 'Здравица' in title or title.startswith('Центр на Державина'):
                org = 'Центр «Здравица»'
            elif org.startswith('Лечебно-диагностический центр «АВИЦЕННА»'):
                org = 'Лечебно-диагностический центр «Авиценна»'
            elif org.startswith('Клиника Эксперт'):
                org = 'Клиника «Эксперт»'
            addr = re.sub(r'^\d{6},\s*|^г\.\s*Новосибирск,\s*','',value)
            addr = re.split(r',\s*(?:\d+ этаж|БЦ |пом\.|Вход )',addr)[0]
            addr = re.sub(r'^г\.\s*Новосибирск,\s*','',addr)
            addr = re.sub(r'Державина\s+28','Державина, 28',addr)
            addr = re.sub(r'ул\.(?=[А-Я])','ул. ',addr)
            address = 'Новосибирск, ' + addr
            own = 2 if org in ('Центр «Здравица»','Лечебно-диагностический центр «Авиценна»') else 0
            if (0 < len(org.encode()) <= 127 and len(address.encode()) <=191 and
                    '|' not in org+address and any(c.isdigit() for c in addr)):
                self.entries[(org.casefold(),address.casefold())] = [org,address,own,CONTACTS]
            self.name = ''
        self.mode = self.buf = ''


# Для каждого города основным источником служит страница медицинской сети.
# OpenStreetMap можно запросить отдельно. Кэш у каждого источника свой.
SITES = {
    'Новосибирск': ('Сайт «Здравицы»', CONTACTS, CONTACTS_CACHE),
    'Барнаул': ('Добрый доктор', 'https://gooddoctors.ru/contacts/', Path('contacts_barnaul.json')),
    'Томск': ('ГК «Здоровье»', 'https://mo-zdorovie.tomsk.ru/contacts/', Path('contacts_tomsk.json')),
}


class BranchParser(HTMLParser):
    """Филиалы из меню «Доброго доктора» и карточек ГК «Здоровье»."""
    def __init__(self, city):
        super().__init__()
        self.city = city
        self.entries = {}
        self.tag = self.buf = self.title = ''

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        classes = (info.get('class') or '').split()
        if self.city == 'Барнаул':
            if tag == 'a' and 'menu__link' in classes and not info.get('href'):
                self.tag, self.buf, self.title = 'a', '', 'КДЦ «Добрый доктор»'
        elif tag == 'a' and 'clinic-card' in classes:
            href = info.get('href') or ''
            if 'zdorovyy-ya' in href:
                self.title = 'Врачебная амбулатория «Здоровый Я»'
            elif 'tsentr-zdorove' in href:
                self.title = 'Медицинский центр «Здоровье»'
            else:
                self.title = 'ГК «Здоровье»'
        elif tag == 'span' and 'clinic-card__address' in classes and self.title:
            self.tag, self.buf = 'span', ''

    def handle_data(self, data):
        if self.tag:
            self.buf += data

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        text = ' '.join(self.buf.split())
        self.tag = self.buf = ''
        if self.city == 'Барнаул':
            if not re.fullmatch(r'[А-ЯЁа-яё .-]+,\s*\d+[\w/-]*', text):
                return
            addr = 'Барнаул, ул. ' + text
        else:
            addr = re.sub(r'^г\.\s*', '', text)
            # У сети есть адреса в других населённых пунктах.
            if not addr.startswith('Томск,') or not any(c.isdigit() for c in addr):
                return
        if len(addr.encode()) <= 191 and '|' not in addr:
            self.entries[(self.title, addr.casefold())] = [self.title, addr, 2, SITES[self.city][1]]
        self.title = ''


def cached_contacts(city='Новосибирск'):
    _, url, path = SITES[city]
    data = json.loads(path.read_bytes())
    rows = data['rows']
    if not isinstance(rows,list) or not rows or not all(
        isinstance(r,list) and len(r)==4 and isinstance(r[0],str) and isinstance(r[1],str)
        and r[1].startswith(city+',') and r[2] in (0,1,2) and r[3]==url for r in rows):
        raise ValueError('Некорректный кэш')
    return rows,str(data['date'])


def refresh_contacts(city='Новосибирск', fetch=urlopen):
    _, url, path = SITES[city]
    req = Request(url,headers={'User-Agent':'ClinicInfo/2.0 educational directory'})
    with fetch(req,timeout=20) as response:
        raw = response.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError('Слишком большой ответ')
    parser = ContactParser() if city=='Новосибирск' else BranchParser(city)
    parser.feed(raw.decode('utf-8'))
    parser.close()
    rows = list(parser.entries.values())
    if not rows:
        raise ValueError('Не найдены названия и адреса')
    stamp = datetime.now().strftime('%d.%m.%Y %H:%M')
    save_json(path,{'date':stamp,'rows':rows})
    return rows,stamp
