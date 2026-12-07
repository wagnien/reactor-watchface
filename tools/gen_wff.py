"""Generate res/raw/watchface.xml (Watch Face Format v2, needed for weather) for Reactor."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from art import BEZEL, GAUGE, HR_C, WX_C, RING, STEPS_BAR, GEARS, HANDS, PIVOT, SUN_PILLS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "app", "src", "main", "res", "raw")

GREEN, WHITE, GREY, RED, DIMWHITE, MINT = "#FF3DFF6E", "#FFF4F7F6", "#FFB9C2C0", "#FFFF2E3C", "#FFB8C2C0", "#FFE2FFE8"
ORB, INTER, INTER5 = "orbitron_500", "inter_600", "inter_500"
TEXT_SHADOW = '<Shadow color="#E6000000" offsetX="1" offsetY="2" radius="3"/>'
BEZEL_GREEN = "#FF18A246"   # seconds ring: deliberately darker than the other greens
GLOW = '<Shadow color="#CC3DFF6E" offsetX="0" offsetY="0" radius="7"/>'
HIDE_IN_AMBIENT = '<Variant mode="AMBIENT" target="alpha" value="0"/>'
SHOW_IN_AMBIENT = '<Variant mode="AMBIENT" target="alpha" value="255"/>'

def text(x, y, w, h, body, family, size, color, align="CENTER", name=None, deco=None):
    nm = f' name="{name}"' if name else ""
    if deco is None:  # white text gets a soft drop shadow for depth
        deco = TEXT_SHADOW if color == WHITE else ""
    return (f'<PartText x="{x}" y="{y}" width="{w}" height="{h}"{nm}>'
            f'<Text align="{align}" ellipsis="TRUE"><Font family="{family}" size="{size}" color="{color}">{body}{deco}</Font></Text></PartText>')

def tmpl(fmt, *exprs):
    return "<Template>" + fmt + "".join(f'<Parameter expression="{e}"/>' for e in exprs) + "</Template>"

def condition(cases, default):
    """cases: list of (name, expression, xml). The first true case wins."""
    exprs = "".join(f'<Expression name="{n}">{e}</Expression>' for n, e, _ in cases)
    comps = "".join(f'<Compare expression="{n}">{x}</Compare>' for n, _, x in cases)
    return f'<Condition><Expressions>{exprs}</Expressions>{comps}<Default>{default}</Default></Condition>'

def group(name, body, ambient_hidden=True, alpha=None):
    a = f' alpha="{alpha}"' if alpha is not None else ""
    return (f'<Group name="{name}" x="0" y="0" width="450" height="450"{a}>'
            f'{HIDE_IN_AMBIENT if ambient_hidden else ""}{body}</Group>')

def image(x, y, w, h, res, name=None, extra="", attrs=""):
    nm = f' name="{name}"' if name else ""
    return f'<PartImage x="{x}" y="{y}" width="{w}" height="{h}"{nm}{attrs}>{extra}<Image resource="{res}"/></PartImage>'

def arc(name, cx, cy, r_mid, thick, start, end_expr, color):
    """A live arc drawn under the plate; the plate's slots turn it into segments."""
    d = 2 * r_mid
    return (f'<PartDraw name="{name}" x="0" y="0" width="450" height="450">'
            f'<Arc centerX="{cx}" centerY="{cy}" width="{d}" height="{d}" startAngle="{start}" endAngle="{start}">'
            f'<Transform target="endAngle" value="{end_expr}"/>'
            f'<Stroke color="{color}" thickness="{thick}" cap="BUTT"/></Arc></PartDraw>')

# ---- animation expressions -------------------------------------------------
T = "([MINUTE] * 60 + [SECOND_MILLISECOND])"          # 0..3600 s, smooth
# degrees per second; each is a whole number of turns per hour, so nothing jumps on the hour
GEAR_SPEED = {"gear_ring": "3", "gear_hub": "-12", "gear_left": "9", "gear_right": "-9"}
BPM = "clamp([HEART_RATE], 40, 180)"
# 1.0 at rest, pops to 1.2 on each beat and settles within a fifth of the beat.
PULSE = f"(1 + 0.2 * clamp(1 - fract([SECOND_MILLISECOND] * {BPM} / 60) * 5, 0, 1))"

def gears():
    out = []
    for nm, ((cx, cy), r, *_ ) in GEARS.items():
        s = 2 * r + 8
        out.append(image(cx - s // 2, cy - s // 2, s, s, nm, name=nm, attrs=' pivotX="0.5" pivotY="0.5"',
                         extra=f'<Transform target="angle" value="{T} * {GEAR_SPEED[nm]}"/>'))
    return group("gears", "".join(out))

def live_arcs():
    cx, cy, r0, r1, a0, a1, _ = GAUGE
    batt_end = f"{a0} + {a1 - a0} * clamp([BATTERY_PERCENT], 0, 100) / 100"
    x, y, w, h, _ = STEPS_BAR
    w += 4  # slanted slots lean right
    steps_bar = (f'<PartDraw name="steps_bar" x="{x}" y="{y}" width="{w}" height="{h}">'
                 f'<Rectangle x="0" y="0" width="0" height="{h}"><Fill color="{GREEN}"/>'
                 f'<Transform target="width" value="{w} * clamp([STEP_PERCENT], 0, 100) / 100"/></Rectangle></PartDraw>')
    rmid, thick = (RING[0] + RING[1]) / 2, RING[1] - RING[0] + 3
    body = (
        arc("bezel_seconds", 225, 225, sum(BEZEL) / 2, BEZEL[1] - BEZEL[0] + 2, 0, "[SECOND_MILLISECOND] * 6", BEZEL_GREEN)
        + condition([("low", "[BATTERY_PERCENT] &lt;= 20",
                      arc("battery_low", cx, cy, (r0 + r1) / 2, r1 - r0 + 3, a0, batt_end, RED))],
                    arc("battery", cx, cy, (r0 + r1) / 2, r1 - r0 + 3, a0, batt_end, GREEN))
        + arc("hr_ring", *HR_C, rmid, thick, 0, "360 * clamp(([HEART_RATE] - 40) / 140, 0, 1)", RED)
        + condition([("wx", "[WEATHER.IS_AVAILABLE]",
                      arc("rain_ring", *WX_C, rmid, thick, 0, "3.6 * clamp([WEATHER.CHANCE_OF_PRECIPITATION], 0, 100)", GREEN))],
                    arc("rain_ring_off", *WX_C, rmid, thick, 0, "0", GREEN))
        + steps_bar)
    return group("live", body)

def battery():
    cx, cy = GAUGE[0], GAUGE[1]
    return (image(cx - 16, cy - 42, 32, 17, "ic_battery")
            + text(cx - 62, cy - 26, 68, 36, tmpl("%s", "[BATTERY_PERCENT]"), INTER, 29, WHITE, align="END", name="battery_value")
            + text(cx + 6, cy - 26, 32, 36, "%", INTER, 29, WHITE, align="START"))

def heart():
    cx, cy = HR_C
    hx, hy = cx, cy - 21                       # heart icon centre
    pulsing = image(hx - 15, hy - 14, 30, 28, "ic_heart", name="heart_pulse",
                    extra=(f'<Transform target="width" value="30 * {PULSE}"/>'
                           f'<Transform target="height" value="28 * {PULSE}"/>'
                           f'<Transform target="x" value="{hx} - 15 * {PULSE}"/>'
                           f'<Transform target="y" value="{hy} - 14 * {PULSE}"/>'))
    still = image(hx - 15, hy - 14, 30, 28, "ic_heart", attrs=' alpha="140"')
    vbox = (cx - 36, cy - 16, 72, 38)
    value = condition([("hr", "[HEART_RATE] &gt; 0",
                        pulsing + text(*vbox, tmpl("%s", "[HEART_RATE]"), INTER, 34, WHITE, name="hr_value"))],
                      still + text(*vbox, "--", INTER, 34, WHITE))
    return value + text(cx - 30, cy + 19, 60, 16, "BPM", INTER5, 14, WHITE)

WX_ICONS = [  # (name, expression, icon) checked in order
    ("w_na", "![WEATHER.IS_AVAILABLE]", "wx_none"),
    ("w_clear_d", "([WEATHER.CONDITION] == 1 || [WEATHER.CONDITION] == 8) &amp;&amp; [WEATHER.IS_DAY]", "wx_sun"),
    ("w_clear_n", "[WEATHER.CONDITION] == 1 || [WEATHER.CONDITION] == 8", "wx_moon"),
    ("w_pc_d", "[WEATHER.CONDITION] == 14 &amp;&amp; [WEATHER.IS_DAY]", "wx_pc_day"),
    ("w_pc_n", "[WEATHER.CONDITION] == 14", "wx_pc_night"),
    ("w_cloud", "[WEATHER.CONDITION] == 2", "wx_cloud"),
    ("w_rain", "[WEATHER.CONDITION] == 4 || [WEATHER.CONDITION] == 6 || [WEATHER.CONDITION] == 12", "wx_rain"),
    ("w_storm", "[WEATHER.CONDITION] == 9", "wx_storm"),
    ("w_snow", "[WEATHER.CONDITION] == 5 || [WEATHER.CONDITION] == 7 || [WEATHER.CONDITION] == 10 || [WEATHER.CONDITION] == 11", "wx_snow"),
    ("w_fog", "[WEATHER.CONDITION] == 3 || [WEATHER.CONDITION] == 13", "wx_fog"),
    ("w_wind", "[WEATHER.CONDITION] == 15", "wx_wind"),
]

def weather():
    cx, cy = WX_C
    ic = lambda res: image(cx - 20, cy - 41, 40, 40, res)
    icons = condition([(n, e, ic(r)) for n, e, r in WX_ICONS], ic("wx_none"))
    tb = (cx - 42, cy - 1, 84, 36)
    temp = condition(
        [("na", "![WEATHER.IS_AVAILABLE]", text(*tb, "--", INTER, 30, WHITE)),
         ("f", "[WEATHER.TEMPERATURE_UNIT] == 2", text(*tb, tmpl("%s°F", "round([WEATHER.TEMPERATURE])"), INTER, 30, WHITE, name="temp_f"))],
        text(*tb, tmpl("%s°C", "round([WEATHER.TEMPERATURE])"), INTER, 30, WHITE, name="temp_c"))
    return icons + temp

def digital(ambient):
    """HH:mm + seconds + date in the octagon."""
    color, deco = (DIMWHITE, "") if ambient else (MINT, GLOW)
    sec = "" if ambient else text(287, 292, 44, 30, tmpl("%s", "[SECOND_Z]"), ORB, 23, GREEN, align="START", name="seconds", deco=GLOW)
    hm = lambda h: text(125, 278, 160, 50, tmpl("%s:%s", h, "[MINUTE_Z]"), ORB, 42, color, align="END", deco=deco)
    clock = condition([("h24" + ("a" if ambient else ""), "[IS_24_HOUR_MODE]", hm("[HOUR_0_23_Z]"))], hm("[HOUR_1_12_Z]"))
    day_col = "#FF2E9E63" if ambient else GREEN
    date = (text(137, 326, 68, 23, "<Upper>" + tmpl("%s", "[DAY_OF_WEEK_S]") + "</Upper>", INTER, 18, WHITE if not ambient else DIMWHITE, align="END")
            + text(205, 324, 42, 26, tmpl("%s", "[DAY_Z]"), ORB, 21, day_col, deco="" if ambient else GLOW)
            + text(247, 326, 68, 23, "<Upper>" + tmpl("%s", "[MONTH_S]") + "</Upper>", INTER, 18, WHITE if not ambient else DIMWHITE, align="START"))
    if ambient:
        return (f'<Group name="digital_ambient" x="0" y="0" width="450" height="450" alpha="0">'
                f'{SHOW_IN_AMBIENT}{clock}{date}</Group>')
    return group("digital", clock + sec + date)

def steps():
    return (image(171, 360, 22, 22, "ic_steps")
            + text(193, 357, 92, 29, tmpl("%s", "[STEP_COUNT]"), INTER, 24, WHITE, name="steps_value"))

def complication_slot(slot_id, rect, provider, ptype, name, tint):
    x, y, w, h = rect
    mono = '<Image resource="[COMPLICATION.MONOCHROMATIC_IMAGE]"/>'
    icon = lambda sz, yy: f'<PartImage x="{(w-sz)//2}" y="{yy}" width="{sz}" height="{sz}" tintColor="{tint}">{mono}</PartImage>'
    short = icon(15, 0) + text(1, 14, w - 2, 22, tmpl("%s", "[COMPLICATION.TEXT]"), INTER, 19, WHITE)
    rng = ("clamp(([COMPLICATION.RANGED_VALUE_VALUE] - [COMPLICATION.RANGED_VALUE_MIN]) / "
           "([COMPLICATION.RANGED_VALUE_MAX] - [COMPLICATION.RANGED_VALUE_MIN] + 0.0001), 0, 1)")
    bw = w - 24
    ranged = (icon(14, 0) + text(1, 12, w - 2, 20, tmpl("%s", "[COMPLICATION.TEXT]"), INTER, 18, WHITE)
              + f'<PartDraw x="12" y="{h-4}" width="{bw}" height="3"><Rectangle x="0" y="0" width="{bw}" height="3"><Fill color="#FF1E3A28"/></Rectangle></PartDraw>'
              + f'<PartDraw x="12" y="{h-4}" width="{bw}" height="3"><Rectangle x="0" y="0" width="{bw}" height="3"><Fill color="{GREEN}"/>'
              + f'<Transform target="width" value="{bw} * {rng}"/></Rectangle></PartDraw>')
    small = f'<PartImage x="{(w-28)//2}" y="{(h-28)//2}" width="28" height="28"><Image resource="[COMPLICATION.SMALL_IMAGE]"/></PartImage>'
    monoc = icon(24, (h - 24) // 2)
    return (f'<ComplicationSlot slotId="{slot_id}" name="{name}" displayName="{name}" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'supportedTypes="SHORT_TEXT RANGED_VALUE SMALL_IMAGE MONOCHROMATIC_IMAGE" isCustomizable="TRUE">'
            f'<DefaultProviderPolicy defaultSystemProvider="{provider}" defaultSystemProviderType="{ptype}"/>'
            f'<BoundingRoundBox x="0" y="0" width="{w}" height="{h}" cornerRadius="12"/>'
            f'<Complication type="SHORT_TEXT">{short}</Complication>'
            f'<Complication type="RANGED_VALUE">{ranged}</Complication>'
            f'<Complication type="SMALL_IMAGE">{small}</Complication>'
            f'<Complication type="MONOCHROMATIC_IMAGE">{monoc}</Complication>'
            f'{HIDE_IN_AMBIENT}</ComplicationSlot>')

def clock(ambient):
    sfx = "_aod" if ambient else ""
    alpha, variant = ("0", "255") if ambient else ("255", "0")
    def h(tag, nm):
        w, hh, py = HANDS[nm]
        return (f'<{tag} resource="{nm}{sfx}" x="{PIVOT[0] - w // 2}" y="{PIVOT[1] - py}" width="{w}" height="{hh}" '
                f'pivotX="0.5" pivotY="{py / hh:.6f}"')
    second = "" if ambient else h("SecondHand", "hand_second").replace(f'resource="hand_second{sfx}"', 'resource="hand_second"') + '><Sweep frequency="15"/></SecondHand>'
    return (f'<AnalogClock x="0" y="0" width="450" height="450" alpha="{alpha}">'
            f'{h("HourHand", "hand_hour")}/>{h("MinuteHand", "hand_minute")}/>{second}'
            f'<Variant mode="AMBIENT" target="alpha" value="{variant}"/></AnalogClock>')

def watchface():
    return f'''<?xml version="1.0" encoding="utf-8"?>
<WatchFace width="450" height="450" clipShape="CIRCLE">
  <Metadata key="CLOCK_TYPE" value="ANALOG"/>
  <Metadata key="PREVIEW_TIME" value="10:08:36"/>
  <Scene backgroundColor="#FF000000">
    {gears()}
    {image(0, 0, 450, 450, "bg", name="background", extra=HIDE_IN_AMBIENT)}
    {live_arcs()}
    {image(0, 0, 450, 450, "plate", name="plate", extra=HIDE_IN_AMBIENT)}
    {image(0, 0, 450, 450, "bg_aod", name="background_ambient", attrs=' alpha="0"', extra=SHOW_IN_AMBIENT)}
    {group("data", battery() + heart() + weather() + steps())}
    {digital(False)}
    {digital(True)}
    {complication_slot(0, (SUN_PILLS[0][0] + 3, SUN_PILLS[0][1] + 2, 70, 34), "SUNRISE_SUNSET", "SHORT_TEXT", "Left slot (sun)", "#FFFFC72C")}
    {complication_slot(1, (SUN_PILLS[1][0] + 3, SUN_PILLS[1][1] + 2, 70, 34), "NEXT_EVENT", "SHORT_TEXT", "Right slot (set to sunset)", "#FFFF9A1F")}
    {clock(False)}
    {clock(True)}
    {image(PIVOT[0] - 13, PIVOT[1] - 13, 26, 26, "cap", name="cap", extra=HIDE_IN_AMBIENT)}
  </Scene>
</WatchFace>
'''

if __name__ == "__main__":
    os.makedirs(RAW_DIR, exist_ok=True)
    open(f"{RAW_DIR}/watchface.xml", "w", encoding="utf-8").write(watchface())
    print("wrote watchface.xml")
