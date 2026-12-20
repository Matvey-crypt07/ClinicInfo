from datetime import date
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QMessageBox, QLineEdit
from design import layout, row, field, label, combo, button, GRAY, GREEN
from core import FORMS


def confirm(parent, title, body):
    dialog = QMessageBox(parent)
    dialog.setWindowTitle('ClinicInfo')
    dialog.setTextFormat(Qt.PlainText)
    dialog.setText(title)
    dialog.setInformativeText(body)
    ok = dialog.addButton('Подтвердить', QMessageBox.AcceptRole)
    cancel = dialog.addButton('Отмена', QMessageBox.RejectRole)
    dialog.setDefaultButton(cancel)
    dialog.exec_()
    return dialog.clickedButton() is ok


def editline(box, caption, hint='', value=''):
    box.addWidget(label(caption,13,GRAY,600))
    edit = field(hint)
    edit.setText(value)
    box.addWidget(edit)
    return edit


class Form(QDialog):
    def __init__(self, parent, title, caption, width=490):
        super().__init__(parent)
        self.setWindowTitle('ClinicInfo')
        self.setFixedWidth(width)
        self.box = layout(self, pad=26,gap=10)
        self.box.addWidget(label(title,22,weight=700))
        self.box.addWidget(label(caption,14,GRAY,wrap=True))
        self.box.addSpacing(6)
        self.error = label('',13,'#b33c35',wrap=True)
        self.error.hide()

    def finish(self, text, action, reset=None):
        def save():
            try:
                if action() is not False:
                    self.accept()
            except (ValueError, OSError) as exc:
                self.error.setText(str(exc))
                self.error.show()
                self.adjustSize()
        self.box.addWidget(self.error)
        self.box.addSpacing(6)
        self.ok = button(text, save, 'main')
        self.ok.setDefault(True)
        clear = button('Сбросить', reset, 'muted') if reset else None
        row(self.box, clear, None, button('Отмена', self.reject), self.ok)


class Month(Form):
    def __init__(self, parent, demo=False):
        super().__init__(parent, 'Контрольный пример' if demo else 'Новый журнал',
            'Три вымышленные клиники за ноябрь 2026 года.' if demo else
            'Один журнал хранит сведения за один месяц. Введите год и номер месяца.')
        self.ym = editline(self.box, 'Отчётный месяц', 'ГГГГ-ММ',
                           '2026-11' if demo else date.today().strftime('%Y-%m'))
        self.ym.setReadOnly(demo)
        self.finish('Открыть пример' if demo else 'Создать', lambda: parent.new(self.ym.text(),demo))


class Editor(Form):
    def __init__(self, parent, values, editing=False):
        super().__init__(parent, 'Изменить запись' if editing else 'Добавить в журнал',
                         f'Отчётный месяц  {parent.period}.  Введите сводные показатели клиники.',550)
        cid, name, addr, own, doctors, visits = values
        self.name = editline(self.box,'Название клиники','Название организации',name)
        self.addr = editline(self.box,'Адрес','Город, улица, дом',addr)
        self.box.addWidget(label('Форма собственности',13,GRAY,600))
        left,right = layout(gap=8),layout(gap=8)

        self.own = combo(FORMS)
        self.own.setCurrentIndex(int(own))
        self.box.addWidget(self.own)
        row(self.box,left,right,gap=16)
        self.doc = editline(left,'Число врачей','От 1 до 100 000',str(doctors))
        self.vis = editline(right,'Посещения за месяц','От 0 до 10 000 000',str(visits))
        self.box.addSpacing(14)
        self.box.addWidget(label('Для автоподсчёта откройте «Врачи» по адресу филиала. '
                                 'Сведения о пациентах не нужны.',13,GRAY,wrap=True))
        def save():
            if self.own.currentIndex() == 0:
                raise ValueError('Укажите форму собственности')
            if editing and not confirm(self,'Сохранить изменения?',name+' · '+addr):
                return False
            parent.core.request('edit' if editing else 'add', cid,
                self.name.text(), self.addr.text(), self.own.currentIndex(),
                self.doc.text().strip(), self.vis.text().strip())
        self.finish('Сохранить' if editing else 'Добавить',save)
        (self.doc if name and not editing else self.name).setFocus()


class Filters(Form):
    def __init__(self,parent):
        super().__init__(parent, 'Фильтры','Оставьте поле пустым, чтобы снять ограничение.')
        self.box.addWidget(label('Собственность',13,GRAY,600))
        self.kind = combo(['Все клиники',*FORMS[1:]])
        self.kind.setCurrentIndex(parent.filters[0])
        self.box.addWidget(self.kind)
        self.doc = editline(self.box,'Минимум врачей','0', str(parent.filters[1] or ''))
        self.vis = editline(self.box,'Минимум посещений','0', str(parent.filters[2] or ''))
        def save():
            args = [self.kind.currentIndex(), self.doc.text().strip() or 0, self.vis.text().strip() or 0]
            parent.core.view(parent.second,'',*args)
            parent.filters = [int(x) for x in args]
        def clear():
            parent.filters = [0,0,0]
            self.accept()
        self.finish('Применить',save,clear)
