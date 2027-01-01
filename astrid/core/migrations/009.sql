BEGIN IMMEDIATE;
CREATE TABLE astrid_courses(
 id TEXT PRIMARY KEY, ordinal INTEGER NOT NULL UNIQUE CHECK(ordinal>0),
 title TEXT NOT NULL, short_title TEXT NOT NULL,
 archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))
) WITHOUT ROWID;
INSERT INTO astrid_courses(id,ordinal,title,short_title) VALUES
('study-1',1,'Анатомия человека - анатомия головы и шеи','Анатомия'),
('study-2',2,'Гистология, эмбриология, цитология - гистология полости рта','Гистология'),
('study-3',3,'Сопротивление стоматологических материалов и биомеханика зубочелюстного сегмента','Биомеханика'),
('study-4',4,'Латинский язык','Латинский язык'),
('study-5',5,'Иностранный язык','Иностранный язык'),
('study-6',6,'История медицины','История медицины'),
('study-7',7,'Безопасность жизнедеятельности','Безопасность жизнедеятельности'),
('study-8',8,'История России','История России'),
('study-9',9,'Биологическая химия - биохимия полости рта','Биохимия'),
('study-10',10,'Нормальная физиология - физиология челюстно-лицевой области','Физиология'),
('study-11',11,'Философия','Философия'),
('study-12',12,'Пропедевтика стоматологических заболеваний','Пропедевтика'),
('study-13',13,'Физическая культура и спорт','Физическая культура'),
('study-14',14,'Прикладная химия в стоматологии','Прикладная химия'),
('study-15',15,'Физическая подготовка (элективные модули)','Физическая подготовка'),
('study-16',16,'Грамматика русского языка/Научный стиль речи','Научный стиль речи');
CREATE VIEW astrid_course_summary AS
 SELECT c.id,c.title,c.ordinal,
 (SELECT count(*) FROM astrid_objects o WHERE o.subject=c.id AND o.status='active'
 AND o.stream='memory' AND o.kind NOT IN ('progress','term','question')) materials,
 (SELECT count(*) FROM astrid_agenda a WHERE a.subject=c.id AND a.status='active') open_tasks,
 (SELECT count(*) FROM astrid_assessments r WHERE r.subject=c.id) attempts,
 (SELECT avg(grade) FROM astrid_grades g WHERE g.subject=c.id) average_grade
 FROM astrid_courses c WHERE NOT c.archived;
PRAGMA user_version=9;
COMMIT;
