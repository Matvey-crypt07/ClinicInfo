"""Сводка филиала. Коды из CSV используются только на время подсчёта."""
import csv
import hashlib
import io
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from core import ROOT, MAIN, safe_text
from catalog import save_json

SUMMARY = ['Месяц','Врач','Специальность','Люди','Приёмы']
EVENTS = ['Месяц','Врач','Специальность','Код визита','Код посетителя']
LIMIT = 10_000_000


def roster(name, address):
    directory = json.loads((ROOT/'doctors.json').read_text('utf-8'))
    branch = directory.get(address)
    if branch and branch['name'] == name:
        return [[n,s,None,None,url] for n,s,url in branch['doctors']]
    return []


def demo():
    return [[f'Специалист {i:02}', s, p, v, ''] for i,(s,p,v) in enumerate([
        ('Терапевт',84,112), ('Невролог',63,78), ('Кардиолог',52,69),
        ('Офтальмолог',46,55), ('Хирург',34,42)],1)]


def check(rows):
    if not 1 <= len(rows) <= 5000:
        raise ValueError('Нужно от 1 до 5000 врачей за один месяц.')
    for name, spec, people, count, _ in rows:
        if not (isinstance(name,str) and isinstance(spec,str) and name.strip() and spec.strip()
                and len(name)<=140 and len(spec)<=160):
            raise ValueError('Проверьте имя и специальность врача.')
        if type(count)!=int or not 0 <= count <= LIMIT:
            raise ValueError('Некорректное число приёмов.')
        if people is not None and (type(people)!=int or not 0<=people<=count or (people==0 and count)):
            raise ValueError('Число людей должно соответствовать числу приёмов.')
    if sum(r[3] for r in rows)>LIMIT:
        raise ValueError('Превышено ограничение в 10 млн приёмов.')
    return rows


def number(text, line):
    if not re.fullmatch(r'[0-9]{1,8}',text):
        raise ValueError(f'Строка {line}. Нужно целое неотрицательное число.')
    return int(text)


def read_csv(path, active=None):
    """Один филиал, один месяц. Импорт всегда заменяет сводку целиком."""
    with open(path,'rb') as f:
        data = f.read(8*1024*1024+1)
    if len(data)>8*1024*1024:
        raise ValueError('Максимальный размер файла — 8 МБ.')
    try:
        text=data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text=data.decode('cp1251')
    lines=io.StringIO(text,newline='')
    first=lines.readline()
    delim=max(';\t,',key=first.count)
    reader=csv.reader(lines, delimiter=delim, strict=True)
    titles=[v.strip().lower().replace('ё','е') for v in next(csv.reader([first],delimiter=delim),[])]
    titles=[{'фио врача':'врач','посещения':'приемы','пациенты':'люди','посетители':'люди'}.get(t,t) for t in titles]
    base={'врач','специальность'}
    keys=set(titles)
    event='код визита' in keys
    required=base|({'код визита','код посетителя'} if event else {'приемы'})
    allowed=required|{'месяц'}| (set() if event else {'люди'})
    if not required<=keys<=allowed or len(keys)!=len(titles):
        raise ValueError('Проверьте названия столбцов по шаблону. Не добавляйте личные данные пациентов.')
    groups={}
    visitors=defaultdict(set)
    ids={}
    period=active
    skipped=0
    for i,values in enumerate(reader,2):
        if not any(x.strip() for x in values):
            continue
        if len(values)!=len(titles):
            raise ValueError(f'Строка {i}. Проверьте разделители.')
        row=dict(zip(titles,(v.strip() for v in values)))
        m=row.get('месяц') or active or date.today().strftime('%Y-%m')
        if not re.fullmatch(r'(?:19[0-9]{2}|[2-9][0-9]{3})-(?:0[1-9]|1[0-2])',m):
            raise ValueError(f'Строка {i}. Запишите месяц в формате ГГГГ-ММ.')
        if period and m!=period:
            raise ValueError(f'Строка {i}. Для одного журнала нужен один месяц ({period}).')
        period=m
        name=' '.join(row['врач'].split())
        spec=' '.join(row['специальность'].split())
        key=name.casefold()
        if event:
            v,u=row['код визита'],row['код посетителя']
            if not all(re.fullmatch(r'[A-Za-z0-9_-]{1,64}',x) for x in (v,u)):
                raise ValueError(f'Строка {i}. Нужны условные коды из цифр и латинских букв.')
            signature=(key,spec.casefold(),u)
            if v in ids:
                if ids[v]!=signature:
                    raise ValueError(f'Строка {i}. Код визита уже использован для другой записи.')
                skipped+=1
                continue
            ids[v]=signature
            record=groups.setdefault(key,[name,spec,0,0,''])
            if record[1].casefold()!=spec.casefold():
                raise ValueError('Для однофамильцев добавьте уникальный код к имени врача.')
            visitors[key].add(u)
            record[2]=len(visitors[key])
            record[3]+=1
        else:
            if key in groups:
                raise ValueError(f'Строка {i}. В сводке нужна одна строка на врача.')
            groups[key]=[name,spec,number(row['люди'],i) if row.get('люди') else None,
                         number(row['приемы'],i),'']
    return period,check(list(groups.values())),skipped


def template(path, period, public, events=False):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(EVENTS if events else SUMMARY)
        if events:
            return
        for name,spec,*_ in public or [['','']]:
            writer.writerow([period,safe_text(name),safe_text(spec),'',''])


def branch(core, name, addr, cid=None):
    if not MAIN.exists():
        return None, None
    month,_,rows=core.view(name=name)
    found=[r for r in rows if r[2]==addr and (cid is None or str(cid)==r[0])]
    if len(found)>1:
        raise ValueError('Несколько совпадений. Выберите строку в журнале.')
    return month,found[0] if found else None


def detail_path(month, record):
    key=json.dumps([month,*map(str,record)],ensure_ascii=False).encode()
    return Path('visits')/(hashlib.sha256(key).hexdigest()+'.json')


def read_saved(month, record):
    if not record:
        return None
    path=detail_path(month,record)
    if not path.is_file():
        return None
    try:
        obj=json.loads(path.read_text('utf-8'))
        rows=check(obj['rows'])
        if (len(rows)!=int(record[4]) or sum(r[3] for r in rows)!=int(record[5])
            or obj['mode'] not in ('csv','demo','counter')):
            return None
        return obj['mode'],rows
    except (ValueError,TypeError,KeyError,OSError):
        return None


def save_report(core, month, name, addr, owner, rows, mode, old):
    """Проверяем согласованность с текущим журналом и готовим детали до записи в ядро."""
    check(rows)
    period,match=branch(core,name,addr,old[0] if old else None)
    if (period and period!=month) or old!=match:
        raise ValueError('Журнал изменился. Откройте список заново.')
    if not owner:
        raise ValueError('Выберите форму собственности.')
    if not period:
        core.request('new',month,'no')
    cid=old[0] if old else core.request('suggest',name,addr).split('\t')[1]
    if not cid:
        raise ValueError('Исчерпан диапазон номеров записей.')
    record=[cid,name,addr,str(owner),str(len(rows)),str(sum(r[3] for r in rows))]
    dest=detail_path(month,record)
    dest.parent.mkdir(exist_ok=True,mode=0o700)
    previous=json.loads(dest.read_text('utf-8')) if dest.exists() else None
    save_json(dest,{'mode':mode,'rows':[[n,s,p,v,''] for n,s,p,v,_ in rows]})
    try:
        core.request('edit' if old else 'add',*record)
    except Exception:
        if previous is not None:
            save_json(dest,previous)
        else:
            dest.unlink(missing_ok=True)
        raise
    return record
