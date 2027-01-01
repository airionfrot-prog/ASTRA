from pathlib import Path
from datetime import datetime, date
from uuid import uuid4
import tkinter as tk
from tkinter import ttk, messagebox
from core.application.calendar import day, snapshot, apply
from core.domain.lesson import normalize, ZONE
from core.adapters.storage import profile, backup

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / '.demo'


class Today:
    def __init__(self, window, db, folder):
        self.db = db
        window.title('ASTRID   /   Демо')
        panel = ttk.Frame(window, padding=24)
        panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Сегодня    /    Демо · Москва', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
        bar = ttk.Frame(panel)
        bar.pack(fill='x', pady=14)
        self.fields = []
        for label, value, width in [('Дата',datetime.now(ZONE).date().isoformat(),13),('Предмет','',22),
                                    ('Начало','10:10',8),('Конец','11:45',8),('Аудитория','A-01',12)]:
            col = ttk.Frame(bar)
            col.pack(side='left', padx=4)
            ttk.Label(col, text=label).pack(anchor='w')
            field = ttk.Entry(col, width=width)
            field.insert(0,value)
            field.pack()
            self.fields.append(field)
        self.listing = tk.Listbox(panel, font=('Segoe UI',12), width=72, height=9)
        self.listing.pack(fill='both', expand=True)
        self.status = ttk.Label(panel)
        self.status.pack(anchor='w', pady=10)
        actions = ttk.Frame(panel)
        actions.pack(fill='x')
        for label, cmd in [('Показать день',self.refresh),('Добавить пару',self.save),
                           ('Резервная копия',lambda: self.status.config(text=backup(db,folder).name))]:
            ttk.Button(actions,text=label,command=cmd).pack(side='left',padx=3)
        ttk.Label(panel,text='Учебные снимки · 1–2 февраля 2027 · группа DEMO-06').pack(anchor='w',pady=8)
        for label, name in [('1. Расписание','first'),('2. Перенос','moved'),('3. Пустой','empty')]:
            ttk.Button(panel,text=label,command=lambda n=name:self.load(n)).pack(side='left',padx=3)
        self.refresh()

    def refresh(self):
        try:
            d = date.fromisoformat(self.fields[0].get()).isoformat()
        except ValueError:
            self.status.config(text='Введите дату ГГГГ-ММ-ДД')
            return
        rows = day(self.db,d)
        self.listing.delete(0,'end')
        for a,b,title,room,group in rows:
            self.listing.insert('end',f'  {a}–{b}     {title}    ·    {room}    ·    {group}')
        self.status.config(text=f'{d}   ·   Занятий: {len(rows)}')

    def save(self):
        d,title,a,b,room = [f.get() for f in self.fields]
        try:
            values = normalize('DEMO-06',title,d+'T'+a,d+'T'+b,ZONE.key,room)
            apply(self.db,{str(uuid4()):values},'manual')
        except ValueError:
            self.status.config(text='Проверьте предмет, аудиторию, дату и время начала и окончания')
            return
        self.fields[1].delete(0,'end')
        self.refresh()

    def load(self,name):
        rows = snapshot(ROOT/'tests/fixtures'/f'{name}.csv')
        new,changed,same = apply(self.db,rows,preview=True)
        if not rows:
            self.status.config(text='Пустой снимок. Расписание сохранено.')
            return
        if messagebox.askokcancel('Демо · Импорт',f'Новых: {new}, изменено: {changed}, без изменений: {same}'):
            apply(self.db,rows)
            self.fields[0].delete(0,'end')
            self.fields[0].insert(0,'2027-02-02' if name=='moved' else '2027-02-01')
            self.refresh()


if __name__ == '__main__':
    with profile(FOLDER) as db:
        window = tk.Tk()
        Today(window,db,FOLDER)
        window.mainloop()
