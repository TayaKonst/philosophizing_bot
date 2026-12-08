#!/usr/bin/env python3
"""Draw the lesson illustrations (webapp/art/<lesson_id>.svg).

Flat geometric style: cream ground, a sunburst, black shapes, translucent
grey planes, one blue detail, a touch of gold or berry. Rerun after editing
a motif:  python3 tools/draw_art.py
"""
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "webapp" / "art"
INK, GREY, BLUE, GOLD, BERRY, CREAM = "#111526", "#4A4F66", "#2F5DA8", "#E8B84A", "#C9335F", "#FBEFD9"


def rays(cx, cy, n=24, r1=40, r2=320, start=0, end=360):
    out = []
    for k in range(n):
        a = math.radians(start + (end - start) * (k + .5) / n)
        out.append(f'<line x1="{cx + r1 * math.cos(a):.1f}" y1="{cy + r1 * math.sin(a):.1f}" '
                   f'x2="{cx + r2 * math.cos(a):.1f}" y2="{cy + r2 * math.sin(a):.1f}" stroke="{GOLD}" '
                   f'stroke-width="{3 if k % 3 == 0 else 1.6}" opacity="{.35 if k % 2 == 0 else .55}"/>')
    return "\n".join(out)


def svg(body, gx=200, gy=150, ray_kw=None):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" fill="none" '
            f'stroke-linejoin="round" stroke-linecap="round">\n<rect width="400" height="260" fill="{CREAM}"/>\n'
            f'<circle cx="{gx}" cy="{gy}" r="120" fill="#F6DFA8" opacity=".55"/>\n'
            f'<circle cx="{gx}" cy="{gy}" r="70" fill="#F3D38A" opacity=".45"/>\n'
            f'{rays(gx, gy, **(ray_kw or {}))}\n{body}\n</svg>\n')


def person(x, y, s=1, fill=INK, op=1):
    return (f'<g opacity="{op}" fill="{fill}"><circle cx="{x}" cy="{y}" r="{9 * s}"/>'
            f'<path d="M{x - 12 * s} {y + 40 * s} L{x} {y + 10 * s} L{x + 12 * s} {y + 40 * s} Z"/></g>')


def hedgehog(x, y, s=1, fill=INK, op=1):
    spikes = " ".join(f"M{x - 30 * s + k * 10 * s} {y} L{x - 25 * s + k * 10 * s} {y - 16 * s - (k % 2) * 6 * s} L{x - 20 * s + k * 10 * s} {y}" for k in range(6))
    return (f'<g opacity="{op}"><path d="{spikes}" fill="{fill}"/>'
            f'<path d="M{x - 32 * s} {y + 18 * s} Q{x - 32 * s} {y - 4 * s} {x} {y - 4 * s} Q{x + 30 * s} {y - 4 * s} {x + 40 * s} {y + 14 * s} L{x + 32 * s} {y + 18 * s} Z" fill="{fill}"/>'
            f'<circle cx="{x + 40 * s}" cy="{y + 14 * s}" r="{3 * s}" fill="{fill}"/></g>')


def ground(y=236):
    return f'<path d="M30 {y} H370" stroke="{INK}" stroke-width="3"/>'


A = {}

A["ship_of_theseus"] = svg(f'''
<path d="M40 214 Q70 206 100 214 T160 214 T220 214 T280 214 T340 214 T370 214" stroke="{INK}" stroke-width="2.5"/>
<path d="M60 230 Q90 222 120 230 T180 230 T240 230 T300 230 T350 230" stroke="{GOLD}" stroke-width="2.5"/>
<path d="M92 170 L308 170 L278 208 L122 208 Z" fill="{INK}"/>
<path d="M118 178 H286 M124 188 H280 M130 198 H272" stroke="{CREAM}" stroke-width="1.6" opacity=".35"/>
<path d="M206 178 L236 178 L232 188 L206 188 Z" fill="{BLUE}"/><path d="M150 188 L180 188 L176 198 L150 198 Z" fill="{BLUE}"/>
<path d="M200 170 V40" stroke="{INK}" stroke-width="4"/>
<path d="M200 48 L296 150 L200 150 Z" fill="{GREY}" fill-opacity=".75" stroke="{INK}" stroke-width="3"/>
<path d="M200 70 L128 150 L200 150 Z" fill="{GREY}" fill-opacity=".45" stroke="{INK}" stroke-width="3"/>
<path d="M200 40 L226 46 L200 54" fill="{BERRY}"/>
<path d="M318 204 H362 M322 196 H358 M326 188 H354" stroke="{INK}" stroke-width="4"/>''', 200, 205, dict(start=180, end=360, n=22))

A["cave"] = svg(f'''
<path d="M0 0 H400 V260 H0 Z M40 260 Q40 60 200 50 Q360 60 360 260 Z" fill="{INK}" fill-rule="evenodd"/>
<g fill="{GREY}" fill-opacity=".55"><circle cx="150" cy="96" r="16"/><path d="M128 170 L150 116 L172 170 Z"/>
<circle cx="252" cy="96" r="16"/><path d="M230 170 L252 116 L274 170 Z"/></g>
<path d="M186 210 L200 168 L214 210 Z" fill="{BERRY}"/><path d="M194 210 L204 184 L212 210 Z" fill="{GOLD}"/>
<path d="M176 214 H224" stroke="{INK}" stroke-width="5"/>
{person(140, 196)}{person(262, 196)}
<path d="M240 206 L246 236 M234 210 L246 206" stroke="{BLUE}" stroke-width="4"/>''', 200, 190, dict(r1=30, r2=260, n=26))

A["ring_of_gyges"] = svg(f'''
<circle cx="200" cy="120" r="56" stroke="{INK}" stroke-width="13"/><circle cx="200" cy="120" r="56" stroke="{GOLD}" stroke-width="5"/>
<path d="M200 42 L220 64 L200 80 L180 64 Z" fill="{BLUE}" stroke="{INK}" stroke-width="3"/>
{hedgehog(80, 214)}{hedgehog(300, 214, 1, GREY, .55)}{hedgehog(336, 214, .8, GREY, .18)}
{ground(236)}''', 200, 120, dict(r1=66, n=28))

A["fair_share"] = svg(f'''
<circle cx="200" cy="140" r="78" fill="{INK}"/>
<path d="M200 140 L200 62 A78 78 0 0 1 274 164 Z" fill="{GREY}" fill-opacity=".8"/>
<path d="M200 140 L274 164 A78 78 0 0 1 252 198 Z" fill="{BLUE}"/>
<path d="M200 140 L252 198 A78 78 0 0 1 234 210 Z" fill="{GOLD}"/>
<path d="M200 62 V140 L274 164 M200 140 L252 198" stroke="{CREAM}" stroke-width="3"/>
<path d="M60 220 L80 196 L100 220 Z M310 220 L326 200 L342 220 Z" fill="{INK}"/>
<path d="M76 190 L70 176 L82 184 Z M84 190 L90 176 L78 184 Z" fill="{INK}"/>
{ground(236)}''', 200, 140)

A["true_friend"] = svg(f'''
<path d="M300 236 V180" stroke="{INK}" stroke-width="8"/>
<path d="M300 40 L360 130 L240 130 Z" fill="{INK}"/><path d="M300 90 L370 190 L230 190 Z" fill="{INK}"/>
{person(312, 108, .8, BLUE)}
<path d="M60 230 H130" stroke="{INK}" stroke-width="10"/><circle cx="54" cy="226" r="8" fill="{INK}"/>
<path d="M130 230 Q130 170 180 170 Q232 170 232 230 Z" fill="{GREY}" fill-opacity=".85"/>
<circle cx="208" cy="168" r="16" fill="{GREY}"/><circle cx="198" cy="152" r="6" fill="{GREY}"/><circle cx="218" cy="152" r="6" fill="{GREY}"/>
{ground(236)}''', 180, 150)

A["breaking_rules"] = svg(f'''
<path d="M220 236 V140 L285 92 L350 140 V236 Z" fill="{INK}"/>
<path d="M270 236 V196 H300 V236" fill="{GOLD}"/>
<path d="M236 154 H262 V176 H236 Z M308 154 H334 V176 H308 Z" fill="{CREAM}" opacity=".85"/>
<path d="M285 92 V66" stroke="{INK}" stroke-width="4"/><path d="M276 66 L285 52 L294 66 Z" fill="{BERRY}"/>
<path d="M40 236 Q120 210 200 236" stroke="{GREY}" stroke-width="3" stroke-dasharray="6 8"/>
{person(110, 178, 1.2)}
<path d="M88 176 L110 156 L132 176 Z" fill="{BLUE}"/>
{ground(236)}''', 285, 120)

A["do_animals_feel"] = svg(f'''
<path d="M140 236 L150 160 L250 160 L262 236 Z" fill="{INK}"/>
<path d="M232 160 L238 100 L290 120 L268 168 Z" fill="{INK}"/>
<path d="M240 104 L246 72 L262 104 Z M266 112 L284 86 L288 118 Z" fill="{INK}"/>
<path d="M290 120 L316 132 L284 146 Z" fill="{INK}"/><circle cx="262" cy="122" r="4" fill="{GOLD}"/>
<path d="M226 168 Q250 182 274 166" stroke="{BLUE}" stroke-width="9"/>
<path d="M140 210 Q100 210 96 180" stroke="{INK}" stroke-width="9"/>
<path d="M96 70 C96 56 116 52 120 66 C124 52 144 56 144 70 C144 88 120 100 120 100 C120 100 96 88 96 70 Z" fill="{GREY}" fill-opacity=".55"/>
{ground(236)}''', 230, 130)

A["happiness"] = svg(f'''
<path d="M60 236 L80 180 H180 L200 236 Z" fill="{INK}"/>
<path d="M96 180 L110 128 L160 128 L172 180 Z" fill="{GOLD}" stroke="{INK}" stroke-width="3"/>
<path d="M160 128 L190 118 L166 140 Z" fill="{GOLD}" stroke="{INK}" stroke-width="3"/>
<circle cx="146" cy="142" r="4" fill="{INK}"/><circle cx="124" cy="160" r="10" stroke="{INK}" stroke-width="3"/>
<path d="M124 150 V170 M114 160 H134" stroke="{INK}" stroke-width="2"/>
<path d="M240 120 Q300 100 370 112" stroke="{INK}" stroke-width="5"/>
<path d="M290 108 Q300 84 322 92 Q334 100 330 108 Z" fill="{BLUE}"/><path d="M322 92 L340 88 L330 98 Z" fill="{INK}"/>
<path d="M300 104 L282 118" stroke="{BLUE}" stroke-width="6"/>
<path d="M336 76 Q346 66 356 74 M344 62 Q356 50 368 60" stroke="{GREY}" stroke-width="3"/>''', 300, 100)

A["free_will"] = svg(f'''
<path d="M200 236 V170 L120 100 M200 170 L280 100" stroke="{INK}" stroke-width="8"/>
<path d="M100 110 L120 80 L140 110 Z" fill="{INK}" transform="rotate(-40 120 100)"/>
<path d="M260 110 L280 80 L300 110 Z" fill="{INK}" transform="rotate(40 280 100)"/>
<path d="M60 60 H110 V130 H60 Z" fill="{INK}"/><path d="M60 60 L85 40 L110 60" fill="{INK}"/><path d="M68 80 H102 V96 H68 Z" fill="{GOLD}"/>
<path d="M290 60 H340 V130 H290 Z" fill="{CREAM}" stroke="{INK}" stroke-width="4"/><path d="M290 60 L315 40 L340 60" fill="{CREAM}" stroke="{INK}" stroke-width="4"/><path d="M298 80 H332 V96 H298 Z" fill="{BLUE}"/>
{person(200, 186, .9, GREY, .8)}
{ground(236)}''', 200, 170)

A["hero_villain"] = svg(f'''
{person(100, 150, 1.6)}
<path d="M70 120 L40 104 M70 132 L36 132 M70 144 L40 160" stroke="{BERRY}" stroke-width="4"/>
{person(200, 150, 1.6, BLUE)}
<path d="M182 112 L200 92 L218 112" stroke="{GOLD}" stroke-width="5"/>
{person(300, 150, 1.6, GREY, .6)}
<path d="M276 130 H324" stroke="{INK}" stroke-width="5" stroke-dasharray="4 6"/>
{ground(236)}''', 200, 130)

A["loneliness"] = svg(f'''
<path d="M40 60 H140 V230 H40 Z" fill="{INK}" rx="10"/>
<g fill="{GREY}">{"".join(f'<circle cx="{60 + (k % 4) * 20}" cy="{84 + (k // 4) * 22}" r="6" opacity="{.4 + (k % 3) * .2}"/>' for k in range(24))}</g>
<path d="M60 70 H120" stroke="{BLUE}" stroke-width="5"/>
<path d="M200 236 Q290 150 380 236" fill="{GREY}" fill-opacity=".35"/>
{person(290, 152)}
<circle cx="330" cy="70" r="20" fill="{GOLD}"/>
{ground(236)}''', 300, 120)

A["anxiety"] = svg(f'''
<circle cx="150" cy="130" r="40" fill="{INK}"/><circle cx="250" cy="130" r="40" fill="{INK}"/>
<path d="M150 90 H250 V130 H150 Z" fill="{INK}"/>
<circle cx="150" cy="130" r="22" fill="{BLUE}"/><circle cx="250" cy="130" r="22" fill="{BLUE}"/>
<circle cx="142" cy="122" r="6" fill="{CREAM}" opacity=".7"/><circle cx="242" cy="122" r="6" fill="{CREAM}" opacity=".7"/>
<path d="M200 200 m-40 0 a40 14 0 1 0 80 0 a32 11 0 1 0 -64 0 a24 8 0 1 0 48 0 a16 5 0 1 0 -32 0" stroke="{GREY}" stroke-width="3"/>
<path d="M60 236 H340" stroke="{INK}" stroke-width="3"/>
<path d="M60 236 V200 M110 236 V210 M290 236 V210 M340 236 V200" stroke="{BERRY}" stroke-width="6"/>''', 200, 130)

A["boredom"] = svg(f'''
<path d="M30 220 Q200 196 370 220 V260 H30 Z" fill="{BLUE}" opacity=".35"/>
{person(110, 168, 1.1)}
<path d="M130 210 H190 V196 H130 Z" fill="{GREY}" fill-opacity=".8"/>
<ellipse cx="300" cy="196" rx="26" ry="18" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>
<circle cx="318" cy="166" r="15" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>
<path d="M312 152 L304 112 Q300 104 308 110 L318 150 M322 152 L330 112 Q336 104 334 114 L326 152" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>
<circle cx="323" cy="164" r="2.5" fill="{INK}"/><path d="M296 186 L310 180 L314 196 Z" fill="{BLUE}"/>
<circle cx="356" cy="196" r="13" fill="{GOLD}" stroke="{INK}" stroke-width="3"/><path d="M356 188 V196 L362 199" stroke="{INK}" stroke-width="2.5"/>
<path d="M200 70 L210 90 M230 60 L232 84" stroke="{GREY}" stroke-width="3"/>
{ground(214)}''', 200, 150)

A["beauty"] = svg(f'''
<path d="M30 200 H370" stroke="{INK}" stroke-width="3"/>
<path d="M120 196 Q140 150 200 150 Q260 150 280 196 Z" fill="{CREAM}" stroke="{INK}" stroke-width="5"/>
<path d="M150 170 Q200 150 250 176" stroke="{GREY}" stroke-width="3"/>
<path d="M140 176 Q120 110 150 80 Q170 64 186 80" stroke="{INK}" stroke-width="10"/>
<path d="M186 80 L206 86 L186 92 Z" fill="{BERRY}"/>
<path d="M120 206 Q140 240 200 240 Q260 240 280 206 Z" fill="{GREY}" fill-opacity=".3"/>
<path d="M330 196 V110 M346 196 V126 M314 196 V134" stroke="{INK}" stroke-width="4"/>
<path d="M326 110 h8 v24 h-8 Z" fill="{BLUE}"/>''', 200, 130)

A["lying"] = svg(f'''
<ellipse cx="200" cy="176" rx="130" ry="34" fill="{INK}"/><ellipse cx="200" cy="170" rx="112" ry="24" fill="{GREY}" fill-opacity=".5"/>
{"".join(f'<ellipse cx="{x}" cy="{y}" rx="18" ry="22" fill="{BLUE}" stroke="{INK}" stroke-width="3"/>' for x, y in ((150, 150), (186, 140), (222, 146), (258, 154), (170, 166), (240, 168)))}
<ellipse cx="206" cy="168" rx="18" ry="22" stroke="{GREY}" stroke-width="3" stroke-dasharray="5 6"/>
<ellipse cx="330" cy="232" rx="7" ry="9" fill="{INK}"/>
{ground(244)}''', 200, 150)

A["how_you_know"] = svg(f'''
<path d="M110 200 V140 Q110 90 180 90 H250 Q300 90 300 140 V200" fill="{GREY}" fill-opacity=".8"/>
<path d="M128 200 V236 M160 200 V236 M250 200 V236 M282 200 V236" stroke="{GREY}" stroke-width="18" opacity=".8"/>
<path d="M300 120 Q340 130 336 200 Q334 216 350 220" stroke="{GREY}" stroke-width="14" opacity=".8"/>
<path d="M280 96 Q250 130 270 150" fill="{GREY}" fill-opacity=".6" stroke="{INK}" stroke-width="3"/>
<path d="M110 120 Q90 140 96 170" stroke="{INK}" stroke-width="3"/>
{person(60, 180, .8)}{person(150, 190, .7, BLUE)}{person(370, 186, .8)}{person(212, 190, .7)}
{ground(236)}''', 210, 130)

A["punishment"] = svg(f'''
<path d="M40 196 Q80 184 120 196 T200 196 T280 196 T360 196" stroke="{BLUE}" stroke-width="4"/>
<path d="M60 216 Q100 204 140 216 T220 216 T300 216 T360 216" stroke="{GREY}" stroke-width="3"/>
<path d="M170 120 Q210 80 260 120 Q210 160 170 120 Z" fill="{GOLD}" stroke="{INK}" stroke-width="4"/>
<path d="M170 120 L144 100 L146 140 Z" fill="{GOLD}" stroke="{INK}" stroke-width="4"/>
<circle cx="236" cy="114" r="4" fill="{INK}"/>
<path d="M200 70 L206 58 L212 70 L224 64 L218 76" stroke="{BERRY}" stroke-width="3"/>
<path d="M60 236 L80 214 H130 L150 236 Z" fill="{INK}"/><path d="M98 214 L108 236" stroke="{CREAM}" stroke-width="3"/>''', 210, 120)

A["who_am_i"] = svg(f'''
<ellipse cx="200" cy="120" rx="70" ry="94" fill="{GREY}" fill-opacity=".35" stroke="{INK}" stroke-width="7"/>
{person(200, 70, 2.6, BLUE)}
{person(320, 196, .8)}
<path d="M80 180 L60 150 L90 150 Z M80 180 L70 146 M80 180 L82 146" fill="{GOLD}" stroke="{INK}" stroke-width="2"/>
{ground(236)}''', 200, 120)

A["is_it_art"] = svg(f'''
<path d="M120 40 H280 V200 H120 Z" stroke="{INK}" stroke-width="10"/>
<path d="M134 54 H266 V186 H134 Z" fill="{GREY}" fill-opacity=".2"/>
<path d="M160 160 Q160 110 200 110 Q240 110 240 160 Z" fill="{CREAM}" stroke="{INK}" stroke-width="5"/>
<path d="M176 160 Q176 128 200 128" stroke="{BLUE}" stroke-width="4"/>
<path d="M150 200 V236 H250 V200" fill="{INK}"/>
<path d="M300 236 V196 M290 196 H310" stroke="{BERRY}" stroke-width="4"/><circle cx="300" cy="186" r="9" fill="{BERRY}"/>
{ground(236)}''', 200, 120)

A["good_reason"] = svg(f'''
<path d="M200 220 V70" stroke="{INK}" stroke-width="7"/><path d="M170 228 H230" stroke="{INK}" stroke-width="8"/>
<path d="M90 92 L310 72" stroke="{INK}" stroke-width="6"/>
<path d="M90 92 L66 150 H114 Z M310 72 L286 130 H334 Z" fill="{GREY}" fill-opacity=".35" stroke="{INK}" stroke-width="3"/>
<path d="M62 150 Q90 172 118 150 Z" fill="{INK}"/><path d="M282 130 Q310 152 338 130 Z" fill="{INK}"/>
<path d="M76 130 H104 V146 H76 Z" fill="{BLUE}"/><path d="M84 112 H96 V130 H84 Z" fill="{BLUE}"/>
<path d="M300 116 h22 v12 h-22 Z" fill="{GOLD}"/>
<circle cx="200" cy="66" r="8" fill="{BERRY}"/>''', 200, 120)

A["how_science_knows"] = svg(f'''
<circle cx="120" cy="60" r="20" fill="{INK}"/>
<path d="M120 90 V200" stroke="{INK}" stroke-width="3" stroke-dasharray="4 10"/>
<circle cx="120" cy="214" r="20" fill="{GREY}" fill-opacity=".45"/>
<path d="M110 104 L120 120 L130 104" stroke="{BERRY}" stroke-width="4"/>
<circle cx="270" cy="120" r="46" stroke="{INK}" stroke-width="9"/><circle cx="270" cy="120" r="38" fill="{BLUE}" opacity=".35"/>
<path d="M304 154 L348 198" stroke="{INK}" stroke-width="14"/>
<path d="M40 236 H360" stroke="{INK}" stroke-width="3"/>
<path d="M60 236 V226 M80 236 V230 M100 236 V226 M120 236 V230 M140 236 V226 M160 236 V230 M180 236 V226" stroke="{INK}" stroke-width="2"/>''', 200, 130)

A["who_decides"] = svg(f'''
<path d="M80 236 V96 H130 V236 Z" fill="{INK}"/>
<path d="M170 236 V140 H220 V236 Z" fill="{GREY}" fill-opacity=".75"/>
<path d="M260 236 V200 H310 V236 Z" fill="{BLUE}"/>
<text x="105" y="84" text-anchor="middle" font-family="Unbounded, sans-serif" font-weight="700" font-size="22" fill="{INK}">13</text>
<text x="195" y="128" text-anchor="middle" font-family="Unbounded, sans-serif" font-weight="700" font-size="22" fill="{INK}">9</text>
<text x="285" y="188" text-anchor="middle" font-family="Unbounded, sans-serif" font-weight="700" font-size="22" fill="{INK}">3</text>
<path d="M330 130 V90 M340 126 V84 M350 130 V92" stroke="{BERRY}" stroke-width="6"/><path d="M324 130 H356 V150 H324 Z" fill="{BERRY}"/>
{ground(236)}''', 200, 130)

A["infinity"] = svg(f'''
{"".join(f'<path d="M{40 + 330 * (1 - .78 ** k) :.1f} {236 - 150 * .78 ** k:.1f} h{40 * .78 ** k:.1f} v{150 * .78 ** k:.1f} h-{40 * .78 ** k:.1f} Z" fill="{INK if k % 2 == 0 else GREY}" fill-opacity="{1 if k % 2 == 0 else .7}"/>' for k in range(12))}
<path d="M40 86 L370 236" stroke="{INK}" stroke-width="2" opacity=".4"/>
<path d="M74 140 h8 v14 h-8 Z" fill="{BLUE}"/>
<path d="M160 50 c-30 -30 -60 0 -30 15 c30 15 60 -45 90 -15 c30 30 -30 45 -60 0" stroke="{GOLD}" stroke-width="8"/>
{ground(236)}''', 300, 160)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, body in A.items():
        (OUT / f"{name}.svg").write_text(body, encoding="utf-8")
    print(len(A), "illustrations in", OUT)
