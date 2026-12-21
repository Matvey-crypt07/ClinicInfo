"""Графическая оболочка ClinicInfo. Для запуска выполните make run."""
import os
import sys
import webbrowser
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QKeySequence, QColor
from PyQt5.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QLineEdit,QMessageBox,
    QMenu,QFileDialog,QProgressBar,QScrollArea,QShortcut,QStackedWidget,QSizePolicy)
from core import Core, MAIN, SECOND, ROOT, FORMS, COLUMNS, export_csv, export_json
from design import (icon,initialize,label,button,layout,row,panel,field,combo,table,fill,
                    GREEN,GRAY,DARK)
from forms import Editor,Filters,Month,confirm
import catalog
from doctors import Doctors
import visits as staff_data


def decimal(x):
    return f'{float(x):.2f}'.replace('.', ',')


def number(n):
    return f'{int(n):,}'.replace(',', ' ')


class Update(QThread):
    ready = pyqtSignal(object, str)

    def __init__(self, city, source, parent):
        super().__init__(parent)
        self.city = city
        self.source = source

    def run(self):
        try:
            result = catalog.refresh(self.city) if self.source == 1 else catalog.refresh_contacts(self.city)
            self.ready.emit(*result)
        except Exception:
            self.ready.emit([], 'Сервис недоступен. Сохранённые данные не изменились.')


class Window(QMainWindow):
    def __init__(self, core):
        super().__init__()
        self.core = core
        self.setWindowTitle('ClinicInfo')
        self.resize(1140, 740)
        self.setMinimumSize(940,630)
        self.worker = None
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.auth = QWidget(objectName='base')
        self.stack.addWidget(self.auth)
        self.build_auth()
        self.main = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide_message)
        self.lock_key = QShortcut(QKeySequence('Ctrl+L'), self)
        self.lock_key.activated.connect(self.lock)
        self.login(self.core.request('start') == 'setup')

    def brand(self, size=34):
        box = layout(horizontal=True, gap=10)
        mark = label()
        mark.setPixmap(icon('logo',size=128).pixmap(size,size))
        box.addWidget(mark)
        box.addWidget(label('ClinicInfo',21,DARK,700))
        return box

    def build_auth(self):
        base = layout(self.auth)
        base.addStretch()
        line = row(base,None)
        card = QFrame(objectName='paper')
        card.setFixedWidth(448)
        line.addWidget(card)
        line.addStretch()
        box = layout(card,pad=38,gap=10)
        row(box,self.brand(38),None)
        box.addSpacing(15)
        self.welcome = label('',25,weight=700)
        self.hint = label('',14,GRAY,wrap=True)
        box.addWidget(self.welcome)
        box.addWidget(self.hint)
        box.addSpacing(8)
        self.pw = field('Пароль')
        self.repeat = field('Повторите пароль')
        for edit in (self.pw,self.repeat):
            edit.setEchoMode(QLineEdit.Password)
            edit.setFixedHeight(46)
            box.addWidget(edit)
        self.pw.returnPressed.connect(lambda: self.repeat.setFocus() if (self.setup or self.recovery) else self.enter())
        self.repeat.returnPressed.connect(self.enter)
        self.problem = label('',13,'#ad433a',wrap=True)
        box.addWidget(self.problem)
        self.sign = button('',self.enter,'main')
        self.sign.setFixedHeight(46)
        box.addWidget(self.sign)
        self.forgot = button('Забыли пароль?',lambda: self.login(False,True),'muted')
        self.auth_back = button('Вернуться ко входу',lambda: self.login(False),'muted')
        box.addWidget(self.forgot)
        box.addWidget(self.auth_back)
        base.addStretch()
        foot = label('Локальное хранилище на этом компьютере',13,GRAY)
        foot.setAlignment(Qt.AlignCenter)
        base.addWidget(foot)
        base.addSpacing(28)

    def login(self, setup, recovery=False):
        self.stack.setCurrentWidget(self.auth)
        self.setup = setup
        self.recovery = recovery
        if recovery:
            self.welcome.setText('Новый пароль')
            self.hint.setText('Задайте и подтвердите новый пароль. Записи сохранятся.')
            self.sign.setText('Сохранить и войти')
        else:
            self.welcome.setText('Создайте пароль' if setup else 'Вход в ClinicInfo')
            self.hint.setText('Пароль от 8 до 64 байт для входа в приложение. Сохраните его в надёжном месте.'
                              if setup else 'Введите пароль, чтобы продолжить работу.')
            self.sign.setText('Создать и войти' if setup else 'Войти')
        self.problem.hide()
        self.pw.setPlaceholderText('Новый пароль' if recovery else 'Пароль')
        self.repeat.setPlaceholderText('Подтвердите пароль' if recovery else 'Повторите пароль')
        self.repeat.setVisible(setup or recovery)
        self.forgot.setVisible(not setup and not recovery)
        self.auth_back.setVisible(recovery)
        self.pw.clear()
        self.repeat.clear()
        self.pw.setFocus()

    def enter(self):
        try:
            if self.recovery:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    self.core.request('reset_password',self.pw.text(),self.repeat.text())
                finally:
                    QApplication.restoreOverrideCursor()
            elif self.setup:
                self.core.request('setup',self.pw.text(),self.repeat.text())
            else:
                self.core.request('login',self.pw.text())
        except ValueError as exc:
            self.problem.setText(str(exc))
            self.problem.show()
            self.pw.selectAll()
            self.pw.setFocus()
            return
        self.pw.clear()
        self.repeat.clear()
        self.build_main()
        self.stack.setCurrentWidget(self.main)
        self.switch(0 if not MAIN.exists() else 1)

    def lock(self):
        if self.stack.currentWidget() == self.auth:
            return
        self.core.request('lock')
        self.timer.stop()
        self.login(False)
        self.stack.removeWidget(self.main)
        self.main.deleteLater()
        self.main = None
        self.rows = []
        self.period = ''
        self.setWindowTitle('ClinicInfo')

    def build_main(self):
        self.main = QWidget(objectName='base')
        self.stack.addWidget(self.main)
        body = layout(self.main,gap=0)
        bar = QFrame(objectName='top')
        bar.setFixedHeight(76)
        body.addWidget(bar)
        head = layout(bar,True,gap=6)
        head.setContentsMargins(32,0,32,0)
        head.addLayout(self.brand())
        head.addStretch()
        self.tabs = []
        for i,(name,glyph) in enumerate([('Справочник','catalog'),('Журнал','book'),('Аналитика','chart')]):
            b = button(name, lambda n=i:self.switch(n),'tab',glyph)
            b.setCheckable(True)
            head.addWidget(b)
            self.tabs.append(b)
        head.addStretch()
        lock = button('Блокировка',self.lock,'muted','lock')
        lock.setToolTip('Заблокировать приложение (Ctrl+L)')
        head.addWidget(lock)
        self.pages = QStackedWidget()
        body.addWidget(self.pages,1)
        self.notice = label('',13,GREEN,600,True)
        self.notice.setAlignment(Qt.AlignCenter)
        self.notice.setContentsMargins(10,4,10,14)
        body.addWidget(self.notice)
        self.notice.hide()
        self.period = ''
        self.second = False
        self.order = 0
        self.desc = False
        self.filters = [0,0,0]
        self.rows = []
        self.make_catalog()
        self.make_log()
        page,self.stats_layout = self.page()
        self.stats_stack = QStackedWidget()
        self.stats_layout.addWidget(self.stats_stack)

    def page(self):
        p = QWidget()
        self.pages.addWidget(p)
        box = layout(p,gap=16)
        box.setContentsMargins(36,26,36,22)
        return p,box

    def switch(self, i):
        self.hide_message()
        self.pages.setCurrentIndex(i)
        for k,b in enumerate(self.tabs):
            b.setChecked(k==i)
            b.setIcon(icon(['catalog','book','chart'][k],GREEN if k==i else GRAY))
        if i==0:
            self.load_catalog()
        elif i==1:
            self.show_log()
        else:
            self.stats()

    def message(self,s):
        self.notice.setText(s)
        self.notice.show()
        self.timer.start(5500)

    def hide_message(self):
        if self.main:
            self.notice.hide()

    def make_catalog(self):
        _,box = self.page()
        self.city = combo(catalog.BOXES.keys())
        self.city.setFixedWidth(178)
        self.city.currentIndexChanged.connect(self.load_catalog)
        self.update_btn = button('Обновить', self.update_data, '','reload')
        self.update_btn.setToolTip('Загрузить названия и адреса из OpenStreetMap по сети')
        self.update_btn.setEnabled(not self.worker or not self.worker.isRunning())
        row(box,label('Справочник клиник',28,weight=700),None,self.city,self.update_btn)
        card = panel(box,18,14,expand=1)
        self.search = field('Поиск по названию или адресу',True)
        self.search.textChanged.connect(self.find_places)
        self.count = label('',14,GRAY,500)
        self.saved = combo(['Встроенный каталог','OpenStreetMap','Сайт «Здравицы»'])
        if catalog.CONTACTS_CACHE.exists():
            self.saved.setCurrentIndex(2)
        self.saved.currentIndexChanged.connect(self.load_catalog)
        self.saved.setMinimumWidth(210)
        r = row(card,self.search,8,self.saved,12,self.count)
        r.setStretch(0,1)
        self.places = table(['Название','Адрес','Собственность'],[0,0,179])
        self.places.verticalHeader().setDefaultSectionSize(54)
        self.places.cellClicked.connect(lambda i,j: self.doctor_list(False,i) if j==1 else None)
        self.places.doubleClicked.connect(lambda idx: self.from_place() if idx.column()!=1 else None)
        self.places.itemSelectionChanged.connect(self.place_actions)
        card.addWidget(self.places,1)
        self.none = label('',15,GRAY,wrap=True)
        self.none.setAlignment(Qt.AlignCenter)
        card.addWidget(self.none,1)
        self.source = button('Источник',self.open_source,'muted','link')
        self.add_place = button('В журнал',self.from_place,'main','plus')
        self.chosen = label('',13,GRAY,wrap=True)
        self.chosen.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.staff = button('Врачи',lambda:self.doctor_list(False),'pale')
        self.before=button('Назад',lambda:self.find_places(offset=self.cat_offset-25),'muted')
        self.after=button('Далее',lambda:self.find_places(offset=self.cat_offset+25),'muted')
        r = row(card,self.chosen,self.before,self.after,self.source,self.staff,self.add_place)
        r.setStretch(0,1)
        self.credit = label('',13,GRAY)
        self.license = button('© Участники OpenStreetMap, ODbL',lambda: webbrowser.open(
            'https://www.openstreetmap.org/copyright'),'muted','link')
        self.catalog_footer = QWidget()
        row(layout(self.catalog_footer, pad=0, gap=0),self.credit,None,self.license)
        box.addWidget(self.catalog_footer)

    def load_catalog(self,*unused):
        city = self.city.currentText()
        site, url, path = catalog.SITES[city]
        self.saved.blockSignals(True)
        self.saved.setItemText(2, site)
        if self.sender() is self.city:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            self.saved.setCurrentIndex(2 if path.exists() else 0)
        self.saved.blockSignals(False)
        osm = self.saved.currentIndex()==1
        self.catalog_footer.setVisible(self.saved.currentIndex()!=0)
        self.license.setVisible(osm)
        self.update_btn.setToolTip('Получить адреса из OpenStreetMap' if osm else
                                   'Загрузить адреса с сайта '+urlparse(url).hostname)
        if self.saved.currentIndex()==2:
            try:
                self.directory,date = catalog.cached_contacts(city)
                title = 'Сайт «Здравицы» и клиники партнёров' if city=='Новосибирск' else site
                self.credit.setText(title+'. Последняя загрузка  '+date)
            except (OSError,ValueError,TypeError,KeyError):
                self.directory = []
                self.credit.setText('Источник данных — '+urlparse(url).hostname)
        elif not osm:
            self.directory = catalog.builtin(city)
            self.credit.clear()
        else:
            try:
                self.directory,date = catalog.cached(city)
                self.credit.setText('Последняя загрузка  '+date)
            except (OSError,ValueError,TypeError,KeyError):
                self.directory = []
                self.credit.setText('Источник данных — OpenStreetMap')
        self.find_places()

    def find_places(self,*unused,offset=0):
        key = self.search.text().strip().casefold()
        self.filtered = [x for x in self.directory if key in (x[0]+' '+x[1]).casefold()]
        size=len(self.filtered)
        self.cat_offset=max(0,min(offset,(size-1)//25*25))
        self.filtered=self.filtered[self.cat_offset:self.cat_offset+25]
        self.before.setVisible(size>25)
        self.after.setVisible(size>25)
        self.before.setEnabled(self.cat_offset>0)
        self.after.setEnabled(self.cat_offset+25<size)
        self.count.setText(f'{self.cat_offset+1}–{self.cat_offset+len(self.filtered)} из {size}' if size>25 else f'Найдено {size}')
        fill(self.places,[(n,a,FORMS[k] if k else 'Уточнить') for n,a,k,url in self.filtered])
        for i,(_,_,k,_) in enumerate(self.filtered):
            self.places.item(i,1).setForeground(QColor(GREEN))
            self.places.item(i,1).setToolTip(self.filtered[i][1]+'\nОткрыть список врачей')
            self.places.item(i,0).setIcon(icon('building',GREEN if k==2 else '#597cb5'))
        self.none.setVisible(not self.filtered)
        self.places.setVisible(bool(self.filtered))
        self.none.setText('Совпадений нет. Измените запрос.' if self.directory else
                           'Нажмите «Обновить», чтобы загрузить адреса из выбранного источника.')
        self.places.resizeRowsToContents()
        self.place_actions()

    def place_actions(self):
        i = self.places.currentRow()
        valid = 0 <= i < len(self.filtered)
        self.staff.setEnabled(valid)
        self.source.setEnabled(valid)
        self.add_place.setEnabled(valid)
        if valid:
            entry = self.filtered[i]
            self.chosen.setText(entry[0]+'   /   '+entry[1])
            self.chosen.setToolTip(self.chosen.text())
        else:
            self.chosen.clear()

    def update_data(self):
        if self.worker and self.worker.isRunning():
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText(' Загрузка…')
        if self.worker:
            self.worker.deleteLater()
        self.worker = Update(self.city.currentText(),self.saved.currentIndex(),self)
        self.worker.ready.connect(self.updated)
        self.worker.start()

    def updated(self,rows,stamp):
        if not self.main:
            return
        self.update_btn.setEnabled(True)
        self.update_btn.setText(' Обновить')
        if not rows:
            self.message(stamp + (' Выберите встроенный каталог.' if self.sender().source == 1 else ''))
        elif self.sender().city == self.city.currentText() and (self.sender().source == 1) == (self.saved.currentIndex() == 1):
            self.search.clear()
            self.saved.setCurrentIndex(1 if self.sender().source == 1 else 2)
            self.load_catalog()
            self.message(f'Получено адресов — {len(rows)}')

    def open_source(self):
        url = self.filtered[self.places.currentRow()][3]
        if urlparse(url).scheme == 'https' and urlparse(url).hostname in {
          'novo-sibirsk.ru','www.zdravitsa.ru','sanitas.ru','www.openstreetmap.org',
          'gooddoctors.ru','mo-zdorovie.tomsk.ru'}:
            webbrowser.open(url)

    def from_place(self,*unused):
        i = self.places.currentRow()
        if not 0 <= i < len(self.filtered):
            return
        name,addr,own,_ = self.filtered[i]
        self.edit_row(place=(name,addr,own))

    def make_log(self):
        _,box = self.page()
        self.period_label = label('',16,GRAY,500)
        self.files = button('Файл',role='',glyph='folder')
        menu = QMenu(self.files)
        menu.addAction('Новый журнал…',lambda: self.choose_month(False))
        menu.addAction('Контрольный пример…',lambda: self.choose_month(True))
        menu.addSeparator()
        menu.addAction('Сформировать файл частных клиник',self.snapshot)
        menu.addAction('Открыть файл частных клиник',lambda: self.select_file(True))
        menu.addAction('Вернуться к основному журналу',lambda: self.select_file(False))
        menu.addSeparator()
        menu.addAction('Завершить работу',self.close)
        self.files.setMenu(menu)
        self.files.setStyleSheet("QPushButton {padding-right:25px;} QPushButton::menu-indicator{image:url(chevron.svg);width:13px;subcontrol-position:center right;right:7px;}".replace("chevron.svg",str(ROOT/"chevron.svg")))
        self.add_btn = button('Добавить',self.edit_row,'main','plus')
        self.csv_btn = button('Экспорт',role='',glyph='down')
        choices=QMenu(self.csv_btn)
        for ext in ('csv','json'):
            choices.addAction('Сохранить в '+ext.upper(),lambda checked=False,e=ext:self.csv(e))
        self.csv_btn.setMenu(choices)
        self.csv_btn.setStyleSheet('QPushButton::menu-indicator {image:none;}')
        self.csv_btn.setToolTip('Сохранить всю выборку с учётом фильтров')
        self.title = label('Журнал',28,weight=700)
        row(box,self.title,self.period_label,None,self.files,self.csv_btn,self.add_btn)
        card = panel(box,18,14,expand=1)
        self.key = field('Полное название с учётом регистра',True)
        self.key.returnPressed.connect(self.show_log)
        self.key.textChanged.connect(lambda text: self.show_log() if not text else None)
        self.filter_btn = button('Фильтры',self.filter_log,'','filter')
        self.clear = button('Сбросить',self.reset,'muted')
        r = row(card,self.key,button('Найти',self.show_log,'pale'),self.filter_btn,self.clear)
        r.setStretch(0,1)
        self.grid = table(COLUMNS,[54,0,0,180,90,133])
        self.grid.horizontalHeader().setSectionsClickable(True)
        self.grid.horizontalHeader().sectionClicked.connect(self.sort_log)
        self.grid.cellClicked.connect(lambda i,j: self.doctor_list(True,i) if j==2 and not self.second else None)
        self.grid.doubleClicked.connect(lambda idx: self.edit_row(True) if idx.column()!=2 and not self.second else None)
        self.grid.verticalHeader().setDefaultSectionSize(54)
        card.addWidget(self.grid,1)
        self.empty = label('',16,GRAY,wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        card.addWidget(self.empty,1)
        self.edit_btn = button('Изменить',lambda: self.edit_row(True),'','edit')
        self.delete_btn = button('Удалить',self.delete,'remove')
        self.log_count = label('',14,GRAY)
        self.back = button('К журналу',lambda:self.select_file(False),'pale')
        self.log_staff=button('Врачи',lambda:self.doctor_list(True),'pale')
        self.prev=button('Назад',lambda:self.show_log(self.offset-25),'muted')
        self.forward=button('Далее',lambda:self.show_log(self.offset+25),'muted')
        row(card,self.log_count,self.prev,self.forward,None,self.back,self.log_staff,self.delete_btn,self.edit_btn)
        self.grid.itemSelectionChanged.connect(self.mark_selection)
        self.info = label('',13,GRAY,wrap=True)
        box.addWidget(self.info)

    def reset(self):
        self.filters = [0,0,0]
        self.order = 0
        self.desc = False
        self.key.blockSignals(True)
        self.key.clear()
        self.key.blockSignals(False)
        self.show_log()

    def select_file(self,second):
        self.second = second
        self.reset()

    def sort_log(self,col):
        if col==0:
            return
        self.desc = not self.desc if self.order == col+1 else False
        self.order = col+1
        self.show_log()

    def filter_log(self):
        if Filters(self).exec_():
            self.show_log()

    def show_log(self,offset=0):
        self.title.setText('Частные клиники' if self.second else 'Журнал')
        self.info.setText('Снимок на момент отбора. Для обновления снова сформируйте файл частных клиник.'
            if self.second else 'Нажмите на адрес, чтобы увидеть врачей. Для сортировки нажмите на заголовок столбца.')
        self.filter_btn.setText(' Фильтры' + (f' ({sum(bool(x) for x in self.filters)})' if any(self.filters) else ''))
        self.clear.setVisible(bool(self.order or self.key.text() or any(self.filters)))
        self.back.setVisible(self.second)
        self.add_btn.setVisible(not self.second)
        h = self.grid.horizontalHeader()
        h.setSortIndicatorShown(bool(self.order))
        if self.order:
            h.setSortIndicator(self.order-1,Qt.DescendingOrder if self.desc else Qt.AscendingOrder)
        self.rows,self.period,total = [],'',0
        try:
            if self.second and not SECOND.exists():
                raise ValueError('Сначала выберите в меню «Файл» пункт «Сформировать файл частных клиник».')
            if not self.second and not MAIN.exists():
                raise ValueError('Создайте журнал в меню «Файл» или добавьте клинику из справочника.')
            self.period,total,self.rows = self.core.view(self.second,self.key.text(),*self.filters,self.order,self.desc)
            empty = 'Список клиник пуст' if not total else 'Записи по заданному условию не найдены'
            if self.key.text().strip() and total:
                empty = 'Клиники с указанным названием не найдены'
        except (ValueError,OSError) as exc:
            empty = str(exc)
        self.period_label.setText(self.period)
        self.empty.setText(empty)
        self.empty.setVisible(not self.rows)
        self.grid.setVisible(bool(self.rows))
        self.selection=self.rows
        size=len(self.selection)
        self.offset=max(0,min(offset,(size-1)//25*25))
        self.rows=self.selection[self.offset:self.offset+25]
        self.prev.setVisible(size>25)
        self.forward.setVisible(size>25)
        self.prev.setEnabled(self.offset>0)
        self.forward.setEnabled(self.offset+25<size)
        self.log_count.setText(f'{self.offset+1}–{self.offset+len(self.rows)} из {size}' if size else 'Нет записей')
        self.csv_btn.setEnabled(bool(self.rows))
        for b in (self.edit_btn,self.delete_btn,self.log_staff):
            b.setVisible(bool(self.rows) and not self.second)
        fill(self.grid,[(i,n,a,FORMS[int(k)],number(d),number(v)) for i,(_,n,a,k,d,v) in enumerate(self.rows,self.offset+1)],1,(0,4,5))

        if not self.second:
            for i,rec in enumerate(self.rows):
                self.grid.item(i,2).setForeground(QColor(GREEN))
                self.grid.item(i,2).setToolTip(rec[2]+'\nОткрыть список врачей')
                if staff_data.detail_path(self.period,rec).exists():
                    data=staff_data.read_saved(self.period,rec)
                    if data and data[0]=='demo':
                        self.grid.item(i,1).setText(rec[1]+'  ·  Демо')
                        self.grid.item(i,1).setToolTip(rec[1]+' — учебные показатели')
        self.grid.resizeRowsToContents()
        self.mark_selection()

    def mark_selection(self):
        i=self.grid.currentRow()
        self.log_staff.setEnabled(0<=i<len(self.rows))
        if not self.second and 0<=i<len(self.rows):
            data=staff_data.read_saved(self.period,self.rows[i])
            self.info.setText('Учебные показатели. Нажмите на адрес для просмотра по врачам.'
                 if data and data[0]=='demo' else 'Нажмите на адрес, чтобы увидеть врачей. Для сортировки нажмите на заголовок столбца.')

    def doctor_list(self,log,i=None):
        if i is None:
            i=(self.grid if log else self.places).currentRow()
        if not 0<=i<len(self.rows if log else self.filtered) or (log and self.second):
            return
        try:
            place=self.rows[i][1:4] if log else self.filtered[i]
            window=Doctors(self,place,self.rows[i][0] if log else None)
            if window.exec_():
                self.second=False
                self.reset()
                self.switch(1)
                for pos,rec in enumerate(self.selection):
                    if rec[0]==window.result_id:
                        self.show_log(pos//25*25)
                        pos%=25
                        self.grid.selectRow(pos)
                        self.grid.scrollToItem(self.grid.item(pos,0))
                        break
                self.message('Показатели филиала сохранены. Нагрузка пересчитана.')
        except (ValueError,OSError) as exc:
            self.message(str(exc))

    def new(self,month,demo):
        if MAIN.exists() and not confirm(self,'Заменить текущий журнал?',
            'Все записи основного файла будут заменены. Если они нужны, сначала сохраните копию clinics.dat.'):
            return False
        self.core.request('demo' if demo else 'new',month,'yes')
        self.period = month
        self.second = False
        return True

    def choose_month(self,demo):
        if Month(self,demo).exec_():
            self.reset()
            self.switch(1)
            self.message('Открыт учебный набор из трёх клиник' if demo else 'Создан пустой журнал')

    def edit_row(self,editing=False,place=None):
        if editing and (self.second or self.grid.currentRow()<0):
            return
        if not MAIN.exists() and not Month(self).exec_():
            return
        try:
            if editing:
                values = self.rows[self.grid.currentRow()]
            else:
                name,addr,own = place or ('','',0)
                self.period,new_id = self.core.request('suggest',name,addr).split('\t')
                values = [new_id,name,addr,own,'','']
            if Editor(self,values,editing).exec_():
                self.select_file(False)
                self.switch(1)
                self.message('Изменения сохранены' if editing else 'Запись добавлена')
                if not editing:
                    self.show_log((len(self.selection)-1)//25*25)
                    self.grid.selectRow(len(self.rows)-1)
                    self.grid.scrollToBottom()
        except (ValueError,OSError) as exc:
            self.message(str(exc))

    def delete(self):
        if self.second or self.grid.currentRow()<0:
            return
        cid,name,address,*_ = self.rows[self.grid.currentRow()]
        if confirm(self,'Удалить запись?',name+'\n'+address):
            try:
                self.core.request('delete',cid)
                self.show_log()
                self.message('Запись удалена')
            except ValueError as exc:
                self.message(str(exc))
        else:
            self.message('Удаление отменено')

    def snapshot(self):
        try:
            if SECOND.exists() and not confirm(self,'Обновить файл частных клиник?',
                                                'Предыдущий снимок будет заменён.'):
                return
            n = self.core.request('private')
            self.select_file(True)
            self.message('Сохранено в private_clinics.dat — '+n)
        except ValueError as exc:
            self.message(str(exc))

    def csv(self,ext='csv'):
        path,_ = QFileDialog.getSaveFileName(self,'Сохранить выборку',f'Клиники_{self.period}.{ext}',f'Отчёт (*.{ext})')
        if path:
            try:
                if not path.lower().endswith('.'+ext):
                    path += '.'+ext
                    if Path(path).exists() and not confirm(self,'Заменить файл?',path):
                        return
                (export_csv if ext=='csv' else export_json)(path,self.period,self.selection)
                self.message('Отчёт сохранён')
            except (ValueError,OSError) as exc:
                self.message(str(exc))

    def stats(self,offset=0):
        old = self.stats_stack.currentWidget()
        if old:
            self.stats_stack.removeWidget(old)
            old.deleteLater()
        page = QWidget()
        self.stats_stack.addWidget(page)
        box = layout(page,gap=18)
        try:
            period,total,items = self.core.view()
            doctors,visits,mean = self.core.request('stats').split('\t')
        except ValueError as exc:
            box.addStretch()
            row(box,None,label(str(exc) if MAIN.exists() else 'В журнале пока нет записей',18,GRAY),None)
            row(box,None,button('Открыть журнал',lambda:self.switch(1),'main'),None)
            box.addStretch()
            return
        row(box,label('Нагрузка на врачей',28,weight=700),None,label('Весь журнал   /   '+period,15,GRAY))
        summary = panel(box,pad=24,kind='tint')
        line = layout(horizontal=True)
        summary.addLayout(line)
        for title,value in [('Посещений на врача',decimal(mean)),('Посещения',number(visits)),
                            ('Врачи',number(doctors)),('Клиники',number(total))]:
            pair = layout(gap=5)
            pair.addWidget(label(title,14,'#426861',500))
            pair.addWidget(label(value,30,GREEN if not line.count() else DARK,700))
            line.addLayout(pair,1)
        card = panel(box,22,12,expand=1)
        go1=button('Назад',lambda:self.stats(offset-25),'muted')
        go2=button('Далее',lambda:self.stats(offset+25),'muted')
        go1.setVisible(offset>0)
        go2.setVisible(len(items)>offset+25)
        row(card,label('По клиникам',19,weight=700),None,label('Посещений на одного врача за месяц',13,GRAY),go1,go2)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet('QScrollArea, QWidget#bars {background:white;}')
        inner = QWidget(objectName='bars')
        bars = layout(inner,gap=0)
        scroll.setWidget(inner)
        card.addWidget(scroll,1)
        data = sorted(items,key=lambda x:int(x[5])/int(x[4]),reverse=True)
        scale = max(1,int(data[0][5])/int(data[0][4]))
        for cid,name,addr,kind,d,v in data[offset:offset+25]:
            details=staff_data.read_saved(period,[cid,name,addr,kind,d,v])
            if details and details[0]=='demo':
                name='Демо · '+name
            ratio = int(v)/int(d)
            column = layout(gap=3)
            primary = label('',15,DARK,600)
            primary.setFixedWidth(310)
            primary.setWordWrap(True)
            primary.setText(name)
            secondary = label('',13,GRAY)
            secondary.setFixedWidth(310)
            secondary.setWordWrap(True)
            secondary.setText(addr)
            primary.setToolTip(name+'\n'+addr)
            column.addWidget(primary)
            column.addWidget(secondary)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0,10000)
            bar.setValue(round(ratio/scale*10000))
            bar.setToolTip(f'{number(v)} посещений / {number(d)} врачей')
            answer = label(decimal(ratio),16,DARK,600)
            answer.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            answer.setFixedWidth(125)
            row(bars,column,bar,answer,gap=16).setStretch(1,1)
            bars.addSpacing(24)
        bars.addStretch()
        box.addWidget(label(f'Общая нагрузка   {number(visits)} посещений / {number(doctors)} врачей = {decimal(mean)}. '
                            'Фильтры журнала на расчёт не влияют.',14,GRAY,wrap=True))

    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():
            if self.main:
                self.message('Дождитесь окончания загрузки справочника.')
            else:
                self.problem.setText('Дождитесь окончания загрузки справочника.')
                self.problem.show()
            event.ignore()
        else:
            self.core.request('close')
            event.accept()


if __name__ == '__main__':
    if os.name != "nt":
        os.umask(0o077)
    app = QApplication(sys.argv)
    from PyQt5.QtCore import QTranslator, QLibraryInfo, QLockFile
    translator=QTranslator()
    if translator.load('qtbase_ru',QLibraryInfo.location(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    if os.name == 'nt':
        folder=Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'AppData'/'Local')))/'ClinicInfo'/'Данные'
    else:
        folder=Path(sys.executable).resolve().parent/'Данные' if getattr(sys,'frozen',False) else ROOT
    if '--check' in sys.argv or '--проверка' in sys.argv:
        import tempfile
        sandbox=tempfile.TemporaryDirectory()
        folder=Path(sandbox.name)
    try:
        folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        os.chdir(folder)
        lock=QLockFile(str(folder/'.session.lock'))
        if not lock.tryLock(0):
            raise OSError('Закройте второе окно или проверьте доступ к папке программы.')
    except OSError as error:
        QMessageBox.warning(None,'ClinicInfo',str(error))
        sys.exit(1)
    initialize(app)
    try:
        window = Window(Core())
    except (OSError,ValueError) as error:
        QMessageBox.critical(None,'ClinicInfo',str(error))
        sys.exit(1)
    window.show()
    if '--check' in sys.argv or '--проверка' in sys.argv:
        def check_installation():
            if Path('auth.dat').exists() or MAIN.exists():
                app.exit(2)
                return
            try:
                window.pw.setText('local-check')
                window.repeat.setText('local-check')
                window.sign.click()
                assert window.main and window.filtered
                d=Doctors(window,window.filtered[0])
                assert d.public
                d.show_demo()
                assert sum(r[3] for r in d.rows)==356
                window.new('2026-11',True)
                window.switch(1)
                assert len(window.rows)==3
                window.switch(2)
                assert window.core.request('stats').endswith('30.00')
                original = MAIN.read_bytes()
                window.lock()
                window.forgot.click()
                assert window.pw.isVisible() and window.repeat.isVisible()
                window.pw.setText('new-local-check')
                window.repeat.setText('new-local-check')
                window.sign.click()
                assert window.main and MAIN.read_bytes() == original
                window.lock()
                window.pw.setText('local-check')
                window.sign.click()
                assert window.problem.isVisible()
                window.pw.setText('new-local-check')
                window.sign.click()
                assert window.main and MAIN.read_bytes() == original
                print('Проверка пройдена',flush=True)
                window.close()
            except Exception:
                import traceback
                traceback.print_exc()
                app.exit(3)
        QTimer.singleShot(100,check_installation)
    code=app.exec_()
    lock.unlock()
    sys.exit(code)
