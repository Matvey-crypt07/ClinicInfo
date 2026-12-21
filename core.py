"""Связь окна с библиотекой C++ в том же процессе."""
from ctypes import CDLL, POINTER, c_char_p, c_int
from pathlib import Path
import csv
import os
import tempfile

ROOT = Path(__file__).resolve().parent
MAIN = Path('clinics.dat')
SECOND = Path('private_clinics.dat')
FORMS = ('Выберите форму', 'Государственная', 'Частная')
COLUMNS = ('№', 'Клиника', 'Адрес', 'Собственность', 'Врачи', 'Посещения')


class Core:
    def __init__(self):
        self.library = CDLL(str(ROOT / ('clinic.dll' if os.name == 'nt' else 'libclinic.so')))
        function = self.library.clinic_call
        function.argtypes = [c_char_p, c_int, POINTER(c_char_p)]
        function.restype = c_char_p
        self.call = function

    def request(self, cmd, *args):
        buf = [str(x).encode('utf-8') for x in args]
        if any(b'\0' in x for x in buf):
            raise ValueError('Недопустимый символ в поле')
        response = self.call(cmd.encode(), len(buf), (c_char_p * len(buf))(*buf))
        try:
            result = response.decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError('Нарушена кодировка UTF-8 в файле') from None
        if not result.startswith('+'):
            raise ValueError(result[1:])
        return result[1:]

    def view(self, second=False, name='', form=0, doctors=0, visits=0, sort=0, desc=False):
        data = self.request('view', int(second), name, form, doctors, visits, sort, int(desc))
        header, *lines = data.rstrip('\n').split('\n')
        month, total = header.split('\t')
        return month, int(total), [line.split('\t') for line in lines]


def safe_text(value):
    # Табличный редактор не должен выполнять формулы из названий.
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value


def export_csv(path, month, rows):
    target = Path(path)
    if target.suffix.lower() != '.csv':
        raise ValueError('Выберите файл с расширением .csv')
    handle, tmp = tempfile.mkstemp(dir=target.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8-sig', newline='') as output:
            writer = csv.writer(output, delimiter=';')
            writer.writerow(('Месяц', *COLUMNS, 'Посещений на врача'))
            for index, (_, name, addr, own, doctors, visits) in enumerate(rows,1):
                ratio = f'{int(visits) / int(doctors):.2f}'.replace('.', ',')
                writer.writerow((month, index, safe_text(name), safe_text(addr), FORMS[int(own)],
                                 doctors, visits, ratio))
        os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)


def export_json(path, month, rows):
    from catalog import save_json
    target=Path(path)
    if target.suffix.lower() != '.json':
        raise ValueError('Выберите файл с расширением .json')
    if target.resolve().parent in (ROOT,Path.cwd().resolve()) and target.name.startswith(('contacts','catalog','doctors','osm_')):
        raise ValueError('Выберите другое имя для отчёта.')
    if target.resolve().parent == Path('visits').resolve():
        raise ValueError('Выберите папку вне хранилища программы.')
    output=[]
    for i,(_,n,a,k,d,v) in enumerate(rows,1):
        output.append(dict(zip((*COLUMNS,'Посещений на врача'),
               [i,n,a,FORMS[int(k)],int(d),int(v),round(int(v)/int(d),2)])))
    save_json(target,{'Месяц':month,'Клиники':output})
