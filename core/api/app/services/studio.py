"""Studio service fields shared by the catalogue, detail pages and consultation forms."""

import re


def minimum_weeks(fields: dict) -> int | None:
    value = fields.get("minimum_weeks")
    if type(value) in (float, int) and 1 <= value <= 9999 and int(value) == value:
        return int(value)
    # Compatibility with the original Russian Studio example. Never extract
    # numbers from arbitrary text (ranges, fixed deadlines, days, prices).
    if fields.get("specialist") and isinstance(fields.get("duration"), str):
        match = re.fullmatch(r"от ([1-9][0-9]{0,3}) недел[ьи]", fields["duration"].strip(), re.I)
        if match:
            return int(match[1])
    return None


def week_label(n: int, locale: str | None) -> str:
    ru = "недели" if n % 10 == 1 and n % 100 != 11 else "недель"
    ar = {1: "من أسبوع واحد", 2: "من أسبوعين"}.get(
        n, f"من {n} " + ("أسابيع" if 3 <= n % 100 <= 10 else "أسبوعًا" if n % 100 >= 11 else "أسبوع")
    )
    labels = {
        "ru": f"от {n} {ru}",
        "en": f"From {n} " + ("week" if n == 1 else "weeks"),
        "fr": f"À partir de {n} semaine" + ("" if n == 1 else "s"),
        "es": f"A partir de {n} semana" + ("" if n == 1 else "s"),
        "pt": f"A partir de {n} semana" + ("" if n == 1 else "s"),
        "de": f"Ab {n} Woche" + ("" if n == 1 else "n"),
        "zh": f"{n}周起",
        "ja": f"{n}週間から",
        "hi": f"कम से कम {n} सप्ताह",
        "ar": ar,
    }
    return labels.get(locale, labels["ru"])


def localized_fields(kind: str, original: dict, translation: dict | None, locale: str | None) -> dict:
    fields = dict(original)
    for key, value in (translation or {}).items():
        if kind == "service" and key in ("specialist", "minimum_weeks"):
            continue
        if value is not None and value != "" and value != []:
            fields[key] = value
    if kind == "service" and (weeks := minimum_weeks(original)) is not None:
        fields["duration"] = week_label(weeks, locale)
    return fields
