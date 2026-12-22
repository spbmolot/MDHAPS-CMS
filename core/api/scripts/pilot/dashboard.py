"""Offline, script-free view of the aggregate pilot report."""

from html import escape
from pathlib import Path

from .appearance import accent_script, script_policy

LABELS = {
    "layout": "Расположение блоков",
    "media": "Работа с медиа",
    "text": "Правка текста",
    "import": "Импорт",
    "sync": "Синхронизация",
    "preview": "Проверка предпросмотра",
    "publish": "Публикация",
    "translation": "Перевод",
}
CATEGORIES = {"block": "Блоки", "integration": "Интеграции", "automation": "Автоматизация"}
SOURCES = {
    "synthetic": "Поиск измерен на контрольных запросах. Время и оценки редакторов смоделированы.",
    "control": "Результаты редакторов на учебных материалах.",
    "pilot": "Данные предоставлены редакциями.",
}


def _number(value, unit=""):
    return "—" if value is None else f"{value:.1f}".replace(".", ",") + unit


def _rate(value):
    return _number(None if value is None else 100 * value, "%")


def _minutes(ms):
    return _number(ms / 60000, " мин")


MARK = """
<svg class="brand-mark" viewBox="0 0 40 40" fill="none" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
  <path d="M2 8.2A3.2 3.2 0 0 1 6.8 5.4L19 12.3v23L3.7 27A3.2 3.2 0 0 1 2 24.2Z" fill="var(--brand)"/>
  <path d="M2 8.2A3.2 3.2 0 0 1 6.8 5.4L19 12.3v11.4Z" fill="var(--brand-mid)"/>
  <path d="M21 12.3 33.2 5.4A3.2 3.2 0 0 1 38 8.2v16a3.2 3.2 0 0 1-1.7 2.8L21 35.3Z" fill="var(--brand-ink)"/>
  <path d="M21 12.3 33.2 5.4A3.2 3.2 0 0 1 38 8.2L21 23.7Z" fill="var(--brand-light)"/>
</svg>
"""
ILLUSTRATION = """
<svg class="art" aria-hidden="true" viewBox="0 0 330 180" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M25 124C7 88 193 6 269 42s-11 135-162 116" stroke="var(--brand-mid)" stroke-width="1.5" stroke-dasharray="3 6" stroke-linecap="round"/>
  <path d="M48 76c0-26 34-56 59-52m-14-9 14 9-11 11" stroke="var(--ink)" stroke-linejoin="round" stroke-linecap="round" stroke-width="2"/>
  <g transform="rotate(-8 149 87)">
    <rect x="74" y="34" width="150" height="117" rx="9" fill="var(--ink)"/>
    <rect x="78" y="30" width="150" height="117" rx="9" fill="#fffefa" stroke="var(--ink)" stroke-width="2"/>
    <path d="M94 48h42m-42 9h23" stroke="var(--brand-mid)" stroke-linecap="round" stroke-width="4"/>
    <path d="M104 127V93h22v34" fill="#ffb37f"/>
    <path d="M139 127V74h22v53" fill="var(--brand-mid)"/>
    <path d="M174 127V54h22v73" fill="var(--brand)"/>
    <path d="M96 127h114" stroke="var(--ink)" stroke-width="2" stroke-linecap="round"/>
  </g>
  <path d="m241 114 33 29" stroke="var(--ink)" stroke-width="18" stroke-linecap="round"/>
  <path d="m241 114 33 29" stroke="#ffae72" stroke-width="14" stroke-linecap="round"/>
  <circle cx="220" cy="90" r="37" fill="#a3ecd4" stroke="var(--ink)" stroke-width="9"/>
  <path d="m205 93 11 9 19-22" stroke="var(--ink)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M269 17v30m-15-15h30m-26-10 21 21m-21 0 21-21" stroke="var(--brand)" stroke-width="3" stroke-linecap="round"/>
  <path d="M41 112c2 15 5 18 19 20-14 1-17 5-19 19-2-14-5-18-19-19 14-2 17-5 19-20Z" fill="var(--ink)"/>
  <circle cx="294" cy="81" r="5" fill="#ffad6d"/>
</svg>
"""


def _bar(rate):
    if rate is None:
        return ""
    return f'<span class="bar" aria-hidden="true"><span style="width:{rate:.3%}"></span></span>'


def _search(group, language):
    words, hybrid = group["keyword"], group["hybrid"]
    rows = []
    for key, label, formatter in (
        ("hit_at_5", "Цель в топ-5", _rate),
        ("empty_rate", "Пустая выдача", _rate),
        ("gap_nonempty_rate", "Лишняя выдача", _rate),
        ("p50_ms", "p50, мс", _number),
        ("p95_ms", "p95, мс", _number),
        ("p99_ms", "p99, мс", _number),
    ):
        cells = []
        for metric in (words, hybrid):
            value = metric[key]
            bar = _bar(value) if key == "hit_at_5" else ""
            cells.append(f"<td>{formatter(value)}{bar}</td>")
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    return f"""
      <article class="panel language">
        <h4>{language}</h4>
        <p class="note">Запросов {words['queries']} · с ответом {words['answerable_queries']}
        · общий вес {words['weight']}</p>
        <table aria-label="Поиск · {language}">
          <thead><tr><th scope="col">Метрика</th><th scope="col">По словам</th>
          <th scope="col">Гибридный</th></tr></thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
      </article>"""


def _translation(tr):
    saving = tr["saving_percent"]
    if saving is None:
        savings = "Нет принятых пар"
    else:
        savings = f"{abs(saving):.2f}%".replace(".", ",")
        if saving != 0:
            savings = f"На {savings} " + ("меньше" if saving > 0 else "больше")
    timing = []
    for key, mode, label in (
        ("manual", "manual", "Вручную"),
        ("including_inference", "model", "С подсказкой"),
    ):
        quality = tr["quality"][mode]
        elapsed = _minutes(tr[key]["total_ms"]) if tr[key] else "—"
        timing.append(
            f"""<tr><th scope="row">{label}</th><td>{elapsed}</td>
            <td>{quality['passed']} из {quality['completed']}</td></tr>"""
        )
    return f"""
      <article class="panel translation">
        <h3>Перевод EN → RU</h3><strong>{savings}</strong>
        <p>Затраты времени с подсказкой относительно ручного перевода. Генерация черновика учтена.</p>
        <table aria-label="Сравнение переводов">
          <thead><tr><th scope="col">Режим</th><th scope="col">Время</th>
          <th scope="col">Принято</th></tr></thead>
          <tbody>{''.join(timing)}</tbody>
        </table>
        <p class="note">Время рассчитано по {tr['pairs']} из {tr['tasks']} пар.
        Пропущено {tr['skipped_pairs']}, отклонено {tr['rejected_pairs']}.</p>
      </article>"""


def _builder(b):
    page = b["second_page"]
    rows = []
    for label, numerator, denominator in (
        ("Секции из библиотеки", "reused_sections", "blocks"),
        ("Расхождения предпросмотра", "preview_mismatches", "preview_checks"),
        ("Отказы импорта", "import_failures", "import_attempts"),
    ):
        count = f"{b[numerator]} из {b[denominator]}" if b[denominator] else "—"
        rows.append(f"<div><dt>{label}</dt><dd>{count}</dd></div>")
    return f"""
      <article class="panel builder">
        <h3>Сборка второй страницы</h3><strong>{_minutes(page['median_ms'])}</strong>
        <p>Медиана · сеансов {page['n']} · p95 {_minutes(page['p95_ms'])}</p>
        <dl>{''.join(rows)}</dl>
      </article>"""


def _site(code, name, site, index):
    search = site["search"]["summary"]
    return f"""
    <section id="site-{escape(code)}">
      <div class="head">
        <h2><span class="index">{index:02d}</span>{escape(name)}</h2>
        <a href="#top" aria-label="В начало отчёта">Наверх ↑</a>
      </div>
      <div class="search">
        <h3>Поиск</h3><p>Документов {site['search']['documents']}</p>
      </div>
      <div class="pair">
        {_search(search['ru'], 'Русский')}
        {_search(search['en'], 'Английский')}
      </div>
      <p class="note meaning">Цель в топ-5 показывает, как часто нужная страница была среди первых пяти результатов.
      Для запросов без ответа лишняя выдача показывает, как часто поиск выдавал неподходящие материалы.
      Задержки указаны в миллисекундах. Прочерк означает, что данных нет.</p>
      <div class="pair">
        {_translation(site['translation'])}
        {_builder(site['builder'])}
      </div>
    </section>"""


def _costs(items, names):
    if not items:
        return "<p>Повторяющихся операций пока нет.</p>"
    rows = []
    for item in items:
        detail = "".join(
            f"<div><dt>{escape(names[site])} × {cost['count']}</dt><dd>{_minutes(cost['total_ms'])}</dd></div>"
            for site, cost in item["sites"].items()
        )
        rows.append(
            f"""
        <details>
          <summary><span class="label">{LABELS[item['code']]} × {item['count']}</span>
            <b>{_minutes(item['total_ms'])}</b>
            {_bar(item['total_ms'] / items[0]['total_ms'])}
          </summary>
          <div class="breakdown">
            <h3>{CATEGORIES[item['category']]}</h3><dl>{detail}</dl>
          </div>
        </details>"""
        )
    return "".join(rows)


def render(report):
    picker = accent_script()
    search, sites = report["search"], report["sites"]
    aliases = (
        {"journal": "Журнал", "studio": "Фотостудия"} if report["source"] == "synthetic" else {}
    )
    names = {code: aliases.get(code, code) for code in sites}
    links = "".join(
        f'<a href="#site-{escape(code)}">{escape(name)}</a>' for code, name in names.items()
    )
    body = "".join(
        _site(code, names[code], data, i) for i, (code, data) in enumerate(sites.items(), 1)
    )
    css = Path(__file__).with_name("dashboard.css").read_text("utf-8")
    source = {
        "synthetic": "Демонстрация",
        "control": "Контрольное исследование",
        "pilot": "Данные редакций",
    }
    return f"""<!doctype html>
<html lang="ru"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src {script_policy(picker)}; style-src 'unsafe-inline'">
<title>MDHAPS · Редакционный пилот</title><style>{css}</style></head>
<body id="top">
<header><div class="shell">
  <div class="brand">{MARK}MDHAPS<span>Отчёт</span></div>
  <nav aria-label="Разделы отчёта">{links}<a href="#operations">Трудозатраты</a></nav>
  <div data-accent-picker></div>
</div></header>
<main class="shell">
<div class="banner">
  <div>
    <small>{source[report['source']]}</small>
    <h1>Редакционный пилот</h1>
    <p>{SOURCES[report['source']]}</p>
  </div>
  {ILLUSTRATION}
</div>
<p class="note setup">Модель поиска · {escape(search['model'])} ·
доля семантического поиска {_rate(search['ratio'])} · повторов на режим {search['repeats']}</p>
{body}
<section id="operations">
  <div class="head"><h2>Повторяющиеся операции</h2><a href="#top">Наверх ↑</a></div>
  <p>Общее время по оценкам редакторов. Нажмите на строку, чтобы сравнить площадки.</p>
  <p class="note">Единичные операции исключены. Время из сеансов перевода отдельно не прибавляется.</p>
  {_costs(report['priorities'], names)}
</section></main><script>{picker}</script></body></html>"""
