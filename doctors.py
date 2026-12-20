"""Карточка филиала. Публичный список и показатели за месяц разделены."""
import csv
import webbrowser
from copy import deepcopy
from datetime import date
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QFileDialog, QMenu
from design import layout,row,panel,label,button,table,fill,combo,GRAY,GREEN
from forms import confirm
from core import FORMS
import visits


class Doctors(QDialog):
    def __init__(self,parent,place,cid=None):
        super().__init__(parent)
        self.setWindowTitle('ClinicInfo · Врачи филиала')
        self.resize(940,630)
        self.core=parent.core
        self.name,self.addr,owner=place[:3]
        self.active,self.old=visits.branch(self.core,self.name,self.addr,cid)
        self.period=self.active or date.today().strftime('%Y-%m')
        self.public=visits.roster(self.name,self.addr)
        self.saved=visits.read_saved(self.period,self.old)
        self.dirty=False
        self.history=[]
        self.rows=[]
        self.skipped=0
        self.result_id=None
        box=layout(self,pad=24,gap=13)
        self.date_label=label('',15,GREEN,600)
        row(box,label('Врачи филиала',24,weight=700),None,self.date_label)
        box.addWidget(label(self.name+'   ·   '+self.addr,14,GRAY,wrap=True))
        self.directory=button('Справочник',self.view_public,'tab')
        self.recorded=button('Сохранено',self.restore,'tab')
        self.example=button('Учебный пример',self.show_demo,'tab')
        for b in (self.directory,self.recorded,self.example):
            b.setCheckable(True)
        self.recorded.setVisible(bool(self.saved))
        self.load=button('Импорт CSV',self.choose_file,'pale','folder')
        self.form=button('Шаблон',role='muted',glyph='down')
        menu=QMenu(self.form)
        menu.addAction('Сводка по врачам',lambda:self.get_template(False))
        menu.addAction('Отдельные визиты',lambda:self.get_template(True))
        self.form.setMenu(menu)
        self.form.setStyleSheet('QPushButton::menu-indicator {image:none;}')
        self.load.setToolTip('Одна клиника за месяц. Для подсчёта по визитам используйте условные коды без ФИО пациентов.')
        row(box,self.directory,self.recorded,self.example,None,self.form,self.load)
        band=panel(box,pad=13,kind='tint')
        self.summary=label('',15,GREEN,600,True)
        band.addWidget(self.summary)
        self.grid=table(['Специалист','Профиль','Люди','Приёмы','Повторные'],[0,225,95,98,118])
        self.grid.verticalHeader().setDefaultSectionSize(43)
        self.grid.itemSelectionChanged.connect(self.update_buttons)
        box.addWidget(self.grid,1)
        self.empty=label('Для этого адреса пока нет списка. Загрузите сводку или откройте учебный пример.',15,GRAY,wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        box.addWidget(self.empty,1)
        self.hint=label('',13,GRAY,wrap=True)
        box.addWidget(self.hint)
        self.alert=label('',13,'#b33c35',wrap=True)
        self.alert.hide()
        box.addWidget(self.alert)
        self.link=button('Источник',self.open_link,'muted','link')
        self.begin=button('Начать учёт',self.start,'main','plus')
        self.first=button('Новый',lambda:self.count(False),'pale','plus')
        self.first.setToolTip('Первый визит человека к выбранному врачу в этом месяце')
        self.repeat=button('Повторный',lambda:self.count(True),'','plus')
        self.repeat.setToolTip('Повторный визит к выбранному врачу в этом месяце')
        self.undo=button('Отменить',self.revert,'muted')
        self.owner=combo(FORMS)
        self.owner.setCurrentIndex(int(self.old[3]) if self.old else int(owner))
        self.unknown=not self.owner.currentIndex()
        self.owner.currentIndexChanged.connect(lambda *_:self.redraw())
        self.apply=button('Сохранить в журнал',self.commit,'main')
        row(box,self.link,self.first,self.repeat,self.undo,self.owner,None,
            button('Закрыть',self.reject,'muted'),self.begin,self.apply,gap=6)
        if self.saved:
            self.restore()
        else:
            self.view_public()

    def discard(self):
        return not self.dirty or confirm(self,'Отменить несохранённые изменения?',
                                         'Сохранённые показатели в журнале останутся прежними.')

    def reject(self):
        if self.discard():
            super().reject()

    def fail(self,error):
        self.alert.setText(str(error))
        self.alert.show()

    def reset(self,mode,rows,dirty=False,period=None,skipped=0):
        self.mode,self.rows,self.dirty=mode,deepcopy(rows),dirty
        self.period=period or self.active or date.today().strftime('%Y-%m')
        self.history.clear()
        self.skipped=skipped
        self.alert.hide()
        self.redraw()

    def view_public(self):
        if self.discard():
            self.reset('public',self.public)
        else:
            self.toggle()

    def restore(self):
        if self.saved and self.discard():
            self.reset(*self.saved)
        else:
            self.toggle()

    def show_demo(self):
        if self.discard():
            self.reset('demo',visits.demo(),True)
        else:
            self.toggle()

    def toggle(self):
        self.directory.setChecked(self.mode=='public')
        self.recorded.setChecked(self.mode!='public' and not self.dirty)
        self.example.setChecked(self.mode=='demo' and self.dirty)

    def start(self):
        if confirm(self,'Начать учёт с нуля?',
                   'У всех специалистов в списке будет 0 приёмов. Отметьте визиты и сохраните итог.'):
            self.reset('counter',[[n,s,0,0,''] for n,s,*_ in self.public],True)

    def open_link(self):
        i=self.grid.currentRow()
        if i>=0 and self.mode=='public':
            webbrowser.open(self.rows[i][4])

    def redraw(self,selected=0):
        public=self.mode=='public'
        self.toggle()
        self.date_label.setText(self.period)
        self.grid.setVisible(bool(self.rows))
        self.empty.setVisible(not self.rows)
        self.owner.setVisible(self.unknown and not public and not self.owner.currentIndex())
        self.apply.setVisible(not public)
        self.apply.setEnabled(self.dirty)
        self.link.setVisible(public and bool(self.rows))
        self.begin.setVisible(public and bool(self.rows))
        for b in [self.first,self.repeat,self.undo]:
            b.setVisible(not public and bool(self.owner.currentIndex()))
        count=sum(r[3] or 0 for r in self.rows)
        if public:
            self.summary.setText(f'В справочнике  {len(self.rows)}     ·     Для подсчёта загрузите визиты или начните учёт')
            self.hint.setText('Показана часть специалистов по открытым данным. Прочерк означает отсутствие данных.' if not self.old else
                              f'В журнале за {self.period} указано врачей — {self.old[4]}, приёмов — {self.old[5]}. Распределение по врачам из этих сумм неизвестно.')
        else:
            origin={'csv':'Импорт CSV','demo':'Учебные данные','counter':'Учёт визитов'}[self.mode]
            avg=f'{count/len(self.rows):.2f}'.replace('.',',')
            self.summary.setText(f'{origin}      ·      Врачей  {len(self.rows)}      ·      Приёмов  {count}      ·      На врача  {avg}')
            self.hint.setText(('Специалисты и показатели вымышлены. ' if self.mode=='demo' else '')+
                              (f'Повторных строк пропущено — {self.skipped}. ' if self.skipped else '')+
                              'Люди считаются отдельно у каждого врача за месяц. Для учёта выберите строку.' )
        values=[]
        for name,spec,people,n,_ in self.rows:
            values.append([name,spec,'—' if people is None else people,'—' if n is None else n,
                           '—' if people is None else n-people])
        fill(self.grid,values,0,(2,3,4))
        if self.rows:
            self.grid.selectRow(selected)
        self.update_buttons()

    def update_buttons(self):
        i=self.grid.currentRow()
        eligible=0<=i<len(self.rows) and self.rows[i][2] is not None
        self.first.setEnabled(eligible)
        self.repeat.setEnabled(eligible and self.rows[i][2]>0)
        self.undo.setEnabled(bool(self.history))

    def count(self,repeat):
        i=self.grid.currentRow()
        if i<0 or self.rows[i][2] is None or (repeat and not self.rows[i][2]):
            return
        if sum(r[3] for r in self.rows)>=visits.LIMIT:
            self.fail('Лимит приёмов исчерпан.')
            return
        self.history.append((i,self.rows[i][2],self.rows[i][3],self.dirty))
        if not repeat:
            self.rows[i][2]+=1
        self.rows[i][3]+=1
        self.dirty=True
        self.redraw(i)

    def revert(self):
        if self.history:
            i,p,n,self.dirty=self.history.pop()
            self.rows[i][2:4]=[p,n]
            self.redraw(i)

    def get_template(self,events=False):
        dest,_=QFileDialog.getSaveFileName(self,'Шаблон для одного филиала',('Визиты_' if events else 'Врачи_')+self.period+'.csv','CSV (*.csv)')
        if dest:
            try:
                if not dest.lower().endswith('.csv'):
                    return self.fail('Укажите расширение .csv')
                visits.template(dest,self.period,self.public,events)
            except OSError as e:
                self.fail(e)

    def choose_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Один филиал за один месяц','', 'CSV (*.csv *.CSV)')
        if path:
            try:
                month,data,skipped=visits.read_csv(path,self.active)
                if self.discard():
                    self.reset('csv',data,True,month,skipped)
            except (ValueError,OSError,csv.Error) as e:
                self.fail(e)

    def commit(self):
        if not self.dirty or self.mode=='public':
            return
        if not self.owner.currentIndex():
            self.fail('Укажите форму собственности.')
            return
        if self.old or self.mode=='demo':
            question='Заменить показатели филиала?' if self.old else 'Записать учебный пример?'
            note='Будут сохранены вымышленные значения. ' if self.mode=='demo' else ''
            if not confirm(self,question,note+self.addr+' · '+self.period+
                f'\nВрачей — {len(self.rows)}, приёмов — {sum(r[3] for r in self.rows)}.'):
                return
        try:
            record=visits.save_report(self.core,self.period,self.name,self.addr,self.owner.currentIndex(),
                                      self.rows,self.mode,self.old)
            self.result_id=record[0]
            self.accept()
        except (ValueError,OSError) as exc:
            self.fail(exc)
