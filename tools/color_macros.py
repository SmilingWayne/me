"""Build-time renderer for the colour atlas page.

The page is a thin shell; this module turns docs/_data/color_atlas.yaml into
the same static HTML that used to be handwritten in the Markdown file.
Only the common mkdocs-macros subset is used (`define_env` + `env.macro`) so
the same module can later run under Zensical's native macros plugin.
"""

from __future__ import annotations

import html
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "docs" / "_data" / "color_atlas.yaml"


def esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def attr(value: object) -> str:
    return html.escape(str(value), quote=True)


def load_groups() -> list[dict]:
    data = yaml.safe_load(DATA_FILE.read_text(encoding="utf-8"))
    return data["groups"]


def as_cmyk(value: str) -> str:
    c, m, y, k = (int(part) for part in str(value).split(","))
    return f"C{c} M{m} Y{y} K{k}"


def as_rgb(value: str) -> tuple[int, int, int]:
    h = value.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def all_colours(groups: list[dict]) -> list[str]:
    return [c["h"] for group in groups for c in group["colors"]]


def intro(groups: list[dict]) -> str:
    total = len(all_colours(groups))
    strip = "".join(f'<i style="background:{h}"></i>' for h in all_colours(groups))
    lead = (
        f'<p class="ca-lead"><strong>{total}</strong> 种颜色，按红、黄、绿、蓝、紫、茶、黑·白与固有名词色分成八组。'
        "每一行是一种颜色：左边是色名，一句极短的颜色概括，一格真正的颜色，以及印刷用的 CMYK 与屏幕用的 RGB。"
        "描述后的圆形标记可以点开，里面保留了原笔记关于染色、贸易、地理与历史的记述。</p>"
    )
    legend = (
        '<div class="ca-legend">'
        '<span><i class="ca-legend-chip"></i>色样</span>'
        "<span><b>CMYK</b>印刷参考</span>"
        "<span><b>RGB</b>屏幕色值</span>"
        '<span><span class="ca-legend-ann">1</span>点开注解</span>'
        "</div>"
    )
    return (
        '<div class="ca-intro">\n'
        f'<div class="ca-strip" aria-hidden="true">{strip}</div>\n'
        f"{lead}\n{legend}\n"
        "</div>"
    )


def jump_nav(groups: list[dict]) -> str:
    links = []
    for group in groups:
        dot_class = "ca-dot--named" if group["id"] == "named" else ""
        cls = f' class="{dot_class}"' if dot_class else ""
        links.append(
            f'<a href="#ca-{attr(group["id"])}"><i{cls} style="--dot:{attr(group["accent"])}"></i>'
            f'{esc(group["name"])}<small>{len(group["colors"])}</small></a>'
        )
    return (
        '<nav class="ca-jump" aria-label="色系导航"><span class="ca-jump-label">8 FAMILIES</span>\n  '
        + "\n  ".join(links)
        + "\n</nav>"
    )


def spectrum(colors: list[dict]) -> str:
    sample = colors if len(colors) <= 8 else [
        colors[round(i * (len(colors) - 1) / 7)] for i in range(8)
    ]
    stops = ", ".join(
        f'{c["h"]} {i * 100 / (len(sample) - 1):.1f}%' for i, c in enumerate(sample)
    )
    return f'<div class="ca-spectrum" style="--spectrum:linear-gradient(90deg, {stops})" aria-hidden="true"></div>'


def table(group: dict) -> str:
    rows = []
    for c in group["colors"]:
        name, jp, kana = c["n"], c["j"], c["k"]
        hx, summary, detail = c["h"], c["s"], c["d"]
        note = c.get("x", "")
        r, g, b = as_rgb(hx)
        note_html = f'<p class="ca-ann-note">{esc(note)}</p>' if note else ""
        rows.append(
            "<tr>\n"
            f'<td class="ca-name"><span class="ca-name-cn">{esc(name)}</span>'
            f'<span class="ca-name-jp">{esc(jp)}<span class="ca-sep">·</span><i>{esc(kana)}</i></span></td>\n'
            '<td class="ca-desc"><div class="annotate"><span class="ca-sum">'
            f'{esc(summary)}</span> <span class="ca-marker">(1)</span></div>'
            '<ol class="ca-ann"><li>'
            f'<span class="ca-ann-head"><strong>{esc(name)}</strong><span>{esc(jp)} · {esc(kana)}</span></span>'
            f'<p class="ca-ann-body">{esc(detail)}</p>{note_html}'
            "</li></ol></td>\n"
            f'<td class="ca-swatch" style="--c:{attr(hx)}" aria-label="{attr(name)} 色样，{attr(hx).upper()}"></td>\n'
            f'<td class="ca-cmyk"><span class="ca-code">{as_cmyk(c["c"])}</span></td>\n'
            f'<td class="ca-rgb"><span class="ca-hex">{esc(hx.upper())}</span>'
            f'<span class="ca-rgb-val">{r}, {g}, {b}</span></td>\n'
            "</tr>"
        )
    head = (
        "<thead><tr>"
        '<th scope="col">色名<span>NAME</span></th>'
        '<th scope="col">一句话颜色<span>IN A WORD</span></th>'
        '<th scope="col">色样<span>SWATCH</span></th>'
        '<th scope="col">CMYK<span>PRINT</span></th>'
        '<th scope="col">RGB<span>SCREEN</span></th>'
        "</tr></thead>"
    )
    cols = (
        '<colgroup><col style="width:18%"><col style="width:35%"><col style="width:13%">'
        '<col style="width:18%"><col style="width:16%"></colgroup>'
    )
    return (
        '<table class="ca-table">\n'
        f"{cols}\n{head}\n<tbody>\n"
        + "\n".join(rows)
        + "\n</tbody>\n</table>"
    )


def group_block(group: dict) -> str:
    gid = group["id"]
    title = esc(group["name"])
    heading = (
        f'### {title} {{#ca-{gid} .ca-h3 .ca-h3--{gid} data-index="{attr(group["index"])}"}}\n\n'
    )
    bar = (
        '<div class="ca-family-bar">'
        f'<span class="ca-family-en">{esc(group["en"])}</span>'
        '<span class="ca-family-line"></span>'
        f'<span class="ca-family-count">{len(group["colors"])} 色</span>'
        "</div>"
    )
    return f"{heading}{bar}\n{spectrum(group['colors'])}\n{table(group)}"


def colophon(groups: list[dict]) -> str:
    return (
        '<div class="ca-colophon">\n'
        '<div class="ca-colophon-head"><i></i><span>COLOUR NOTES</span></div>\n'
        "<p><b>范围</b>底本《色之辞典》（新井美树）原书 367 色；本页收录笔记中已整理的 249 则，"
        f"合述条目拆分后共 {len(all_colours(groups))} 行。其余颜色未及整理，暂不臆补。</p>\n"
        "<p><b>色值</b>传统色取和色色库的通行值，固有名词色取品牌或画史公开近似值；"
        "CMYK 由 sRGB 经印刷色彩配置换算，仅供印刷参考，纸张、油墨与显示设备都会改变实际观感。</p>\n"
        "<p><b>校订</b>原笔记中个别色名疑为转写讹误（如“质触色”“接色”“深碧色”），"
        "已按和色名与颜色描述校正，并在对应注解中注明；原笔记文字仍完整保留在注解里。</p>\n"
        "</div>"
    )


def color_atlas() -> str:
    groups = load_groups()
    parts = [intro(groups), jump_nav(groups)]
    parts.extend(group_block(group) for group in groups)
    parts.append(colophon(groups))
    return "\n\n".join(parts)


def define_env(env):
    # Exposed in Markdown as `{{ color_atlas() }}` in both MkDocs Macros and
    # Zensical's native macros implementation.
    env.macro(color_atlas)
