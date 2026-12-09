"""Генератор презентації MOTOREX (15 слайдів).

Запуск з кореня репозиторію:   pip install python-pptx   і   python3 build_presentation.py
Якщо в lab-reports/image/lab09/ лежать скріншоти (dashboard.png, shop-pagination.png), вони вставляються самі;
якщо ні, на їх місці рамка-заглушка. Результат: MOTOREX_presentation.pptx
"""
import math
import os

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

IMG_DIR = os.path.join('lab-reports', 'image', 'lab09')
OUT = os.environ.get('OUT', 'MOTOREX_presentation.pptx')

C = lambda h: RGBColor.from_string(h)
INK, RED, REDD = C('18181B'), C('DC2626'), C('B91C1C')
BG, WHITE, LINE = C('F4F4F5'), C('FFFFFF'), C('E4E4E7')
MUTED, SOFT = C('52525B'), C('A1A1AA')
GREEN, BLUE, AMBER = C('16A34A'), C('2563EB'), C('D97706')
FONT, MONO = 'Arial', 'Courier New'

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
WARN = []
TOTAL = 15


def est_height(paras, width, default_size):
    total = 0
    for item in paras:
        size = item.get('size', default_size) if isinstance(item, dict) else default_size
        txt = item['text'] if isinstance(item, dict) else item
        indent = 0.3 if (isinstance(item, dict) and item.get('bullet')) else 0
        per_line = max(1, (width - 0.25 - indent) * 72 / (size * 0.56))
        lines = sum(max(1, math.ceil(len(part) / per_line)) for part in txt.split('\n'))
        total += lines * size * 1.22 / 72 + 0.09
    return total


def rect(slide, x, y, w, h, fill=WHITE, line=LINE, shape=MSO_SHAPE.RECTANGLE, lw=0.75, radius=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    return s


def text(slide, x, y, w, h, paras, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font=FONT, check=True, name=''):
    if isinstance(paras, str):
        paras = [paras]
    if check and est_height(paras, w, size) > h + 0.05:
        label = name or (paras[0] if isinstance(paras[0], str) else paras[0]['text'])
        WARN.append(f'{label}: ~{est_height(paras, w, size):.2f} > {h}')
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    for i, item in enumerate(paras):
        spec = item if isinstance(item, dict) else {'text': item}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get('align', align)
        p.space_after = Pt(spec.get('after', 5))
        run = p.add_run()
        run.text = spec['text']
        f = run.font
        f.name = spec.get('font', font)
        f.size = Pt(spec.get('size', size))
        f.bold = spec.get('bold', bold)
        f.color.rgb = spec.get('color', color)
        if spec.get('bullet'):
            pPr = p._p.get_or_add_pPr()
            pPr.set('marL', '285750')
            pPr.set('indent', '-285750')
            clr = etree.SubElement(pPr, qn('a:buClr'))
            etree.SubElement(clr, qn('a:srgbClr')).set('val', 'DC2626')
            etree.SubElement(pPr, qn('a:buChar')).set('char', '•')
    return box


def bullets(items, **kw):
    return [dict(text=t, bullet=True, **kw) for t in items]


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.75, head=True):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if head:
        tail = etree.SubElement(c.line._get_or_add_ln(), qn('a:tailEnd'))
        tail.set('type', 'triangle')
        tail.set('w', 'med')
        tail.set('len', 'med')
    return c


def image_or_placeholder(slide, x, y, w, h, filename, label):
    path = os.path.join(IMG_DIR, filename)
    if os.path.exists(path):
        from PIL import Image
        iw, ih = Image.open(path).size
        scale = min(w / iw, h / ih)
        pw, ph = iw * scale, ih * scale
        px, py = x + (w - pw) / 2, y + (h - ph) / 2
        rect(slide, px - 0.04, py - 0.04, pw + 0.08, ph + 0.08, fill=WHITE, line=LINE)
        slide.shapes.add_picture(path, Inches(px), Inches(py), Inches(pw), Inches(ph))
    else:
        s = rect(slide, x, y, w, h, fill=C('E9E9EC'), line=SOFT, lw=1.25)
        s.line.dash_style = 4
        text(slide, x, y + h / 2 - 0.45, w, 0.9,
             [dict(text='Скріншот', size=16, bold=True, color=MUTED, align=PP_ALIGN.CENTER),
              dict(text=f'{label} ({filename})', size=12, color=MUTED, align=PP_ALIGN.CENTER)],
             anchor=MSO_ANCHOR.MIDDLE, check=False)


def new_slide(n, title, notes, dark=False):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = INK if dark else BG
    if not dark:
        rect(s, 0, 0, 0.22, 7.5, fill=RED, line=None)
        text(s, 0.65, 0.35, 12.0, 0.85, title, size=32, bold=True, anchor=MSO_ANCHOR.MIDDLE, name=f'title {n}')
        rect(s, 0.72, 1.2, 1.1, 0.06, fill=RED, line=None)
        text(s, 0.65, 7.05, 8, 0.3, 'MOTOREX · ЛР9 · ІПЗ-22', size=10, color=SOFT, check=False)
        text(s, 11.6, 7.05, 1.2, 0.3, f'{n} / {TOTAL}', size=10, color=SOFT, align=PP_ALIGN.RIGHT, check=False)
    s.notes_slide.notes_text_frame.text = notes
    return s


def card(slide, x, y, w, h, title, body, accent=RED, size=15, title_size=17):
    rect(slide, x, y, w, h, fill=WHITE, line=LINE)
    rect(slide, x, y, 0.08, h, fill=accent, line=None)
    paras = [dict(text=title, size=title_size, bold=True, after=4)]
    paras += body if isinstance(body, list) else [dict(text=body, size=size, color=MUTED)]
    text(slide, x + 0.2, y + 0.1, w - 0.3, h - 0.2, paras, size=size, name=f'card {title}')


# 1. Титульний
s = new_slide(1, '', 'Максим. Привітатись, назвати проєкт і команду. «MOTOREX це вебзастосунок автомагазину: вітрина для покупця й робочий інструмент для менеджера».', dark=True)
rect(s, 0, 0, 0.35, 7.5, fill=RED, line=None)
text(s, 1.0, 1.7, 11, 1.3, [dict(text='MOTOREX', size=72, bold=True, color=WHITE)], check=False)
text(s, 1.0, 3.0, 11, 1.0, 'Вебзастосунок автомагазину: каталог, замовлення, адмін-панель, REST API', size=26, color=C('D4D4D8'), name='sub')
rect(s, 1.08, 4.05, 1.4, 0.07, fill=RED, line=None)
text(s, 1.0, 4.4, 11, 1.4, [dict(text='Хомич Максим · Жук Діана · Сієнко Володимир', size=22, color=WHITE),
                           dict(text='Група ІПЗ-22 · Лабораторна робота №9: завершення розробки та презентація проєкту', size=16, color=SOFT)], name='team')
text(s, 1.0, 6.5, 11, 0.5, 'Python · Flask · SQLite · REST API · pytest · Docker', size=14, color=SOFT, check=False)

# 2. Проблема
s = new_slide(2, 'Проблема: купити авто швидко й зручно', 'Максим. Покупець витрачає години на кількох сайтах; менеджеру потрібен огляд замовлень. Закінчити фразою: «Потрібна і вітрина, і робочий інструмент».')
card(s, 0.65, 1.7, 3.95, 3.7, 'Покупець', bullets(['Багато сайтів і довгі списки', 'Треба швидко відфільтрувати за маркою, кузовом, пальним, ціною', 'Хоче замовити або записатись на тест-драйв без дзвінків'], size=16, color=MUTED), size=16)
card(s, 4.85, 1.7, 3.95, 3.7, 'Менеджер автосалону', bullets(['Замовлення, відгуки й заявки розкидані по різних місцях', 'Немає картини продажів: що купують, скільки заробили', 'Дані треба вивантажити в Excel для звітів'], size=16, color=MUTED), accent=INK, size=16)
card(s, 9.05, 1.7, 3.65, 3.7, 'Чому це актуально', bullets(['Онлайн-замовлення стали нормою', 'Власник хоче бачити цифри без ручної роботи', 'Рішення має працювати в хмарі'], size=16, color=MUTED), accent=AMBER, size=16)
rect(s, 0.65, 5.7, 12.05, 0.9, fill=INK, line=None)
text(s, 0.85, 5.7, 11.7, 0.9, 'Цільова аудиторія: покупці автомобілів і команда автосалону', size=20, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE, name='aud')

# 3. Рішення
s = new_slide(3, 'Рішення: MOTOREX', 'Максим. Коротко про цінність: каталог, замовлення, адмінка з цифрами, API. Унікальне: усе працює в Docker і в хмарі, а адмін бачить аналітику й експортує дані.')
for i, (t, b) in enumerate([('Каталог', 'Пошук, фільтри, сортування, пагінація'), ('Замовлення', 'Кошик, оформлення, тест-драйв, кабінет'),
                            ('Адмін-панель', 'Аналітика продажів, керування, експорт'), ('REST API', 'v1 (CRUD) і v2 (пошук), Swagger')]):
    x, y = 0.65 + (i % 2) * 3.2, 1.7 + (i // 2) * 2.45
    rect(s, x, y, 3.0, 2.25, fill=WHITE, line=LINE)
    rect(s, x, y, 3.0, 0.08, fill=RED, line=None)
    text(s, x + 0.15, y + 0.3, 2.7, 0.5, t, size=20, bold=True, name=t)
    text(s, x + 0.15, y + 0.9, 2.7, 1.2, b, size=15, color=MUTED, name=b)
image_or_placeholder(s, 7.2, 1.7, 5.5, 3.6, 'shop-pagination.png', 'Каталог MOTOREX')
text(s, 7.2, 5.5, 5.5, 1.3, [dict(text='Унікальні особливості', size=16, bold=True)] + bullets(['Працює у Docker і в хмарі', 'Аналітика й експорт для менеджера'], size=14, color=MUTED), size=14, name='uniq')

# 4. Стек
s = new_slide(4, 'Технологічний стек', 'Максим. Обґрунтувати: Flask простий і читабельний; SQLite без окремого сервера; Tailwind без збірки фронтенду; Docker дає однакове середовище скрізь.')
rows = [('Клієнт', 'HTML · Tailwind CSS 4 · JavaScript', 'Адаптивна верстка без збірки фронтенду'),
        ('Сервер', 'Python 3.13 · Flask 3 · Jinja2 · Gunicorn', 'Простий фреймворк, Blueprint-и, промисловий WSGI-сервер'),
        ('База даних', 'SQLite (sqlite3)', 'Один файл, без окремого сервера, транзакції й зовнішні ключі'),
        ('API', 'REST v1/v2 · flasgger (Swagger)', 'Документація прямо з коду'),
        ('Якість', 'pytest · pytest-cov · unittest', 'Unit та integration тести з тимчасовою БД'),
        ('Інфраструктура', 'Git/GitHub · Docker Compose · Nginx', 'Однаковий запуск скрізь, volume для бази')]
for i, (layer, tech, why) in enumerate(rows):
    y = 1.6 + i * 0.86
    rect(s, 0.65, y, 12.05, 0.76, fill=WHITE, line=LINE)
    rect(s, 0.65, y, 2.2, 0.76, fill=INK, line=None)
    text(s, 0.7, y, 2.1, 0.76, layer, size=16, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE, name=layer)
    text(s, 3.0, y, 4.9, 0.76, tech, size=15, bold=True, anchor=MSO_ANCHOR.MIDDLE, name=tech)
    text(s, 8.0, y, 4.6, 0.76, why, size=13, color=MUTED, anchor=MSO_ANCHOR.MIDDLE, name=why)
text(s, 0.65, 6.78, 12, 0.3, 'Хостинг: PythonAnywhere (SQLite зберігається), альтернатива: Render з Dockerfile', size=12, color=MUTED, check=False)

# 5. Архітектура
s = new_slide(5, 'Архітектура системи', 'Максим. Пройти по стрілках зліва направо: браузер, Nginx (опційно), Gunicorn, Flask із сайтом і REST API, models.py, SQLite у volume. Окремо: /health перевіряє, що база відповідає.')
def node(x, y, w, h, title, sub, fill=WHITE, tcol=INK, scol=MUTED):
    rect(s, x, y, w, h, fill=fill, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
    text(s, x + 0.05, y + 0.1, w - 0.1, 0.45, title, size=16, bold=True, color=tcol, align=PP_ALIGN.CENTER, name=title)
    text(s, x + 0.05, y + 0.55, w - 0.1, h - 0.6, sub, size=12, color=scol, align=PP_ALIGN.CENTER, name=sub)
node(0.65, 2.0, 2.0, 1.5, 'Браузер', 'HTML, Tailwind CSS, JavaScript')
node(3.15, 2.0, 1.9, 1.5, 'Nginx', 'reverse proxy, /static/ (опційно)')
node(5.55, 2.0, 1.9, 1.5, 'Gunicorn', '2 воркери × 4 потоки')
node(7.95, 1.65, 2.4, 2.2, 'Flask', 'сайт (Jinja2) і REST API v1 / v2, Swagger, обробка помилок', fill=INK, tcol=WHITE, scol=C('D4D4D8'))
node(10.85, 2.0, 1.85, 1.5, 'models.py', 'SQL-запити, індекси')
for x1, x2 in [(2.65, 3.15), (5.05, 5.55), (7.45, 7.95), (10.35, 10.85)]:
    arrow(s, x1, 2.75, x2, 2.75)
node(10.85, 4.4, 1.85, 1.5, 'SQLite', 'database.db у Docker volume', fill=RED, tcol=WHITE, scol=WHITE)
arrow(s, 11.775, 3.5, 11.775, 4.4)
node(5.55, 4.4, 4.8, 1.5, 'Додаткові модулі', 'analytics.py: статистика · routes/export.py: CSV та JSON · /health: перевірка бази для Docker і Render')
arrow(s, 9.15, 3.85, 9.15, 4.4)
rect(s, 0.65, 4.4, 4.5, 1.5, fill=WHITE, line=LINE)
text(s, 0.8, 4.5, 4.2, 1.4, [dict(text='Шлях запиту', size=15, bold=True)] + bullets(['браузер → Gunicorn → маршрут Flask', 'models.py → SQLite', 'відповідь: HTML-сторінка або JSON'], size=13, color=MUTED), size=13, name='path')
text(s, 0.65, 6.2, 12, 0.6, 'Для хмари достатньо Gunicorn + Flask: Nginx потрібен лише в Docker-режимі з профілем nginx', size=13, color=MUTED, check=False)

# 6. Покупець
s = new_slide(6, 'Основний функціонал: покупець', 'Вова. Показати на скріншоті каталог і коротко пройтись по пунктах. Наголосити: ціна в замовленні береться з бази, а не з браузера.')
text(s, 0.65, 1.6, 5.7, 4.8, bullets(['Каталог: пошук за маркою, моделлю, описом', 'Фільтри: марка, кузов, пальне, коробка, ціна', 'Кошик з обмеженням кількості та перевіркою даних', 'Замовлення: ціна на момент покупки зберігається', 'Запис на тест-драйв (дата не в минулому)', 'Реєстрація, вхід, особистий кабінет з історією', 'Форма зворотного зв’язку'], size=17, after=9), size=17, name='buyer')
image_or_placeholder(s, 6.7, 1.6, 6.0, 4.9, 'shop-pagination.png', 'Каталог з пагінацією')

# 7. Адмін і API
s = new_slide(7, 'Основний функціонал: адмін і API', 'Вова. Адмін керує всім з одного місця; API віддає ті ж дані в JSON. 424 тести проходять.')
card(s, 0.65, 1.65, 5.9, 2.5, 'Адмін-панель', bullets(['Керування авто, замовленнями, заявками, відгуками', 'Ролі користувачів: client та admin', 'Захист: вхід і перевірка ролі на кожній сторінці'], size=15, color=MUTED), size=15)
card(s, 0.65, 4.35, 5.9, 2.5, 'REST API і якість', bullets(['v1: повний CRUD, v2: пошук, сортування, пагінація', 'Єдиний JSON-формат помилок, Swagger UI (/apidocs/)', '424 автотести: unit та integration (pytest)'], size=15, color=MUTED), accent=INK, size=15)
image_or_placeholder(s, 6.85, 1.65, 5.85, 5.2, 'dashboard.png', 'Адмін-панель')

# 8. Нові функції
s = new_slide(8, 'Нові функції (ЛР9)', 'Вова. Шість нових функцій. Для кожної одне речення: що робить і навіщо. Вони закривають реальні потреби менеджера й покупця.')
for i, (n, t, b) in enumerate([('1', 'Аналітика', 'Виручка, середній чек, топ марок, статуси замовлень'),
         ('2', 'Експорт', 'CSV для Excel та JSON; захист від CSV-ін’єкцій'),
         ('3', 'Пагінація', '6 авто на сторінці, фільтри зберігаються в посиланнях'),
         ('4', 'Оптимізація', '12 індексів SQLite, LIMIT/OFFSET, lazy loading'),
         ('5', 'Тости й спінер', 'Повідомлення зникають самі, індикатор на кнопках'),
         ('6', 'Наявність і безпека', 'Авто без наявності не замовити; заголовки безпеки')]):
    x, y = 0.65 + (i % 3) * 4.1, 1.65 + (i // 3) * 2.45
    rect(s, x, y, 3.9, 2.25, fill=WHITE, line=LINE)
    rect(s, x + 0.2, y + 0.2, 0.6, 0.6, fill=RED, line=None, shape=MSO_SHAPE.OVAL)
    text(s, x + 0.2, y + 0.2, 0.6, 0.6, n, size=20, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, check=False)
    text(s, x + 0.95, y + 0.2, 2.85, 0.6, t, size=16, bold=True, anchor=MSO_ANCHOR.MIDDLE, name=t)
    text(s, x + 0.2, y + 1.0, 3.55, 1.15, b, size=15, color=MUTED, name=b)
text(s, 0.65, 6.6, 12, 0.4, 'Також виправлено помилки: наявність авто, символи % і _ у пошуку, сторінка 500, пароль у логах', size=13, color=MUTED, check=False)

# 9. БД
s = new_slide(9, 'Структура бази даних', 'Максим. 6 таблиць. order_items зв’язує замовлення й авто (багато до багатьох) і зберігає ціну на момент покупки. CASCADE, RESTRICT, SET NULL гарантують цілісність. 12 індексів прискорюють фільтри й JOIN.')
def entity(x, y, w, name, fields, color=INK):
    h = 0.42 + 0.285 * len(fields) + 0.1
    rect(s, x, y, w, h, fill=WHITE, line=SOFT)
    rect(s, x, y, w, 0.42, fill=color, line=None)
    text(s, x, y, w, 0.42, name, size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=MONO, check=False)
    for i, f in enumerate(fields):
        text(s, x + 0.05, y + 0.45 + i * 0.285, w - 0.1, 0.28, f, size=11, color=INK if 'PK' in f else MUTED, bold='PK' in f, font=MONO, check=False)
W = 2.6
entity(0.65, 1.55, W, 'users', ['id          PK', 'name', 'email        UK', 'password_hash', 'role'])
entity(3.95, 1.55, W, 'orders', ['id          PK', 'user_id      FK', 'customer_name', 'total_price', 'status'])
entity(7.25, 1.55, W, 'order_items', ['id          PK', 'order_id     FK', 'car_id       FK', 'quantity', 'unit_price'])
entity(10.4, 1.55, 2.3, 'cars', ['id        PK', 'brand, name', 'body_type', 'price', 'in_stock'], color=RED)
entity(0.65, 4.4, W, 'feedback', ['id          PK', 'name, email', 'message', 'is_processed', 'created_at'])
entity(5.2, 4.4, W, 'test_drives', ['id          PK', 'car_id       FK', 'user_id      FK', 'preferred_date', 'status'])
for (x1, y1, x2, y2, lab, lx, ly) in [(3.25, 2.5, 3.95, 2.5, '1 : N', 3.27, 2.15), (6.55, 2.5, 7.25, 2.5, '1 : N', 6.57, 2.15), (9.85, 2.5, 10.4, 2.5, 'N : 1', 9.78, 2.15)]:
    arrow(s, x1, y1, x2, y2, head=False, color=INK, width=2)
    text(s, lx, ly, 0.9, 0.3, lab, size=10, bold=True, color=REDD, check=False)
arrow(s, 1.95, 3.5, 5.6, 4.4, head=False, color=SOFT, width=1.5)
arrow(s, 10.9, 3.5, 7.4, 4.4, head=False, color=SOFT, width=1.5)
rect(s, 8.5, 4.4, 4.2, 2.3, fill=INK, line=None)
text(s, 8.65, 4.5, 3.9, 2.2, [dict(text='Правила цілісності', size=15, bold=True, color=WHITE)] + bullets(['замовлення → позиції: CASCADE', 'авто в замовленні: RESTRICT', 'користувач → замовлення: SET NULL', '12 індексів, паролі лише як хеші'], size=13, color=C('D4D4D8')), size=13, name='rules')

# 10. API
s = new_slide(10, 'API endpoints', 'Максим. Показати основні адреси v1 і v2 та службові. Усі помилки під /api/ повертаються як JSON з кодом і списком проблем. Swagger UI на /apidocs/.')
api = [('GET', '/api/v1/cars', 'список авто', GREEN), ('POST', '/api/v1/cars', 'створити авто (201)', BLUE),
       ('PATCH', '/api/v1/cars/<id>', 'часткове оновлення', AMBER), ('DELETE', '/api/v1/cars/<id>', 'видалити (204 або 409)', REDD),
       ('POST', '/api/v1/orders', 'створити замовлення', BLUE), ('PATCH', '/api/v1/orders/<id>/status', 'змінити статус', AMBER),
       ('GET', '/api/v2/cars?q=toyota&sort=price_asc&page=2', 'пошук, сортування, пагінація', GREEN),
       ('GET', '/admin/export/cars/csv', 'експорт (лише адмін)', GREEN), ('GET', '/health', 'стан застосунку й бази', GREEN)]
for i, (m_, uri, d, col) in enumerate(api):
    y = 1.55 + i * 0.6
    rect(s, 0.65, y, 8.9, 0.52, fill=WHITE, line=LINE)
    rect(s, 0.65, y, 1.15, 0.52, fill=col, line=None)
    text(s, 0.65, y, 1.15, 0.52, m_, size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, check=False)
    text(s, 1.9, y, 4.6, 0.52, uri, size=11, font=MONO, anchor=MSO_ANCHOR.MIDDLE, bold=True, check=False)
    text(s, 6.55, y, 2.95, 0.52, d, size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE, name=d)
card(s, 9.85, 1.55, 2.85, 2.5, 'Коди відповідей', bullets(['200 OK, 201 Created', '204 No Content', '400 валідація', '404 не знайдено', '409 конфлікт'], size=13, color=MUTED), size=13, title_size=16)
card(s, 9.85, 4.25, 2.85, 2.7, 'Формат помилки', [dict(text='{ "error": "...",\n  "status_code": 400,\n  "details": [ ... ] }', size=11, font=MONO, color=MUTED)], accent=INK, size=11, title_size=16)

# 11. Виклики
s = new_slide(11, 'Технічні виклики та рішення', 'Діана. Чотири проблеми і як їх розв’язали. Наприкінці: розглядали PostgreSQL та кеш у пам’яті, але відклали: для навчального проєкту це зайве й ризиковане.')
for i, (t, problem, solution) in enumerate([
      ('SQLite у хмарі', 'На Render файлова система тимчасова: база зникає при перезапуску', 'Docker volume та AUTO_SEED=1: демо-дані повертаються самі'),
      ('Запуск через Gunicorn', 'Міграції не повинні виконуватись двічі; WORKER TIMEOUT', 'init_db() на рівні модуля, --preload та --threads 4'),
      ('Права доступу в контейнері', 'Контейнер без root не міг писати в папку бази', 'chown для /app/data; відновлення через restore.db'),
      ('Тести й робоча база', 'Імпорт app міг торкнутись справжньої db.sqlite', 'DATABASE_PATH задається до import app; окрема БД для кожного тесту')]):
    y = 1.6 + i * 1.3
    rect(s, 0.65, y, 12.05, 1.2, fill=WHITE, line=LINE)
    text(s, 0.8, y + 0.1, 2.9, 1.0, t, size=16, bold=True, anchor=MSO_ANCHOR.MIDDLE, name=t)
    text(s, 3.8, y + 0.05, 4.3, 1.1, [dict(text='Проблема', size=11, bold=True, color=REDD, after=2), dict(text=problem, size=13, color=MUTED)], size=13, name=problem)
    arrow(s, 8.2, y + 0.6, 8.65, y + 0.6, color=RED, width=2.5)
    text(s, 8.75, y + 0.05, 3.85, 1.1, [dict(text='Рішення', size=11, bold=True, color=GREEN, after=2), dict(text=solution, size=13)], size=13, name=solution)

# 12. Код
s = new_slide(12, 'Цікаве технічне рішення: безпечний пошук', 'Діана. Умова збирається з частин, значення йдуть окремо через ?, тому SQL-ін’єкція неможлива. Той самий код рахує кількість і бере одну сторінку. Сортування лише з білого списку. Другий приклад: safe_cell в експорті CSV.')
rect(s, 0.65, 1.55, 7.2, 5.35, fill=INK, line=None)
code = ("# models.py (спрощено)\n"
        "def _car_filters(q, brand, fuel, ...):\n"
        "    conditions, params = [], []\n"
        "    if q:\n"
        "        pattern = f'%{_escape_like(q)}%'\n"
        "        conditions.append(\"name LIKE ? ESCAPE '\\\\'\")\n"
        "        params.append(pattern)\n"
        "    if fuel:\n"
        "        conditions.append('fuel = ?')\n"
        "        params.append(fuel)\n"
        "    where = ' WHERE ' + ' AND '.join(conditions)\n"
        "    return where, params\n\n"
        "sql = 'SELECT * FROM cars' + where\n"
        "sql += ' ORDER BY ' + SORT_OPTIONS[sort][1]\n"
        "sql += ' LIMIT ? OFFSET ?'")
text(s, 0.8, 1.65, 6.95, 5.2, [dict(text=ln if ln else ' ', size=12.5, font=MONO, color=C('E4E4E7'), after=1) for ln in code.split('\n')], size=12.5, check=False)
text(s, 8.15, 1.55, 4.55, 5.35, [dict(text='Чому це добре', size=18, bold=True, after=8)] + bullets([
    'Значення фільтрів передаються окремим списком через ?: SQL-ін’єкція неможлива', 'Символи % і _ екрануються (ESCAPE)',
    'Сортування береться лише з білого списку SORT_OPTIONS', 'Одна функція дає і кількість (COUNT), і одну сторінку (LIMIT/OFFSET)',
    'Схожий захист в експорті: safe_cell не дає Excel виконати формулу'], size=14, after=8), size=14, name='why')

# 13. Демо
s = new_slide(13, 'Демонстрація (live)', 'Вова та Діана по черзі, 4 хвилини. Сценарій: каталог → кошик → замовлення → аналітика → експорт → помилки. Запасний план: відео демо і скріншоти.')
for i, (n, t, b) in enumerate([('1', 'Каталог', 'Фільтр за пальним, сортування, сторінка 2'), ('2', 'Кошик і замовлення', 'Зелений тост, помилка валідації: червоний'),
         ('3', 'Адмін-панель', 'Аналітика, зміна статусу замовлення'), ('4', 'Експорт', 'CSV для замовлень, відкрити в Excel'),
         ('5', 'Помилки', '404 без технічних подробиць; /health; /apidocs/'), ('6', 'Якість', 'docker compose ps: healthy; pytest: 424 passed')]):
    x, y = 0.65 + (i % 3) * 4.1, 1.65 + (i // 3) * 2.3
    rect(s, x, y, 3.9, 2.1, fill=WHITE, line=LINE)
    rect(s, x, y, 3.9, 0.08, fill=RED, line=None)
    text(s, x + 0.2, y + 0.25, 0.7, 0.7, n, size=34, bold=True, color=RED, check=False)
    text(s, x + 0.95, y + 0.3, 2.85, 0.6, t, size=18, bold=True, anchor=MSO_ANCHOR.MIDDLE, name=t)
    text(s, x + 0.2, y + 1.05, 3.55, 1.0, b, size=14, color=MUTED, name=b)
rect(s, 0.65, 6.3, 12.05, 0.65, fill=INK, line=None)
text(s, 0.85, 6.3, 11.7, 0.65, 'Запасний план: відео демонстрації та скріншоти; локальна копія в Docker на localhost:5000', size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE, name='backup')

# 14. Розвиток
s = new_slide(14, 'Можливості розвитку', 'Діана. Три горизонти: найближче (безпека й CI), далі (PostgreSQL, оплата), ідеї (інтеграції, галерея). SQLite обмежує одну копію застосунку.')
for i, (t, col, items) in enumerate([
        ('Найближче', RED, ['Автентифікація для запису через API', 'Обмеження кількості запитів (rate limiting)', 'CI: pytest у GitHub Actions', 'Пагінація API v2 на рівні SQL']),
        ('Далі', INK, ['PostgreSQL замість SQLite', 'Кілька копій застосунку за балансувальником', 'Онлайн-оплата замовлення', 'Email-повідомлення клієнтам']),
        ('Ідеї', AMBER, ['Галерея фото для кожного авто', 'Порівняння авто та обране', 'Інтеграція із зовнішніми каталогами', 'Мобільний застосунок на основі API'])]):
    x = 0.65 + i * 4.1
    rect(s, x, 1.65, 3.9, 5.1, fill=WHITE, line=LINE)
    rect(s, x, 1.65, 3.9, 0.7, fill=col, line=None)
    text(s, x, 1.65, 3.9, 0.7, t, size=20, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, check=False)
    text(s, x + 0.2, 2.55, 3.5, 4.1, bullets(items, size=16, after=12), size=16, name=t)

# 15. Висновки
s = new_slide(15, '', 'Діана. Підсумок цифрами, навички, посилання. Подякувати за увагу й запросити до запитань.', dark=True)
rect(s, 0, 0, 0.35, 7.5, fill=RED, line=None)
text(s, 1.0, 0.6, 11.5, 0.9, 'Висновки', size=40, bold=True, color=WHITE, check=False)
for i, (num, lab) in enumerate([('6', 'нових функцій'), ('424', 'автотести проходять'), ('12', 'індексів SQLite'), ('2', 'версії REST API')]):
    x = 1.0 + i * 2.9
    rect(s, x, 1.8, 2.65, 1.7, fill=C('27272A'), line=None)
    text(s, x, 1.85, 2.65, 0.9, num, size=44, bold=True, color=RED, align=PP_ALIGN.CENTER, check=False)
    text(s, x, 2.75, 2.65, 0.6, lab, size=15, color=C('D4D4D8'), align=PP_ALIGN.CENTER, name=lab)
text(s, 1.0, 3.85, 11.4, 2.2, bullets(['Повноцінний застосунок: сайт, адмін-панель, REST API, тести, Docker, хмарний деплой', 'Навички: Flask, SQLite, REST, pytest, Docker, робота в команді та з Git', 'Найбільше навчились: SQLite у хмарі, тести як страховка, документація як частина продукту'], size=18, color=WHITE, after=10), size=18, name='concl')
text(s, 1.0, 6.1, 11.4, 0.9, [dict(text='github.com/Maksimka111222/auto_shop', size=16, color=SOFT, after=2),
                             dict(text='Дякуємо за увагу! Запитання?', size=26, bold=True, color=WHITE)], size=16, check=False)

prs.save(OUT)
print('Збережено', OUT, 'слайдів:', len(prs.slides))
if WARN:
    print('Можливе переповнення тексту:', *WARN, sep='\n  ')
