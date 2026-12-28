"""Compare the schematic's real connections with this list, written from the design, not from make_sch.py."""
import re, sys, subprocess
WANT = """
+5V_NIXIE: J2.5 C1.1 U3.14 C9.1 R18.1 U4.16 C12.1 R23.1 R29.1
VBUS: J1.A4B9 J1.B4A9 D2.A U6.5 C5.1 R35.1
+12V: J6.1 D1.A R36.1 Q3.E
VIN: D1.K D2.K D6.C C2.1 C17.1 U2.2 U2.3
SW: U2.5 L1.1 C16.2
BST: U2.6 C16.1
+3V3: L1.2 U2.1 C3.1 C4.1 U1.2 C6.1 C7.1 R5.1 R6.1 U5.2 C14.1 R33.1 R34.1 R30.1 R31.1 R32.1 J5.2 C15.1
CC1: J1.A5 R3.1
CC2: J1.B5 R4.1
USB_DP: J1.A6 J1.B6 U6.3 U6.4 U1.14
USB_DN: J1.A7 J1.B7 U6.1 U6.6 U1.13
EN: U1.3 R5.2 C8.1 SW1.1 SW1.2 Q2.C
BOOT: U1.27 R6.2 SW2.1 SW2.2
OPTO: U1.4 U3.2 R8.1
STR: U1.5 U3.5 R9.1
DATA: U1.6 U3.9 R10.1
CLK: U1.7 U3.12 R11.1
OPTO_BUF: U3.3 R12.1
STR_BUF: U3.6 R13.1
DATA_BUF: U3.8 R14.1
CLK_BUF: U3.11 R15.1
OPTO_OUT: R12.2 R16.1 J2.1
STR_OUT: R13.2 J2.2
DATA_OUT: R14.2 J2.3
CLK_OUT: R15.2 J2.4
HEARTBEAT: U1.23 Q1.G R17.1
HB_5V: Q1.D R18.2 C10.1
HB_EDGE: C10.2 D3.K R19.1 R20.1
WD_CLEAR: R20.2 U4.12
OSC_IN: U4.11 R21.1 D4.K
OSC_R: U4.10 R22.1
OSC_C: U4.9 C11.1
OSC_NODE: R21.2 R22.2 C11.2
WD_TRIP: U4.3 D4.A R23.2 R24.1 U3.1 C13.1 R27.1 U7.2
LED2_A: R24.2 LED2.A
RST_EDGE: C13.2 D5.K R25.1
RST_B: R25.2 R26.1 Q2.B
TRIP_SENSE: R27.2 R28.1 U1.31
HV_LED_A: R29.2 U7.1
HV_SHDN: U7.4 J4.1 R36.2 R37.1
HV_ON_B: R37.2 Q3.B
HV_ON_C: Q3.C R39.1
HV_ON: R39.2 R38.1 J4.3
SDA: U5.7 U1.12 R33.2 J5.3
SCL: U5.8 U1.17 R34.2 J5.4
VBAT: U5.6 BT1.1
ENC_A: J3.1 U1.8 R30.2
ENC_B: J3.3 U1.9 R31.2
ENC_BTN: J3.5 U1.10 R32.2
LED_STATUS: U1.24 R7.1
LED1_A: R7.2 LED1.A
TXD0: U1.37 TP1.1
RXD0: U1.36 TP2.1
GND: U7.3 J4.2 R38.2 J2.6 J1.1 J1.2 J1.3 J1.4 J1.A1B12 J1.B1A12 C1.2 C2.2 C3.2 C4.2 C5.2 C6.2 C7.2 C8.2 C9.2 C12.2 C14.2 U2.4 J6.2 C17.2 D6.A R35.2 R3.2 R4.2 U6.2 U1.1 U1.40 U1.41 SW1.3 SW1.4 SW2.3 SW2.4 LED1.K LED2.K U3.4 U3.7 U3.10 U3.13 R8.2 R9.2 R10.2 R11.2 R16.2 Q1.S R17.2 R19.2 D3.A U4.8 D5.A R26.2 Q2.E R28.2 U5.5 BT1.2 J3.2 J3.4 J5.1 J5.5 J5.6 C15.2
"""
def parse(s):
    st = [[]]
    for t in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', s):
        if t == "(": st.append([])
        elif t == ")": x = st.pop(); st[-1].append(x)
        else: st[-1].append(t.strip('"'))
    return st[0][0]
kids = lambda x, k: [i for i in x if isinstance(i, list) and i and i[0] == k]
subprocess.run(["/mnt/kicad10/kicad10", "kicad-cli", "sch", "export", "netlist", "-o", "/tmp/nixie.net", "NixieESP32Ctrl.kicad_sch"], capture_output=True, check=True)
got = {}
for n in kids(kids(parse(open("/tmp/nixie.net").read()), "nets")[0], "net"):
    pins = set()
    for q in kids(n, "node"):
        ref, pin = kids(q, "ref")[0][1], kids(q, "pin")[0][1]; fn = (kids(q, "pinfunction") or [["", ""]])[0][1]
        if re.match(r"(D|LED|Q)\d", ref): pin = re.sub(r"_\d+$", "", fn)   # parts whose pin numbers vary: use the pin's name
        pins.add(f"{ref}.{pin}")
    if len(pins) > 1: got[kids(n, "name")[0][1].lstrip("/")] = pins
want = {l.split(":")[0]: set(l.split(":")[1].split()) for l in WANT.strip().splitlines()}
bad = 0
for k in sorted(set(got) | set(want)):
    a, b = want.get(k, set()), got.get(k, set())
    if a != b: bad += 1; print("DIFF", k, "missing:", sorted(a-b), "extra:", sorted(b-a))
print(f"{len(want)} nets, {sum(map(len, want.values()))} connections checked, {bad} differences"); sys.exit(bool(bad))
