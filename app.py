import sqlite3
from datetime import date, datetime, timedelta
from calendar import monthrange, month_name

from flask import Flask, request, redirect, url_for, abort, render_template_string

app = Flask(__name__)
DB = "mood.db"

# Настроения с цветами и свечением
MOODS = {
    "great": {"emoji": "😄", "label": "Отлично", "score": 5, "color": "#22c55e", "glow": "rgba(34,197,94,.55)"},
    "good":  {"emoji": "🙂", "label": "Хорошо",  "score": 4, "color": "#166534", "glow": "rgba(22,101,52,.55)"},
    "meh":   {"emoji": "😐", "label": "Норм",    "score": 3, "color": "#3b82f6", "glow": "rgba(59,130,246,.55)"},
    "sad":   {"emoji": "🙁", "label": "Грустно", "score": 2, "color": "#1e3a8a", "glow": "rgba(30,58,138,.55)"},
    "awful": {"emoji": "😫", "label": "Ужасно",  "score": 1, "color": "#ef4444", "glow": "rgba(239,68,68,.55)"},
}

def get_conn():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                day TEXT PRIMARY KEY,
                mood TEXT NOT NULL,
                note TEXT,
                created TEXT NOT NULL,
                updated TEXT NOT NULL
            )
        """)

@app.context_processor
def inject_globals():
    return {"MOODS": MOODS, "today": date.today().isoformat()}

# ============================================================
#  БАЗОВЫЙ ШАБЛОН (Бургер-меню + Видео-фон)
# ============================================================
BASE = """
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{% block title %}MOOD{% endblock %}</title>
<style>
  :root {
    --bg: #06070a; --panel: rgba(13, 17, 23, 0.85); --panel-2: rgba(18, 24, 31, 0.7);
    --line: #1f2937; --text: #e5e7eb; --muted: #6b7280;
    --lime: #c6ff00; --pink: #ff2d92; --cyan: #00f0ff;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; }
  body {
    font-family: "JetBrains Mono", ui-monospace, monospace;
    background: var(--bg); color: var(--text); min-height: 100vh;
    overflow-x: hidden;
  }

  /* Видео-фон */
  .video-bg {
    position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
    object-fit: cover; z-index: -2; opacity: 0.2; pointer-events: none;
  }
  .video-overlay {
    position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
    background: radial-gradient(circle at center, transparent 0%, #06070a 90%);
    z-index: -1; pointer-events: none;
  }

  a { color: inherit; text-decoration: none; }
  button { font-family: inherit; }

  header {
    position: sticky; top: 0; z-index: 50;
    display: flex; align-items: center; justify-content: space-between;
    padding: 1rem 1.25rem; background: rgba(6,7,10,.85);
    backdrop-filter: blur(10px); border-bottom: 1px solid var(--line);
  }
  .logo { font-weight: 900; letter-spacing: .15em; font-size: 1.1rem; color: var(--lime); }
  .logo::before { content: "▮ "; color: var(--pink); }

  .burger {
    width: 48px; height: 48px; display: flex; flex-direction: column;
    justify-content: center; align-items: center; gap: 6px; cursor: pointer;
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    transition: border-color .2s, box-shadow .2s;
  }
  .burger:hover { border-color: var(--lime); box-shadow: 0 0 0 3px rgba(198,255,0,.15); }
  .burger span { width: 22px; height: 2px; background: var(--text); transition: transform .25s, opacity .25s, background .25s; }
  .burger.open span:nth-child(1) { transform: translateY(8px) rotate(45deg); background: var(--lime); }
  .burger.open span:nth-child(2) { opacity: 0; }
  .burger.open span:nth-child(3) { transform: translateY(-8px) rotate(-45deg); background: var(--lime); }

  .nav-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,.6);
    opacity: 0; pointer-events: none; transition: opacity .25s; z-index: 90;
  }
  .nav-overlay.show { opacity: 1; pointer-events: auto; }

  nav.drawer {
    position: fixed; top: 0; right: 0; bottom: 0; width: min(340px, 88vw);
    background: var(--panel); border-left: 1px solid var(--line);
    transform: translateX(100%); transition: transform .3s cubic-bezier(.2,.8,.2,1);
    z-index: 100; padding: 1.5rem; display: flex; flex-direction: column; gap: .5rem;
    backdrop-filter: blur(15px);
  }
  nav.drawer.open { transform: translateX(0); }
  nav.drawer h3 { color: var(--muted); font-size: .75rem; letter-spacing: .25em; text-transform: uppercase; margin-bottom: .75rem; }
  nav.drawer a {
    display: flex; align-items: center; gap: .75rem; padding: 1rem;
    border-radius: 10px; background: var(--panel-2); border: 1px solid transparent;
    font-weight: 600; letter-spacing: .05em; transition: border-color .2s, transform .15s, color .2s;
  }
  nav.drawer a:hover { border-color: var(--lime); color: var(--lime); transform: translateX(-4px); }
  nav.drawer a .icon { color: var(--pink); font-size: 1.1rem; }
  nav.drawer .close { align-self: flex-end; cursor: pointer; background: none; border: none; color: var(--muted); font-size: 1.5rem; padding: .25rem .5rem; margin-bottom: 1rem; }
  nav.drawer .close:hover { color: var(--lime); }
  nav.drawer .foot { margin-top: auto; color: var(--muted); font-size: .75rem; border-top: 1px solid var(--line); padding-top: 1rem; }

  main { max-width: 900px; margin: 0 auto; padding: 2rem 1.25rem 4rem; }
  {% block styles %}{% endblock %}
</style>
</head>
<body>
<video class="video-bg" autoplay muted loop playsinline>
  <source src="https://cdn.pixabay.com/video/2023/10/22/186333-876434233_large.mp4" type="video/mp4">
</video>
<div class="video-overlay"></div>

<header>
  <a class="logo" href="/">MOOD.</a>
  <button class="burger" id="burger" aria-label="Меню" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
</header>
<div class="nav-overlay" id="navOverlay"></div>
<nav class="drawer" id="drawer">
  <button class="close" id="navClose" aria-label="Закрыть">✕</button>
  <h3>// Навигация</h3>
  <a href="/"><span class="icon">◆</span> Сегодня</a>
  <a href="/calendar"><span class="icon">▦</span> Календарь</a>
  <a href="/stats"><span class="icon">📊</span> Статистика</a>
  <div class="foot">MOOD — дневник настроения</div>
</nav>
<main>{% block content %}{% endblock %}</main>
<script>
  const burger = document.getElementById('burger');
  const drawer = document.getElementById('drawer');
  const overlay = document.getElementById('navOverlay');
  const closeBtn = document.getElementById('navClose');
  function toggleMenu(open) {
    burger.classList.toggle('open', open);
    drawer.classList.toggle('open', open);
    overlay.classList.toggle('show', open);
    burger.setAttribute('aria-expanded', open);
    document.body.style.overflow = open ? 'hidden' : '';
  }
  burger.addEventListener('click', () => toggleMenu(!drawer.classList.contains('open')));
  overlay.addEventListener('click', () => toggleMenu(false));
  closeBtn.addEventListener('click', () => toggleMenu(false));
  document.addEventListener('keydown', e => { if (e.key === 'Escape') toggleMenu(false); });
</script>
</body>
</html>
"""

# ============================================================
#  ГЛАВНАЯ
# ============================================================
HOME = BASE.replace("{% block title %}MOOD{% endblock %}", "Сегодня — MOOD").replace(
    "{% block styles %}{% endblock %}", """
h1 { font-size: clamp(1.6rem, 4vw, 2.4rem); font-weight: 900; letter-spacing: -.02em; }
h1 .accent { color: var(--lime); }
.lead { color: var(--muted); margin-top: .5rem; }

.card {
  position: relative; margin-top: 2rem; padding: 1.5rem;
  border-radius: 14px; background: var(--panel); border: 1px solid var(--line);
  overflow: hidden; transition: box-shadow .3s, border-color .3s;
}
.card::before {
  content: ""; position: absolute; top: 0; right: 0;
  width: 0; height: 0; border-style: solid;
  border-width: 0 70px 70px 0;
  border-color: transparent var(--corner, var(--lime)) transparent transparent;
  opacity: 0; transition: opacity .3s; pointer-events: none;
}
.card.has-mood::before { opacity: 1; }
.card.has-mood { box-shadow: 0 0 0 1px var(--glow-color, transparent), 0 0 32px var(--glow-color, transparent); border-color: var(--corner, var(--line)); }

.moods { display: grid; grid-template-columns: repeat(5, 1fr); gap: .5rem; margin-top: 1rem; }
.mood-opt { position: relative; cursor: pointer; }
.mood-opt input { position: absolute; opacity: 0; pointer-events: none; }
.mood-opt .box {
  position: relative; display: flex; flex-direction: column; align-items: center; gap: .35rem;
  padding: 1rem .5rem; border-radius: 12px; background: var(--panel-2);
  border: 2px solid transparent; overflow: hidden;
  transition: border-color .25s, transform .15s, background .25s, box-shadow .25s;
}
.mood-opt .box::after {
  content: ""; position: absolute; top: 0; right: 0;
  width: 0; height: 0; border-style: solid;
  border-width: 0 32px 32px 0;
  border-color: transparent var(--m, transparent) transparent transparent;
  opacity: 0; transition: opacity .2s;
}
.mood-opt:hover .box::after { opacity: 1; }
.mood-opt:hover .box {
  transform: translateY(-2px);
  box-shadow: 0 0 20px var(--m-glow, transparent);
  border-color: var(--m, var(--line));
}
.mood-opt .emoji { font-size: 1.8rem; }
.mood-opt .lbl { font-size: .7rem; color: var(--muted); letter-spacing: .05em; }

.mood-opt input:checked + .box {
  border-color: var(--m, var(--lime));
  background: rgba(255,255,255,.03);
  box-shadow: 0 0 0 1px var(--m, var(--lime)), 0 0 24px var(--m-glow, transparent);
}
.mood-opt input:checked + .box .lbl { color: var(--m, var(--lime)); }
.mood-opt input:checked + .box::after { opacity: 1; }

textarea {
  width: 100%; margin-top: 1rem; min-height: 100px; resize: vertical;
  padding: 1rem; font-size: .95rem; font-family: inherit;
  background: var(--panel-2); color: var(--text);
  border: 1px solid var(--line); border-radius: 12px; transition: border-color .2s, box-shadow .2s;
}
textarea:focus { outline: none; border-color: var(--lime); box-shadow: 0 0 0 4px rgba(198,255,0,.12); }
.btn {
  margin-top: 1rem; padding: .9rem 1.6rem; border-radius: 12px; border: none;
  background: var(--lime); color: #06070a; font-weight: 900; letter-spacing: .05em;
  cursor: pointer; transition: transform .15s, box-shadow .2s;
}
.btn:hover { transform: translateY(-2px); box-shadow: 0 0 24px rgba(198,255,0,.5); }

.recent-title { margin-top: 2.5rem; font-size: .8rem; letter-spacing: .25em; text-transform: uppercase; color: var(--muted); }
.recent { display: flex; flex-direction: column; gap: .5rem; margin-top: 1rem; }
.entry {
  position: relative; display: flex; align-items: center; gap: 1rem;
  padding: .9rem 1.1rem; border-radius: 12px; background: var(--panel);
  border: 1px solid var(--line); overflow: hidden;
  transition: border-color .25s, box-shadow .25s, transform .15s;
}
.entry::after {
  content: ""; position: absolute; top: 0; right: 0;
  width: 0; height: 0; border-style: solid;
  border-width: 0 26px 26px 0;
  border-color: transparent var(--m, transparent) transparent transparent;
  opacity: 0; transition: opacity .2s;
}
.entry:hover { transform: translateX(3px); border-color: var(--m, var(--line)); box-shadow: 0 0 18px var(--m-glow, transparent); }
.entry:hover::after { opacity: 1; }
.entry .e { font-size: 1.4rem; }
.entry .d { color: var(--m, var(--cyan)); font-weight: 700; font-size: .85rem; }
.entry .n { color: var(--muted); font-size: .85rem; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.empty { color: var(--muted); padding: 1.5rem; text-align: center; border: 1px dashed var(--line); border-radius: 12px; margin-top: 1rem; }
""").replace("{% block content %}{% endblock %}", """
<h1>Как ты <span class="accent">сегодня</span>?</h1>
<p class="lead">{{ today }} — отметь настроение и оставь заметку.</p>

<div class="card {% if today_entry %}has-mood{% endif %}" id="mood-card"
     style="--glow-color: {{ MOODS[today_entry.mood].glow if today_entry else 'transparent' }};
            --corner: {{ MOODS[today_entry.mood].color if today_entry else 'transparent' }};">
  <form method="post" action="/save">
    <input type="hidden" name="day" value="{{ today }}">
    <div class="moods">
      {% for key, m in MOODS.items() %}
        <label class="mood-opt" style="--m: {{ m.color }}; --m-glow: {{ m.glow }};">
          <input type="radio" name="mood" value="{{ key }}"
            data-color="{{ m.color }}" data-glow="{{ m.glow }}"
            {% if today_entry and today_entry.mood == key %}checked{% endif %} required>
          <span class="box">
            <span class="emoji">{{ m.emoji }}</span>
            <span class="lbl">{{ m.label }}</span>
          </span>
        </label>
      {% endfor %}
    </div>
    <textarea name="note" placeholder="Что произошло за день? (необязательно)"
      maxlength="500">{{ today_entry.note if today_entry else '' }}</textarea>
    <button class="btn" type="submit">
      {% if today_entry %}↻ Обновить{% else %}＋ Сохранить{% endif %}
    </button>
  </form>
</div>

<div class="recent-title">// последние 7 записей</div>
{% if recent %}
  <div class="recent">
    {% for e in recent %}
      <a class="entry" href="/calendar?y={{ e.day[:4] }}&m={{ e.day[5:7] }}"
         style="--m: {{ MOODS[e.mood].color }}; --m-glow: {{ MOODS[e.mood].glow }};">
        <span class="e">{{ MOODS[e.mood].emoji }}</span>
        <span class="d">{{ e.day }}</span>
        <span class="n">{{ e.note or "—" }}</span>
      </a>
    {% endfor %}
  </div>
{% else %}
  <div class="empty">Пока пусто. Отметь первое настроение 👆</div>
{% endif %}

<script>
  const card = document.getElementById('mood-card');
  document.querySelectorAll('input[name="mood"]').forEach(radio => {
    radio.addEventListener('change', (e) => {
      card.classList.add('has-mood');
      card.style.setProperty('--corner', e.target.dataset.color);
      card.style.setProperty('--glow-color', e.target.dataset.glow);
    });
  });
</script>
""")

# ============================================================
#  КАЛЕНДАРЬ
# ============================================================
CALENDAR = BASE.replace("{% block title %}MOOD{% endblock %}", "Календарь — MOOD").replace(
    "{% block styles %}{% endblock %}", """
.top-bar { display: flex; align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }
.back-btn {
  display: inline-flex; align-items: center; gap: .5rem;
  padding: .7rem 1.1rem; border-radius: 10px;
  background: var(--panel); border: 1px solid var(--line);
  color: var(--text); font-weight: 700; font-size: .85rem; letter-spacing: .05em;
  transition: border-color .2s, color .2s, transform .15s, box-shadow .2s;
}
.back-btn:hover {
  border-color: var(--lime); color: var(--lime);
  transform: translateX(-3px); box-shadow: 0 0 16px rgba(198,255,0,.25);
}
.back-btn .arrow { color: var(--pink); font-size: 1.1rem; transition: color .2s; }
.back-btn:hover .arrow { color: var(--lime); }

h1 { font-size: clamp(1.4rem, 4vw, 2rem); font-weight: 900; }
h1 .accent { color: var(--lime); }
.nav-btns { display: flex; gap: .5rem; }
.nav-btns a {
  width: 42px; height: 42px; display: flex; align-items: center; justify-content: center;
  border-radius: 10px; background: var(--panel); border: 1px solid var(--line);
  color: var(--text); font-weight: 700; font-size: 1.1rem;
  transition: border-color .2s, color .2s, transform .15s, box-shadow .2s;
}
.nav-btns a:hover { border-color: var(--lime); color: var(--lime); transform: translateY(-2px); box-shadow: 0 0 16px rgba(198,255,0,.25); }
.nav-btns a.today-btn { width: auto; padding: 0 1rem; font-size: .8rem; letter-spacing: .05em; }

.grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: .4rem; margin-top: 1.5rem; }
.dow { text-align: center; color: var(--muted); font-size: .75rem; letter-spacing: .1em; padding: .5rem 0; }
.cell {
  position: relative; aspect-ratio: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: .15rem;
  border-radius: 10px; background: var(--panel); border: 1px solid var(--line);
  font-size: .85rem; overflow: hidden;
  transition: transform .15s, border-color .25s, box-shadow .25s;
}
.cell.empty-cell { background: transparent; border: none; }
.cell .num { color: var(--muted); font-size: .75rem; }
.cell .emoji { font-size: 1.3rem; }

.cell.has::after {
  content: ""; position: absolute; top: 0; right: 0;
  width: 0; height: 0; border-style: solid;
  border-width: 0 18px 18px 0;
  border-color: transparent var(--m) transparent transparent;
  opacity: .85;
}
.cell.has { box-shadow: inset 0 0 24px var(--m-glow), 0 0 10px var(--m-glow); border-color: var(--m); }
.cell.has:hover { transform: scale(1.06); box-shadow: inset 0 0 24px var(--m-glow), 0 0 22px var(--m-glow); }
.cell.is-today { outline: 2px solid var(--pink); outline-offset: -2px; }

.legend { display: flex; gap: 1rem; flex-wrap: wrap; margin-top: 1.5rem; color: var(--muted); font-size: .8rem; }
.legend span { display: flex; align-items: center; gap: .35rem; }
.legend i { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
""").replace("{% block content %}{% endblock %}", """
<div class="top-bar">
  <a class="back-btn" href="/"><span class="arrow">←</span> На главную</a>
  <div class="nav-btns">
    <a href="/calendar?y={{ prev[0] }}&m={{ prev[1] }}" title="Предыдущий месяц">‹</a>
    <a class="today-btn" href="/calendar" title="Текущий месяц">Сегодня</a>
    <a href="/calendar?y={{ nxt[0] }}&m={{ nxt[1] }}" title="Следующий месяц">›</a>
  </div>
</div>
<h1 style="margin-top:1.5rem"><span class="accent">{{ month_title }}</span></h1>

<div class="grid">
  {% for dow in ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"] %}
    <div class="dow">{{ dow }}</div>
  {% endfor %}
  {% for _ in range(first.weekday()) %}
    <div class="cell empty-cell"></div>
  {% endfor %}
  {% for d in range(1, days_in_month + 1) %}
    {% set day_str = "%04d-%02d-%02d"|format(year, month, d) %}
    {% set entry = entries.get(day_str) %}
    <div class="cell {% if entry %}has{% endif %} {% if day_str == today %}is-today{% endif %}"
         {% if entry %}style="--m: {{ MOODS[entry.mood].color }}; --m-glow: {{ MOODS[entry.mood].glow }};"{% endif %}>
      {% if entry %}<span class="emoji">{{ MOODS[entry.mood].emoji }}</span>
      {% else %}<span class="num">{{ d }}</span>{% endif %}
    </div>
  {% endfor %}
</div>

<div class="legend">
  {% for key, m in MOODS.items() %}
    <span><i style="background: {{ m.color }}; box-shadow: 0 0 8px {{ m.glow }};"></i>{{ m.label }}</span>
  {% endfor %}
</div>
""")

# ============================================================
#  СТАТИСТИКА
# ============================================================
STATS = BASE.replace("{% block title %}MOOD{% endblock %}", "Статистика — MOOD").replace(
    "{% block styles %}{% endblock %}", """
h1 { font-size: clamp(1.6rem, 4vw, 2.4rem); font-weight: 900; }
h1 .accent { color: var(--lime); }
.lead { color: var(--muted); margin-top: .5rem; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px,1fr)); gap: 1rem; margin-top: 2rem; }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 1.25rem; }
.card .n { font-size: 2rem; font-weight: 900; color: var(--cyan); }
.card .l { color: var(--muted); font-size: .75rem; letter-spacing: .1em; text-transform: uppercase; margin-top: .25rem; }

.bars { margin-top: 2.5rem; display: flex; flex-direction: column; gap: .75rem; }
.bar-row { display: flex; align-items: center; gap: 1rem; }
.bar-label { width: 110px; font-size: .85rem; color: var(--muted); }
.bar-track { flex: 1; height: 22px; background: var(--panel-2); border-radius: 6px; overflow: hidden; position: relative; }
.bar-fill {
  height: 100%; border-radius: 6px; transition: width .5s ease;
  box-shadow: 0 0 16px var(--m-glow), inset 0 0 12px rgba(255,255,255,.15);
}
.bar-count { width: 40px; text-align: right; color: var(--text); font-weight: 700; font-size: .85rem; }
.section-title { margin-top: 3rem; font-size: .8rem; letter-spacing: .25em; text-transform: uppercase; color: var(--muted); }
""").replace("{% block content %}{% endblock %}", """
<h1>Твоя <span class="accent">статистика</span>.</h1>
<p class="lead">За последние 30 дней</p>
<div class="cards">
  <div class="card"><div class="n">{{ total }}</div><div class="l">Записей</div></div>
  <div class="card"><div class="n">{{ avg }}</div><div class="l">Средний балл</div></div>
  <div class="card">
    <div class="n">{% if best %}{{ MOODS[best].emoji }}{% else %}—{% endif %}</div>
    <div class="l">Чаще всего</div>
  </div>
</div>
<div class="section-title">// распределение настроений</div>
<div class="bars">
  {% set max_count = counts.values() | max if counts.values() else 1 %}
  {% for key, m in MOODS.items() %}
    {% set c = counts[key] %}
    <div class="bar-row">
      <div class="bar-label">{{ m.emoji }} {{ m.label }}</div>
      <div class="bar-track">
        <div class="bar-fill" style="width: {{ (c / (max_count or 1) * 100) | round(1) }}%;
             background: {{ m.color }}; --m-glow: {{ m.glow }};"></div>
      </div>
      <div class="bar-count">{{ c }}</div>
    </div>
  {% endfor %}
</div>
""")

# ============================================================
#  МАРШРУТЫ
# ============================================================
@app.route("/")
def home():
    today = date.today().isoformat()
    with get_conn() as conn:
        today_entry = conn.execute("SELECT * FROM entries WHERE day=?", (today,)).fetchone()
        recent = conn.execute("SELECT * FROM entries ORDER BY day DESC LIMIT 7").fetchall()
    return render_template_string(
        HOME,
        today_entry=dict(today_entry) if today_entry else None,
        recent=[dict(r) for r in recent],
    )

@app.route("/save", methods=["POST"])
def save():
    day = request.form.get("day", date.today().isoformat())
    mood = request.form.get("mood", "").strip()
    note = request.form.get("note", "").strip()[:500]
    if mood not in MOODS:
        abort(400, "Некорректное настроение")
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM entries WHERE day=?", (day,)).fetchone()
        if exists:
            conn.execute("UPDATE entries SET mood=?, note=?, updated=? WHERE day=?", (mood, note, now, day))
        else:
            conn.execute(
                "INSERT INTO entries(day, mood, note, created, updated) VALUES (?,?,?,?,?)",
                (day, mood, note, now, now),
            )
    return redirect(url_for("home"))

@app.route("/calendar")
def calendar_view():
    today = date.today()
    try:
        year = int(request.args.get("y", today.year))
        month = int(request.args.get("m", today.month))
        datetime(year, month, 1)
    except (ValueError, TypeError):
        year, month = today.year, today.month

    first = date(year, month, 1)
    days_in_month = monthrange(year, month)[1]
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM entries WHERE day LIKE ?",
            (f"{year:04d}-{month:02d}-%",),
        ).fetchall()
    entries = {r["day"]: dict(r) for r in rows}
    prev_y, prev_m = (year - 1, 12) if month == 1 else (year, month - 1)
    next_y, next_m = (year + 1, 1) if month == 12 else (year, month + 1)

    return render_template_string(
        CALENDAR,
        year=year, month=month,
        month_title=f"{month_name[month]} {year}",
        first=first, days_in_month=days_in_month, entries=entries,
        prev=(prev_y, prev_m), nxt=(next_y, next_m),
    )

@app.route("/stats")
def stats():
    today = date.today()
    start = (today - timedelta(days=29)).isoformat()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM entries WHERE day >= ? ORDER BY day", (start,)).fetchall()
    entries = [dict(r) for r in rows]
    counts = {k: 0 for k in MOODS}
    scores = []
    for e in entries:
        if e["mood"] in counts:
            counts[e["mood"]] += 1
        scores.append(MOODS[e["mood"]]["score"])
    avg = round(sum(scores) / len(scores), 1) if scores else 0
    best = max(counts, key=counts.get) if any(counts.values()) else None
    return render_template_string(
        STATS, entries=entries, counts=counts, avg=avg, best=best, total=len(entries)
    )

if __name__ == "__main__":
    init_db()
    app.run(debug=True)