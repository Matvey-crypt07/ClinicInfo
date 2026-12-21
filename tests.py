"""Проверка с временными файлами. Рабочий журнал пользователя не открывается."""
import json
import io
import csv
import os
import subprocess
import tempfile
from pathlib import Path
import catalog
from core import Core, MAIN, SECOND, ROOT, export_csv


def reject(fn, part=''):
    try:
        fn()
    except (ValueError, OSError) as exc:
        assert part in str(exc), exc
        return
    raise AssertionError('Ошибка не была обнаружена')


def ids(rows):
    return [int(x[0]) for x in rows]


def run(core):
    call = core.request
    pw = 'pass-for-test'
    auth = Path('auth.dat')
    assert call('start') == 'setup'
    reject(lambda: call('setup','123','123'))
    reject(lambda: call('setup',pw,pw+'!'))
    call('setup',pw,pw)
    initial = auth.read_bytes()
    assert len(initial) == 58 and initial[:4] == b'AUT1' and pw.encode() not in initial
    print('К01   OK   Создание пароля, 58 байт')
    call('lock')
    reject(lambda: call('login','incorrect'), 'Неверный')
    reject(core.view, 'войдите')
    reject(lambda: call('private'))
    call('login',pw)
    print('К02   OK   Запрет доступа и повторный вход')
    reject(core.view, 'не найден')
    reject(lambda: call('new','2026-13','no'))
    call('new','2026-11','no')
    assert MAIN.stat().st_size == 13
    assert core.view() == ('2026-11',0,[])
    reject(lambda: call('stats'),'Нет данных')
    rows = [(1,'Альфа',2,10,300),(2,'Бета',1,15,450),(3,'Гамма',2,5,150)]
    for i,name,own,d,v in rows:
        call('add',i,name,f'ул. Учебная, {i}',own,d,v)
    assert call('suggest','','') == '2026-11\t4'
    reject(lambda:call('suggest','Альфа','ул. Учебная, 1'),'уже есть')
    original = MAIN.read_bytes()
    assert len(original) == 1012 and original[:4] == b'CLN1'
    print('К03   OK   Пустой файл 13 байт, три записи 1012 байт')
    assert ids(core.view()[2]) == [1,2,3]
    print('К04   OK   Пустой и заполненный журнал')
    assert ids(core.view(name=' Альфа ')[2]) == [1]
    assert not core.view(name='альфа')[2] and not core.view(name='Дельта')[2]
    print('К06   OK   Точное совпадение, регистр, пропуски')
    assert call('private')=='2' and len(SECOND.read_bytes())==679
    assert MAIN.read_bytes()==original
    print('К07   OK   Две частные клиники, исходный файл неизменен')
    # Сброс доступен в локальном каталоге владельца, без пароля ОС.
    auth_before=auth.read_bytes()
    private_before=SECOND.read_bytes()
    call('lock')
    reject(lambda:call('reset_password','new-pass-test','different'), 'не совпадают')
    reject(lambda:call('reset_password','short','short'), 'Длина')
    assert auth.read_bytes()==auth_before
    reject(core.view,'войдите')
    if os.name != 'nt':
        auth.chmod(0o666)
        reject(lambda:call('reset_password','new-pass-test','new-pass-test'),'владельцу')
        auth.chmod(0o600)
    call('reset_password','new-pass-test','new-pass-test')
    assert auth.read_bytes()!=auth_before and MAIN.read_bytes()==original and SECOND.read_bytes()==private_before
    call('lock')
    reject(lambda:call('login',pw),'Неверный')
    pw='new-pass-test'
    initial=auth.read_bytes()
    call('login',pw)
    print('Восстановление   OK   Новый пароль, старый не подходит, оба журнала сохранены')
    assert ids(core.view(True)[2])==[1,3]
    print('К08   OK   Повторное чтение ID 1 и 3')
    assert ids(core.view(sort=5)[2])==[3,1,2]
    assert ids(core.view(doctors=10)[2])==[1,2]
    assert ids(core.view(form=2,visits=200)[2])==[1]
    for k in range(1,7):
        for desc in [True,False]:
            a = core.view()[2]
            key = lambda x: x[k-1] if k in (2,3) else int(x[k-1])
            assert core.view(sort=k,desc=desc)[2] == sorted(a,key=key,reverse=desc)
    assert MAIN.read_bytes()==original
    print('К09   OK   6 полей в двух направлениях, совместные фильтры')
    assert call('stats')=='30\t900\t30.00'
    call('edit',3,'Гамма','ул. Учебная, 3',2,5,180)
    assert call('stats')=='30\t930\t31.00'
    print('К12   OK   900 / 30 = 30,00 и 930 / 30 = 31,00')
    changed = MAIN.read_bytes()
    reject(lambda:call('new','2026-11','no'),'Подтвердите')
    assert changed==MAIN.read_bytes()
    call('delete',3)
    assert ids(core.view()[2])==[1,2] and core.view(True)[2][1][-1]=='150'
    print('К05   OK   Изменение, отмена замены, удаление, снимок сохранён')
    last = MAIN.read_bytes()
    reject(lambda:call('add',2,'Дубль','Адрес',1,1,0),'Номер записи уже занят')
    reject(lambda:call('add',4,'А','Адрес',1,0,100))
    reject(lambda:call('add',4,'А','Адрес',1,2,-1))
    reject(lambda:call('add',4,'А'*64,'Адрес',1,2,10))
    reject(lambda:call('unknown'))
    reject(lambda:call('delete',10))
    block = Path('clinics.dat.tmp')
    block.mkdir()
    reject(lambda:call('delete',2),'временный')
    block.rmdir()
    assert MAIN.read_bytes()==last
    for bad in [b'bad',last[:-1],last+b'!',last[:8]+b'\x0d'+last[9:]]:
        MAIN.write_bytes(bad)
        reject(core.view)
        assert MAIN.read_bytes()==bad
    MAIN.write_bytes(last)
    auth.write_bytes(b'bad')
    call('lock')
    reject(lambda: call('login',pw),'Повреждён')
    assert auth.read_bytes()==b'bad'
    auth.write_bytes(initial)
    print('К10   OK   Некорректные поля, заголовок, размер, отсутствие файла, отказ записи')
    assert call('start')=='login'
    call('login',pw)
    assert ids(core.view()[2])==[1,2]
    print('К11   OK   Повторный вход, ID 1 и 2')
    call('delete',1)
    assert call('private')=='0' and SECOND.stat().st_size==13
    call('add',3,'Бета','ул. Опытная, 1',2,3,200)
    assert ids(core.view(name='Бета')[2])==[2,3]
    assert call('stats')=='18\t650\t36.11'
    export_csv('report.csv','2026-11',core.view(name='Бета')[2])
    with open('report.csv',encoding='utf-8-sig') as f:
        sheet = list(csv.reader(f,delimiter=';'))
    assert len(sheet)==3 and sheet[2][-1]=='66,67'
    assert len(catalog.builtin())==14
    city = 'Новосибирск'
    obj = {'type':'node','id':123,'tags':{'name':'Пример','addr:street':'Учебная',
                                         'addr:housenumber':'5'}}
    sample = json.dumps({'elements':[obj,obj,{},None]}).encode()
    def offline(req,timeout):
        assert pw.encode() not in req.data and b'clinic' in req.data
        return io.BytesIO(sample)
    addresses,stamp = catalog.refresh(city,fetch=offline)
    assert len(addresses)==1 and addresses[0][2]==0
    assert catalog.cached(city)==(addresses,stamp)
    for bad in [b'bad',b'{"remark":"timeout","elements":[]}',b'{"elements":[]}']:
        reject(lambda:catalog.refresh(city,fetch=lambda *a,**kw:io.BytesIO(bad)))
        assert catalog.cached(city)==(addresses,stamp)
    html = ('<div class="contacts__item-title">Клиника Тест<span></span></div>'
            '<div class="contacts__item-address">630000, ул. Садовая, 7</div>').encode()
    records = catalog.refresh_contacts(fetch=lambda *a,**kw:io.BytesIO(html))
    assert records[0][0][:2]==['Клиника Тест','Новосибирск, ул. Садовая, 7']
    reject(lambda:catalog.refresh_contacts(fetch=lambda *a,**kw:io.BytesIO(b'<html/>')))
    assert catalog.cached_contacts()==records
    assert len(catalog.builtin('Барнаул'))==3 and len(catalog.builtin('Томск'))==2
    barnaul = '<a class="menu__link" href="">Балтийская, 4а</a><a href="/news/" class="menu__link">Новости</a>'
    tomsk = ('<a class="clinic-card" href="/clinics/tsentr-zdorove/">'
             '<span class="clinic-card__address">г. Томск, ул. Котовского, 19</span></a>'
             '<a class="clinic-card" href="/clinics/other/">'
             '<span class="clinic-card__address">д. Кисловка, ул. Марины Цветаевой, 20</span></a>')
    for city,text in [('Барнаул',barnaul),('Томск',tomsk)]:
        result = catalog.refresh_contacts(city,fetch=lambda *a,**kw:io.BytesIO((text*2).encode()))
        assert result[0]==catalog.builtin(city)[:1]
        assert catalog.cached_contacts(city)==result
        reject(lambda:catalog.refresh_contacts(city,fetch=lambda *a,**kw:io.BytesIO(b'<html/>')))
        assert catalog.cached_contacts(city)==result
    assert catalog.cached_contacts()==records
    print('Города   OK   Три раздельных кэша, исключение дублей и чужого населённого пункта')
    print('Дополнительно   OK   CSV, дубли, округление, локальный ответ Overpass и кэш')
    # В отдельной папке проверяем два настоящих запуска консольного приложения.
    cli = Path('console')
    cli.mkdir()
    def session(lines):
        return subprocess.run([str(ROOT/('clinicinfo.exe' if os.name == 'nt' else 'clinicinfo'))], input='\n'.join(lines)+'\n',
            cwd=cli, capture_output=True, text=True, encoding="utf-8", timeout=15, check=True).stdout
    s = session([pw,pw,pw,'1','2026-11','0','3','Проверка','Улица', '1','4','28','0'])
    assert 'Запись добавлена' in s
    previous = (cli/MAIN).read_bytes()
    s = session(['mistaken','д',pw,'5','1','н','99','2','11','0'])
    assert 'Неверный пароль' in s and 'Операция отменена' in s and 'Неизвестная команда' in s
    assert 'Проверка | Улица' in s and '7.00' in s and previous==(cli/MAIN).read_bytes()
    print('Консоль   OK   Два запуска, отмена удаления, расчёт 7,00')


    import visits
    from core import export_json
    for city in catalog.BOXES:
        for name,addr,*_ in catalog.builtin(city):
            assert visits.roster(name,addr)
    name,addr,owner,_=catalog.builtin()[0]
    people=visits.roster(name,addr)
    visits.template('staff.csv','2026-11',people)
    assert len(Path('staff.csv').read_text('utf-8-sig').splitlines())==len(people)+1
    inp=Path('input.csv')
    header='Врач;Специальность;Код визита;Код посетителя\n'
    entry='Тест;Терапевт;'
    inp.write_text(header+''.join(entry+str(i)+';TEST_CODE\n' for i in [1,2,2,3]),'utf8')
    period,rs,ignored=visits.read_csv(inp,'2026-11')
    assert ignored==1 and rs[0][2:4]==[1,3]
    saved=visits.save_report(core,period,name,addr,owner,rs,'csv',None)
    assert visits.read_saved(period,saved)==('csv',rs)
    assert 'TEST_CODE' not in visits.detail_path(period,saved).read_text(encoding='utf-8')
    assert visits.save_report(core,period,name,addr,owner,rs,'csv',saved)==saved
    assert len(core.view(name=name)[2])==1
    for bad in [header+entry+'1;P1\n'+entry+'1;P2\n',
                'Врач;Специальность;Приёмы;Люди\n'+entry+'1;2\n',
                'Врач;Специальность;Приёмы;Месяц\n'+entry+'1;2026-10\n',
                'Врач;Специальность;Приёмы;ФИО пациента\n'+entry+'1;Тест\n']:
        inp.write_text(bad,'utf8')
        reject(lambda:visits.read_csv(inp,period))
    inp.write_bytes(('Врач;Специальность;Приёмы;Люди\n'+entry+'11;8\n').encode('cp1251'))
    assert visits.read_csv(inp,period)[1][0][2:4]==[8,11]
    export_json('out.json',period,[saved])
    output=json.loads(Path('out.json').read_text(encoding='utf-8'))
    assert output['Клиники'][0]['№']==1 and 'ID' not in output['Клиники'][0]
    assert sheet[1][1]=='1' and sheet[2][1]=='2'
    print('Врачи   OK   Справочник, сводка, коды визитов, проверка месяца, повторы, экспорт')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Запустите тесты без ключа -O')
    here = Path.cwd()
    with tempfile.TemporaryDirectory() as testdir:
        os.chdir(testdir)
        core = Core()
        try:
            run(core)
        finally:
            # Освобождаем дескриптор Windows даже при падении теста.
            try:
                core.request('close')
            except ValueError:
                pass
            os.chdir(here)
