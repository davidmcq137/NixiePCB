"""Generate NixieESP32Ctrl.kicad_sch. Run from the project folder: python3 scripts/make_sch.py
Parts are connected by net name; check_nets.py compares the result with a separate list."""
import re, uuid, math
NS = uuid.UUID("5b0d9a4e-3f0c-4c0e-9d7a-6a4f4e53b2c1"); n = [0]
def U(t=None):
    n[0] += 1; return str(uuid.uuid5(NS, t or f"i{n[0]}"))
f = lambda v: f"{round(v,4):g}"
PROJ, ROOT = "NixieESP32Ctrl", U("root")

# ---- libraries: give the EasyEDA symbols real pin types, so the rule check means something
I, O, P, PO, B, X = "input", "output", "power_in", "power_out", "bidirectional", "passive"
def T(**k): return {p: t for t, ps in k.items() for p in ps.split()}
TYPES = {
 "ESP32-S3-WROOM-1": {**{str(i): B for i in range(4, 40)}, "1": P, "2": P, "3": I, "40": P, "41": P},
 "AP63203WU-7": T(input="1 2", power_in="3 4", output="5", passive="6"),
 "SN74AHCT125DR": T(input="1 2 4 5 9 10 12 13", tri_state="3 6 8 11", power_in="7 14"),
 "74HC4060D,653": T(input="11 12", output="1 2 3 4 5 6 7 9 10 13 14 15", power_in="8 16"),
 "DS3231MZ+": T(open_collector="1 3", power_in="2 5", bidirectional="4 7", input="8", passive="6"),
}
def blocks(t):
    out = {}
    for m in re.finditer(r'\n\t\(symbol "([^"]+)"', t):
        out[m.group(1)] = t[m.start()+1:t.index("\n\t)", m.end()) + 3]
    return out
lib = open("lib/jlc.kicad_sym").read(); BL = blocks(lib)
PINRE = re.compile(r'\(pin \w+ \w+.*?\n\t\t\t\)', re.S)
PINS, NAMES = {}, {}
for name, b in list(BL.items()):
    def fix(m):
        num = re.search(r'\(number "([^"]+)"', m.group(0)).group(1)
        return re.sub(r'\(pin \w+ ', f'(pin {TYPES.get(name,{}).get(num, X)} ', m.group(0), count=1)
    nb = PINRE.sub(fix, b); lib = lib.replace(b, nb); BL[name] = nb
    PINS["jlc:"+name], NAMES["jlc:"+name] = {}, {}
    for m in PINRE.finditer(nb):
        q = m.group(0); x, y, a = map(float, re.search(r'\(at (\S+) (\S+) (\S+)\)', q).groups())
        num = re.search(r'\(number "([^"]+)"', q).group(1)
        PINS["jlc:"+name][num] = (x, y, a); NAMES["jlc:"+name][num] = re.search(r'\(name "([^"]*)"', q).group(1)
open("lib/jlc.kicad_sym", "w").write(lib)

def eff(hide=False, just="", s=1.27): return f'(effects (font (size {s} {s})){" (justify "+just+")" if just else ""}{" (hide yes)" if hide else ""})'
CT = {}
def custom(name, ref, pins, gfx, power=False, fp=""):
    PT = "\n".join(f'\t\t\t(pin {t} line (at {f(x)} {f(y)} {a}) (length 0) (name "{nm}" {eff()}) (number "{no}" {eff()}))' for no, nm, t, x, y, a in pins)
    CT[name] = (f'\t(symbol "{name}"{" (power global)" if power else ""} (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes)) (exclude_from_sim no) (in_bom no) (on_board yes)\n'
      f'\t\t(property "Reference" "{ref}" (at 0 3.81 0) {eff(power)})\n\t\t(property "Value" "{name}" (at 0 -3.81 0) {eff()})\n'
      f'\t\t(property "Footprint" "{fp}" (at 0 0 0) {eff(True)})\n\t\t(property "Datasheet" "" (at 0 0 0) {eff(True)})\n\t\t(property "Description" "" (at 0 0 0) {eff(True)})\n'
      f'\t\t(symbol "{name}_0_1" {gfx})\n\t\t(symbol "{name}_1_1"\n{PT}\n\t\t)\n\t)')
    PINS["ct:"+name] = {p[0]: (p[3], p[4], p[5]) for p in pins}
line = lambda *p: "(polyline (pts " + " ".join(f"(xy {a} {b})" for a, b in p) + ") (stroke (width 0) (type default)) (fill (type none)))"
UP = ("+12V", "VIN", "+3V3", "+5V_NIXIE", "VBUS")
for r in UP: custom(r, "#PWR", [("1", r, P, 0, 0, 90)], line((0,0),(0,2.54))+line((-.76,1.27),(0,2.54),(.76,1.27)), True)
custom("GND", "#PWR", [("1", "GND", P, 0, 0, 270)], line((0,0),(0,-1.27),(1.27,-1.27),(0,-2.54),(-1.27,-1.27),(0,-1.27)), True)
custom("PWR_FLAG", "#FLG", [("1", "pwr", PO, 0, 0, 90)], line((0,0),(0,1.27),(-1,1.9),(0,2.54),(1,1.9),(0,1.27)), True)
circ = "(circle (center 0 0) (radius 1.27) (stroke (width 0.254) (type default)) (fill (type none)))"
custom("TestPoint", "TP", [("1", "1", X, 0, -1.27, 90)], circ, fp="ct:TestPoint_Pad_D1.5mm")
custom("MountingHole", "H", [], circ, fp="ct:MountingHole_3.2mm_M3")
open("lib/ct.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_sch")\n\t(generator_version "10.0")\n' + "\n".join(CT.values()) + "\n)\n")

# ---- sheet
o, used, pw = [], set(), [0]
sn = lambda v: round(v/1.27)*1.27
M = 7.62   # margin added to every position, to clear the page border
def pos(lid, x, y, rot):
    r = math.radians(rot); c, s = round(math.cos(r)), round(math.sin(r))
    return {k: (x + a*c - b*s, y - (a*s + b*c), (ang + rot) % 360) for k, (a, b, ang) in PINS[lid].items()}
def place(lid, ref, val, x, y, rot, ra, va, props="", bom=True, rhide=False, vjust="", fp=""):
    used.add(lid)
    o.append(f'\t(symbol (lib_id "{lid}") (at {f(x)} {f(y)} {rot}) (unit 1) (exclude_from_sim no) (in_bom {"yes" if bom else "no"}) (on_board yes) (dnp no) (uuid "{U("sym"+ref)}")\n'
     f'\t\t(property "Reference" "{ref}" (at {f(ra[0])} {f(ra[1])} {rot%180}) {eff(rhide, vjust)})\n\t\t(property "Value" "{val}" (at {f(va[0])} {f(va[1])} {rot%180}) {eff(just=vjust)})\n'
     f'\t\t(property "Footprint" "{fp}" (at {f(x)} {f(y)} 0) {eff(True)})\n\t\t(property "Datasheet" "" (at {f(x)} {f(y)} 0) {eff(True)})\n\t\t(property "Description" "" (at {f(x)} {f(y)} 0) {eff(True)})\n{props}'
     f'\t\t(instances (project "{PROJ}" (path "/{ROOT}" (reference "{ref}") (unit 1))))\n\t)')
def wire(a, b): o.append(f'\t(wire (pts (xy {f(a[0])} {f(a[1])}) (xy {f(b[0])} {f(b[1])})) (stroke (width 0) (type default)) (uuid "{U()}"))')
def label(t, p, rot): o.append(f'\t(label "{t}" (at {f(p[0])} {f(p[1])} {rot}) {eff(just="right bottom" if rot in (180, 270) else "left bottom")} (uuid "{U()}"))')
def text(t, x, y, s=1.6):
    x, y = x+M, y+M; o.append(f'\t(text "{t}" (exclude_from_sim no) (at {f(x)} {f(y)} 0) (effects (font (size {s} {s}){" (bold yes)" if s > 2 else ""}) (justify left top)) (uuid "{U()}"))')
def box(x1, y1, x2, y2, title):
    o.append(f'\t(rectangle (start {f(x1+M)} {f(y1+M)}) (end {f(x2+M)} {f(y2+M)}) (stroke (width 0.2) (type dash)) (fill (type none)) (uuid "{U()}"))'); text(title, x1+2, y1+2, 2.2)
def power(net, p, side=0):
    """side: -1 or 1 turns the symbol to point left or right, for IC pins."""
    pw[0] += 1; up = net != "GND"
    if side:
        rot = 90 if (side < 0) == up else 270
        place("ct:"+net, f"#PWR{pw[0]:03d}", net, p[0], p[1], rot, p, (p[0]+side*3.2, p[1]), bom=False, rhide=True, vjust="right" if (side < 0) != (rot == 90) else "left")
        o[-1] = re.sub(r'(\(property "Value" "[^"]*" \(at \S+ \S+ )\d+\)', r'\g<1>90)', o[-1]); return
    place("ct:"+net, f"#{'FLG' if net == 'PWR_FLAG' else 'PWR'}{pw[0]:03d}", net, p[0], p[1], 0, p, (p[0], p[1] + (-3.6 if up else 4)), bom=False, rhide=True)
LCSC = {}
def part(name, ref, val, x, y, nets, rot=0, stub=2.54, bom=True, dy=None):
    """nets: pin number -> net name, or None for deliberately unconnected."""
    lid = name if ":" in name else "jlc:"+name; x, y = sn(x+M), sn(y+M); ps = pos(lid, x, y, rot)
    fp = lc = ""
    if lid.startswith("jlc:"):
        b = BL[name]; fp = "jlc:" + re.search(r'"Footprint" "(?:[^":]*:)?([^"]+)"', b).group(1); lc = re.search(r'"LCSC Part" "([^"]+)"', b).group(1)
    else: fp = re.search(r'"Footprint" "([^"]*)"', CT[name[3:]]).group(1)
    ys = [p[1] for p in ps.values()] or [y]
    if len(ps) > 3 and lid[:4] == "jlc:":   # clear the drawn body, not just the pins
        for a in re.findall(r'\(rectangle\s*\(start \S+ (\S+)\)\s*\(end \S+ (\S+)\)', BL[name]): ys = ys + [y-float(v) for v in a]
    small = len(ps) <= 2; vert = small and len(ps) == 2 and abs(ps["1"][0]-ps["2"][0]) < .1 if "1" in ps and len(ps) == 2 else False
    if name in ("B2B-XH-A", "PZ254V-11-03P_C2937625"): ra, va, vj = (x+8, y-1.3), (x+8, y+1.3), "left"
    elif vert: ra, va, vj = (x+2.8, y-1.3), (x+2.8, y+1.3), "left"
    elif len(ps) == 3: ra, va, vj = (x+7, y-1.3), (x+7, y+1.3), "left"
    else:
        d = dy or (2.8 if small else 3.3); ra, va, vj = (x, min(ys)-d), (x, max(ys)+d), ""
    o_n = len(o)
    place(lid, ref, val, x, y, rot, ra, va, f'\t\t(property "LCSC" "{lc}" (at {f(x)} {f(y)} 0) {eff(True)})\n' if lc else "", bom=bom, fp=fp, vjust=vj)
    if rot % 180: o[o_n] = re.sub(r'(\(property "(?:Reference|Value)" "[^"]*" \(at \S+ \S+ )\d+\)', lambda m: m.group(1)+("90)" if vert or len(ps) > 3 else "0)"), o[o_n])
    assert set(nets) == set(ps), (ref, "pins not covered:", set(ps) ^ set(nets))
    done = {}
    for k, (px, py, a) in ps.items():
        net = nets[k]; key = (round(px, 2), round(py, 2))
        if key in done: assert done[key] == net, (ref, k); continue
        done[key] = net
        if net is None: o.append(f'\t(no_connect (at {f(px)} {f(py)}) (uuid "{U()}"))'); continue
        dx, dy_ = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]
        e = (px + dx*stub, py + dy_*stub); wire((px, py), e)
        if net == "GND" or net in UP: power(net, e, 0 if small or dy_ else dx)
        else: label(net, e, {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[(dx, dy_)])
def by_name(name, m, rest="error"):
    return {k: (m[nm] if nm in m else (None if rest is None else m[k])) for k, nm in NAMES["jlc:"+name].items()}
R = {"150":"0603WAF1500T5E","1k":"0603WAF1001T5E","2.2k":"0603WAF2201T5E","4.7k":"0603WAF4701T5E","5.1k":"0603WAF5101T5E","10k":"0603WAF1002T5E","15k":"0603WAF1502T5E",
     "68k":"0603WAF6802T5E","75k":"0603WAF7502T5E","100k":"0603WAF1003T5E","470k":"0603WAF4703T5E","22":"0603WAF220JT5E"}
C = {"10nF":"0603B103K500NT","100nF":"CC0603KRX7R9BB104","1uF":"CL10A105KB8NNNC","10uF":"CL21A106KAYNNNE","22uF":"CL21A226MAQNNNE"}
def vrot(name):  # rotation that stands a two-pin part up with pin 1 at the top
    a, b = PINS["jlc:"+name]["1"], PINS["jlc:"+name]["2"]
    if abs(a[0]-b[0]) < .1: return 0 if a[1] > b[1] else 180
    return 270 if a[0] < b[0] else 90
def res(ref, v, x, y, a, b, h=False): part(R[v], ref, v, x, y, {"1": a, "2": b}, 0 if h else vrot(R[v]))
def cap(ref, v, x, y, a): part(C[v], ref, v, x, y, {"1": a, "2": "GND"}, vrot(C[v]))
def capn(ref, v, x, y, a, b): part(C[v], ref, v, x, y, {"1": a, "2": b}, 0)
def dio(name, ref, v, x, y, A, K): part(name, ref, v, x, y, by_name(name, {"A": A, "K": K}))

# Power
box(8, 8, 206, 84, "Power: clock's 12 V or USB in, 3.3 V out")
part("PZ254V-11-06P", "J2", "Main Board", 32, 32, {"1":"OPTO_OUT","2":"STR_OUT","3":"DATA_OUT","4":"CLK_OUT","5":"+5V_NIXIE","6":"GND"}, stub=5.08)
part("B2B-XH-A", "J6", "12V IN", 32, 59, {"1":"+12V","2":"GND"}, stub=5.08)
dio("SS34_C8678", "D1", "SS34", 66, 28, "+12V", "VIN"); dio("SS34_C8678", "D2", "SS34", 66, 46, "VBUS", "VIN")
cap("C1", "22uF", 52, 32, "+5V_NIXIE"); cap("C2", "10uF", 86, 36, "VIN"); cap("C17", "10uF", 100, 36, "VIN")
part("SMAJ15A-C148216", "D6", "SMAJ15A", 114, 36, {"1":"VIN","2":"GND"}, vrot("SMAJ15A-C148216"))
part("AP63203WU-7", "U2", "AP63203WU-7", 142, 36, by_name("AP63203WU-7", {"EN":"VIN","GND":"GND","SW":"SW","VIN":"VIN","FB":"+3V3","BST":"BST"}))
capn("C16", "100nF", 168, 20, "BST", "SW"); part("FXL0420-4R7-M", "L1", "4.7uH", 168, 36, {"1":"SW","2":"+3V3"})
res("R35", "5.1k", 62, 61, "VBUS", "GND")
cap("C3", "22uF", 184, 46, "+3V3"); cap("C4", "22uF", 197, 46, "+3V3")
for i, r in enumerate(("+5V_NIXIE", "+12V", "VBUS", "VIN", "+3V3", "GND")):
    p = (sn(20+M+i*22), sn(76+M)); power("PWR_FLAG", p); q = (p[0]+7.62, p[1]); wire(p, q); power(r, q)
text("D1 and D2 stop USB and the 12 V feeding each other. R35 drains\\nleakage from USB's supply pin. D6 limits plug-in surges.\\nJ2's 5 V powers only the buffer and watchdog.", 88, 57)

# USB
box(210, 8, 412, 84, "USB-C: programming and rescue")
part("TYPE-C-31-M-12", "J1", "USB-C", 244, 42, by_name("TYPE-C-31-M-12", {"EH":"GND","CC1":"CC1","CC2":"CC2","DP1":"USB_DP","DP2":"USB_DP","DN1":"USB_DN","DN2":"USB_DN","SBU1":None,"SBU2":None,"VBUS":"VBUS","GND":"GND"}), stub=5.08)
res("R3", "5.1k", 290, 36, "CC1", "GND"); res("R4", "5.1k", 306, 36, "CC2", "GND")
part("USBLC6-2SC6_C2827654", "U6", "USBLC6-2SC6", 350, 40, {"1":"USB_DN","6":"USB_DN","3":"USB_DP","4":"USB_DP","2":"GND","5":"VBUS"}, stub=5.08)
cap("C5", "1uF", 392, 36, "VBUS")

# Processor
box(8, 88, 206, 200, "Processor")
io = {"EN":"EN","IO0":"BOOT","GND":"GND","3V3":"+3V3","IO19":"USB_DN","IO20":"USB_DP","IO4":"OPTO","IO5":"STR","IO6":"DATA","IO7":"CLK","IO15":"ENC_A","IO16":"ENC_B","IO17":"ENC_BTN",
      "IO8":"SDA","IO9":"SCL","IO21":"HEARTBEAT","IO47":"LED_STATUS","IO38":"TRIP_SENSE","RXD0":"RXD0","TXD0":"TXD0"}
part("ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1-N8R2", 82, 142, by_name("ESP32-S3-WROOM-1", io, None), stub=5.08)
cap("C6", "22uF", 142, 108, "+3V3"); cap("C7", "100nF", 158, 108, "+3V3")
res("R5", "10k", 142, 136, "+3V3", "EN"); cap("C8", "1uF", 158, 136, "EN")
res("R6", "10k", 178, 136, "+3V3", "BOOT")
part("TS-1187A-B-A-B", "SW1", "RESET", 150, 166, {"1":"EN","2":"EN","3":"GND","4":"GND"}); part("TS-1187A-B-A-B", "SW2", "BOOT", 184, 166, {"1":"BOOT","2":"BOOT","3":"GND","4":"GND"})
res("R7", "1k", 146, 188, "LED_STATUS", "LED1_A", True); dio("0603Green509-620mcd", "LED1", "Green", 174, 188, "LED1_A", "GND")
for i, nt in enumerate(("TXD0", "RXD0")): part("ct:TestPoint", f"TP{i+1}", nt, 188+i*10, 104, {"1": nt}, bom=False)

# Buffer
box(210, 88, 412, 156, "5 V signals to the nixie board")
part("SN74AHCT125DR", "U3", "SN74AHCT125DR", 300, 120, {"1":"WD_TRIP","2":"OPTO","3":"OPTO_BUF","4":"GND","5":"STR","6":"STR_BUF","7":"GND","10":"GND","9":"DATA","8":"DATA_BUF","13":"GND","12":"CLK","11":"CLK_BUF","14":"+5V_NIXIE"}, stub=5.08)
cap("C9", "100nF", 334, 118, "+5V_NIXIE")
for i, nt in enumerate(("OPTO", "STR", "DATA", "CLK")): res(f"R{8+i}", "10k", 220+i*14, 118, nt, "GND")
for i, (nt, v) in enumerate((("OPTO","150"), ("STR","22"), ("DATA","22"), ("CLK","22"))): res(f"R{12+i}", v, 368, 106+i*12, nt+"_BUF", nt+"_OUT", True)
res("R16", "10k", 396, 118, "OPTO_OUT", "GND")
text("Powered only from the nixie board. A watchdog trip turns off OPTO_OUT, so every tube and separator goes dark.", 214, 148)

# Watchdog
box(8, 204, 412, 288, "Hardware watchdog: trips about 150 s after the last slot machine run")
part("2N7002", "Q1", "2N7002", 48, 240, by_name("2N7002", {"G":"HEARTBEAT","S":"GND","D":"HB_5V"})); res("R17", "100k", 24, 258, "HEARTBEAT", "GND"); res("R18", "10k", 80, 228, "+5V_NIXIE", "HB_5V")
capn("C10", "100nF", 112, 226, "HB_5V", "HB_EDGE"); dio("1N4148W_C81598", "D3", "1N4148W", 112, 246, "GND", "HB_EDGE"); res("R19", "100k", 146, 252, "HB_EDGE", "GND"); res("R20", "1k", 146, 226, "HB_EDGE", "WD_CLEAR", True)
part("74HC4060D,653", "U4", "74HC4060D", 204, 242, {"1":None,"2":None,"3":"WD_TRIP","4":None,"5":None,"6":None,"7":None,"8":"GND","9":"OSC_C","10":"OSC_R","11":"OSC_IN","12":"WD_CLEAR","13":None,"14":None,"15":None,"16":"+5V_NIXIE"}, stub=5.08)
res("R21", "470k", 264, 224, "OSC_IN", "OSC_NODE", True); res("R22", "75k", 264, 239, "OSC_R", "OSC_NODE", True); capn("C11", "100nF", 264, 254, "OSC_C", "OSC_NODE"); dio("1N4148W_C81598", "D4", "1N4148W", 264, 269, "WD_TRIP", "OSC_IN")
cap("C12", "100nF", 312, 236, "+5V_NIXIE"); res("R23", "100k", 334, 236, "+5V_NIXIE", "WD_TRIP"); res("R24", "2.2k", 362, 228, "WD_TRIP", "LED2_A", True); dio("KT-0603R", "LED2", "Red", 362, 246, "LED2_A", "GND")
text("Only a falling edge on HEARTBEAT clears the counter. Q13 goes high after 8192 cycles at 53 Hz,\\nand D4 then stops the oscillator so the trip stays latched. LED2 lights when tripped.", 12, 277)

# Trip outputs
box(416, 8, 586, 100, "Trip: restart the processor, shut off the high voltage")
capn("C13", "1uF", 436, 32, "WD_TRIP", "RST_EDGE"); dio("1N4148W_C81598", "D5", "1N4148W", 440, 50, "GND", "RST_EDGE"); res("R25", "1k", 474, 32, "RST_EDGE", "RST_B", True); res("R26", "10k", 474, 50, "RST_B", "GND")
part("MMBT3904-C20526", "Q2", "MMBT3904", 504, 40, by_name("MMBT3904-C20526", {"B":"RST_B","E":"GND","C":"EN"}))
res("R27", "10k", 440, 76, "WD_TRIP", "TRIP_SENSE", True); res("R28", "15k", 474, 84, "TRIP_SENSE", "GND")
res("R29", "1k", 548, 28, "+5V_NIXIE", "HV_LED_A", True); part("EL357N", "U7", "EL357N", 548, 46, {"1":"HV_LED_A","2":"WD_TRIP","3":"GND","4":"HV_SHDN"}, stub=5.08)
part("PZ254V-11-03P_C2937625", "J4", "HV Shutdown", 552, 68, {"1":"HV_SHDN","2":"GND","3":"HV_ON"}, stub=5.08); res("R36", "10k", 516, 66, "+12V", "HV_SHDN")
text("J4 to the 170 V supply's SHDN: pin 1 for an NCH6100HV (high = off),\\npin 3 for an NCH6300HV (high = on), never both. U7 conducts while\\nall is well. A trip or loss of the 5 V stops it: both supplies go off.", 492, 84)

# Clock and knob
box(416, 104, 586, 172, "Real-time clock")
part("DS3231MZ+", "U5", "DS3231MZ+", 456, 138, by_name("DS3231MZ+", {"32kHz":None,"VCC":"+3V3","~{INT}/SQW":None,"~{RST}":None,"GND":"GND","VBAT":"VBAT","SDA":"SDA","SCL":"SCL"}), stub=5.08)
part("XDCR-2032-603", "BT1", "CR2032", 520, 154, {"1":"VBAT","2":"GND"}); cap("C14", "100nF", 500, 134, "+3V3")
for i, nt in enumerate(("SDA", "SCL")): res(f"R{33+i}", "4.7k", 528+i*18, 134, "+3V3", nt)
box(416, 176, 586, 226, "Knob")
part("PZ254V-11-05P", "J3", "Rotary Encoder", 452, 202, {"1":"ENC_A","2":"GND","3":"ENC_B","4":"GND","5":"ENC_BTN"}, stub=5.08)
for i, nt in enumerate(("ENC_A", "ENC_B", "ENC_BTN")): res(f"R{30+i}", "10k", 500+i*18, 200, "+3V3", nt)
box(480, 230, 586, 288, "Sensor connector")
part("SM04B-SRSS-TB", "J5", "STEMMA QT", 516, 254, {"1":"GND","2":"+3V3","3":"SDA","4":"SCL","5":"GND","6":"GND"}, 90, stub=5.08, dy=5)
cap("C15", "100nF", 560, 252, "+3V3")
text("Qwiic / STEMMA QT, 3.3 V I2C, shared with the clock chip.\\nFor a BME280 or similar on a short cable outside the case.", 484, 276)
for i in range(4): part("ct:MountingHole", f"H{i+1}", "M3", 312+i*14, 172, {}, bom=False)
box(416, 230, 476, 288, "NCH6300HV output")
res("R37", "10k", 433, 246, "HV_SHDN", "HV_ON_B", True)
part("SS8550_C8542", "Q3", "SS8550", 440, 264, by_name("SS8550_C8542", {"B":"HV_ON_B","E":"+12V","C":"HV_ON_C"}))
res("R39", "1k", 440, 282, "HV_ON_C", "HV_ON", True); res("R38", "10k", 466, 262, "HV_ON", "GND")

L = [(BL if l[:3] == "jlc" else CT)[l.split(":", 1)[1]].replace(f'(symbol "{l.split(":", 1)[1]}"', f'(symbol "{l}"', 1) for l in sorted(used)]
open(PROJ+".kicad_sch", "w").write(f'(kicad_sch\n\t(version 20250114)\n\t(generator "make_sch")\n\t(generator_version "9.0")\n\t(uuid "{ROOT}")\n\t(paper "User" 612 346)\n'
  '\t(title_block (title "Nixie clock processor board, ESP32-S3") (date "2026-12-27") (rev "A") (comment 1 "Replaces Nixie Controller Rev B (Photon 2)"))\n'
  '\t(lib_symbols\n' + "\n".join(L) + "\n\t)\n" + "\n".join(o) + '\n\t(sheet_instances (path "/" (page "1")))\n)\n')
for k, d in (("sym", "kicad_sym"), ("fp", "pretty")):
    open(f"{k}-lib-table", "w").write(f"({k}_lib_table\n  (version 7)\n" + "".join(f'  (lib (name "{a}")(type "KiCad")(uri "${{KIPRJMOD}}/lib/{a}.{d}")(options "")(descr ""))\n' for a in ("jlc", "ct")) + ")\n")
