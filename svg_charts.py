# mpesa_tracker/svg_charts.py
# small svg generators, no external library, no cdn. used by
# generate_dashboard.py. each function returns a plain svg string
# meant to be dropped straight into html.

PALETTE = [
    "#4f8ef7", "#e5534b", "#89b83f", "#8e6fd6", "#3fb8af",
    "#e59b3f", "#d64f8a", "#5cc9a7", "#c96f3f", "#7f8fa6",
]


def _truncate(label, max_len=20):
    return label if len(label) <= max_len else label[: max_len - 1] + "..."


def donut_chart(data, size=280, thickness=48):
    # data: list of (label, value), already sorted how you want it drawn
    total = sum(v for _, v in data) or 1
    r = size / 2 - thickness / 2 - 4
    cx = cy = size / 2
    circumference = 2 * 3.14159265 * r
    offset = 0
    segments = []
    legend = []
    for i, (label, value) in enumerate(data):
        frac = value / total
        color = PALETTE[i % len(PALETTE)]
        dash = frac * circumference
        segments.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
            f'stroke-width="{thickness}" stroke-dasharray="{dash:.2f} {circumference:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})" />'
        )
        pct = frac * 100
        legend.append(
            f'<div class="legend-row"><span class="swatch" style="background:{color}"></span>'
            f'{_truncate(label)} <span class="legend-val">{pct:.1f}%</span></div>'
        )
        offset += dash
    svg = (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
        + "".join(segments)
        + f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
        f'class="donut-center">{len(data)}</text></svg>'
    )
    return f'<div class="chart-row"><div>{svg}</div><div class="legend">{"".join(legend)}</div></div>'


def bar_chart_h(data, width=560, bar_h=26, gap=10, value_fmt="Ksh {:,.0f}"):
    # data: list of (label, value), assumed pre-sorted descending
    if not data:
        return "<p class='muted'>no data</p>"
    max_val = max(v for _, v in data) or 1
    label_w = 190
    plot_w = width - label_w - 90
    height = len(data) * (bar_h + gap) + gap
    rows = []
    y = gap
    for i, (label, value) in enumerate(data):
        w = (value / max_val) * plot_w
        color = PALETTE[i % len(PALETTE)]
        rows.append(
            f'<text x="{label_w - 8}" y="{y + bar_h * 0.7}" text-anchor="end" class="bar-label">'
            f'{_truncate(label)}</text>'
            f'<rect x="{label_w}" y="{y}" width="{max(w,1):.1f}" height="{bar_h}" fill="{color}" rx="3" />'
            f'<text x="{label_w + w + 6}" y="{y + bar_h * 0.7}" class="bar-value">'
            f'{value_fmt.format(value)}</text>'
        )
        y += bar_h + gap
    return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{"".join(rows)}</svg>'


def bar_chart_v(categories, values, width=680, height=280, value_fmt="{:,.0f}"):
    if not categories:
        return "<p class='muted'>no data</p>"
    max_val = max(values) or 1
    pad_left, pad_bottom, pad_top = 50, 60, 20
    plot_w = width - pad_left - 20
    plot_h = height - pad_bottom - pad_top
    bar_w = plot_w / len(categories) * 0.6
    gap = plot_w / len(categories) * 0.4
    rows = []
    for i in range(5):
        gy = pad_top + plot_h - (plot_h * i / 4)
        gval = max_val * i / 4
        rows.append(
            f'<line x1="{pad_left}" y1="{gy:.1f}" x2="{width-10}" y2="{gy:.1f}" class="gridline" />'
            f'<text x="{pad_left-8}" y="{gy+4:.1f}" text-anchor="end" class="axis-label">'
            f'{value_fmt.format(gval)}</text>'
        )
    x = pad_left + gap / 2
    label_step = max(1, len(categories) // 12)  # thin labels out if there are many
    for i, (cat, val) in enumerate(zip(categories, values)):
        h = (val / max_val) * plot_h
        color = PALETTE[i % len(PALETTE)]
        rows.append(
            f'<rect x="{x:.1f}" y="{pad_top+plot_h-h:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
            f'fill="{color}" rx="2" />'
        )
        if i % label_step == 0:
            rows.append(
                f'<text x="{x+bar_w/2:.1f}" y="{height-pad_bottom+16}" text-anchor="middle" '
                f'class="axis-label" transform="rotate(35 {x+bar_w/2:.1f} {height-pad_bottom+16})">'
                f'{cat}</text>'
            )
        x += bar_w + gap
    return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{"".join(rows)}</svg>'


def line_chart(categories, values, width=680, height=280, value_fmt="{:,.0f}"):
    if not categories:
        return "<p class='muted'>no data</p>"
    max_val = max(values) if values else 1
    min_val = min(values) if values else 0
    span = (max_val - min_val) or 1
    pad_left, pad_bottom, pad_top = 60, 50, 20
    plot_w = width - pad_left - 20
    plot_h = height - pad_bottom - pad_top
    n = len(categories)
    step = plot_w / max(n - 1, 1)
    points = []
    for i, v in enumerate(values):
        x = pad_left + i * step
        y = pad_top + plot_h - ((v - min_val) / span) * plot_h
        points.append((x, y))
    rows = []
    for i in range(5):
        gy = pad_top + plot_h - (plot_h * i / 4)
        gval = min_val + span * i / 4
        rows.append(
            f'<line x1="{pad_left}" y1="{gy:.1f}" x2="{width-10}" y2="{gy:.1f}" class="gridline" />'
            f'<text x="{pad_left-8}" y="{gy+4:.1f}" text-anchor="end" class="axis-label">'
            f'{value_fmt.format(gval)}</text>'
        )
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    rows.append(f'<polyline points="{poly}" fill="none" stroke="#4f8ef7" stroke-width="2.5" />')
    label_step = max(1, n // 8)
    for i, (x, y) in enumerate(points):
        if i % label_step == 0 or i == n - 1:
            rows.append(
                f'<text x="{x:.1f}" y="{height-pad_bottom+16}" text-anchor="middle" '
                f'class="axis-label">{categories[i]}</text>'
            )
    return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{"".join(rows)}</svg>'
