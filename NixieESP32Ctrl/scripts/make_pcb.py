"""Place parts and build the unrouted board, or import the routing.
  kicad10 python3.11 scripts/make_pcb.py place BOARD.kicad_pcb NETLIST OUT.dsn
  kicad10 python3.11 scripts/make_pcb.py finish BOARD.kicad_pcb IN.ses
Positions are mm from the board's top left corner, which is at (70, 75) as on the old controller."""
import sys, re, math, pcbnew as P
mode, BRD = sys.argv[1], sys.argv[2]
import os; PWR_W = float(os.environ.get("PWR_W", "0.5"))   # power track width
OX, OY, W, H = 70, 75, 90, 70
mm = P.FromMM; V = lambda x, y: P.VECTOR2I(mm(x+OX), mm(y+OY)); ANG = lambda a: P.EDA_ANGLE(a, P.DEGREES_T)
F, B, I1, I2 = P.F_Cu, P.B_Cu, P.In1_Cu, P.In2_Cu
PLACE = {
 # connectors: J2 and J3 exactly where they were on the old board
 "J2":(15,34.35,270), "J3":(15,54.08,270), "J4":(7.5,14,270), "J1":(38,65,0),
 "H1":(4,4,0), "H2":(86,4,0), "H3":(4,66,0), "H4":(86,66,0),
 # processor
 "U1":(62,16.5,0), "C7":(49.8,8.9,180), "C6":(45.6,8.9,180), "C8":(49.8,11,180), "R5":(45.6,11.2,0), "R6":(75,25.5,180),
 "SW1":(82,28,0), "SW2":(82,36,0), "TP1":(75,12,0), "TP2":(75,15.5,0), "R7":(77,20,0), "LED1":(82.5,20,180),
 # buffer to the nixie board
 "U3":(34,34.5,270), "C9":(38,27.8,0), "R16":(22,26.6,0), "R12":(22,28.8,180), "R13":(22,31,180), "R14":(22,33.2,180), "R15":(22,35.4,180),
 "R8":(43,30,0), "R9":(43,32.5,0), "R10":(43,35,0), "R11":(43,37.5,0),
 # power
 "J6":(24,65.7,0), "D1":(25.6,59.7,180), "C1":(22.5,43.2,0), "D2":(25.5,53,270), "D6":(29.7,54.8,270), "C17":(33.8,51.4,0), "C2":(33,49.2,0), "U2":(33,46.6,270),
 "C16":(33.7,43.9,0), "L1":(38.2,46,180), "C3":(43.8,44.8,0), "C4":(43.8,47.4,0), "R35":(30.9,61.6,0),
 # USB
 "U6":(38,55.8,0), "C5":(33.3,55.8,90), "R3":(32.6,59.6,180), "R4":(43,59.6,0),
 # knob
 "R30":(20,49,180), "R31":(20,54.08,180), "R32":(20,59.16,180),
 # real-time clock
 "U5":(62,37,90), "C14":(68,38.6,90), "R33":(56,35.2,0), "R34":(56,37.6,0), "BT1":(64,59,0),
 # sensor connector, facing out of the right edge
 "J5":(86.7,46,90), "C15":(80.5,46,90),
 # watchdog
 "U4":(28,11.6,0), "C12":(20.6,8.6,180), "D4":(25.4,4.6,180), "R21":(31,3.4,0), "R22":(33.4,5.6,0), "C11":(36.4,8.8,0),
 "Q1":(40.5,22.3,180), "R17":(44.6,24.2,180), "R18":(37,19.2,0), "C10":(36,21.8,180), "D3":(31.5,23.5,180), "R19":(32,21.4,0), "R20":(32,19.2,180), "R23":(26,18.4,90), "R24":(20.5,18.8,90), "LED2":(20.5,22.6,90),
 # trip outputs
 "C13":(37.5,13.4,0), "D5":(37.8,16,0), "R25":(41.8,13.4,0), "Q2":(46.2,14.6,180), "R26":(42.2,15.8,0), "R27":(44.4,19,0), "R28":(48.4,19,0),
 "U7":(14.6,14,180), "R36":(10.8,10,0), "Q3":(10.4,5.6,0), "R37":(10.4,2,0), "R38":(15.6,2,0), "R39":(15.6,5.4,0), "R29":(17,10.3,0),
}
def netlist(p):
    st = [[]]
    for t in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', open(p).read()):
        if t == "(": st.append([])
        elif t == ")": x = st.pop(); st[-1].append(x)
        else: st[-1].append(t.strip('"'))
    return st[0][0]
kids = lambda x, k: [i for i in x if isinstance(i, list) and i and i[0] == k]
one = lambda x, k: (kids(x, k) or [["", ""]])[0][1]

def rule_area(bd, name, x0, y0, x1, y1, pour_only=False):
    z = P.ZONE(bd); z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = P.LSET(); [ls.AddLayer(l) for l in (F, I1, I2, B)]; z.SetLayerSet(ls)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(not pour_only); z.SetDoNotAllowVias(not pour_only); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline(); [o.Append(V(*p)) for p in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]; bd.Add(z)
def zone(bd, net, layer, pts, pr=0, solid=False):
    z = P.ZONE(bd); z.SetLayer(layer); z.SetNet(bd.FindNet(net)); o = z.Outline(); o.NewOutline(); [o.Append(V(*p)) for p in pts]
    z.SetAssignedPriority(pr); z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2)); z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.35))
    z.SetPadConnection(P.ZONE_CONNECTION_FULL if solid else P.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS); bd.Add(z)
def via(bd, net, x, y, d=0.6, h=0.3):
    v = P.PCB_VIA(bd); v.SetPosition(V(x, y)); v.SetDrill(mm(h)); v.SetWidth(mm(d)); v.SetNet(bd.FindNet(net)); bd.Add(v)
FULL = [(.5,.5),(W-.5,.5),(W-.5,H-.5),(.5,H-.5)]

if mode == "place":
    nl = netlist(sys.argv[3]); bd = P.NewBoard(BRD); bd.SetCopperLayerCount(4)
    ds = bd.GetDesignSettings(); ds.SetBoardThickness(mm(1.6)); ds.m_MinClearance = mm(0.15); ds.m_TrackMinWidth = mm(0.15); ds.m_ViasMinSize = mm(0.5); ds.m_MinThroughDrill = mm(0.3); ds.m_CopperEdgeClearance = mm(0.3)
    ns = ds.m_NetSettings; nc = ns.GetDefaultNetclass(); nc.SetClearance(mm(0.18)); nc.SetTrackWidth(mm(0.25)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))
    pw = P.NETCLASS("Power"); pw.SetClearance(mm(0.18)); pw.SetTrackWidth(mm(PWR_W)); pw.SetViaDiameter(mm(0.6)); pw.SetViaDrill(mm(0.3)); ns.SetNetclass("Power", pw)
    for n in ("+12V", "VIN", "+5V_NIXIE", "VBUS", "/SW"): ns.SetNetclassPatternAssignment(n, "Power")
    bd.SetLayerType(I1, P.LT_POWER); bd.SetLayerType(I2, P.LT_POWER)
    pin = {}
    for n in kids(kids(nl, "nets")[0], "net"):
        nm = one(n, "name"); bd.Add(P.NETINFO_ITEM(bd, nm))
        for q in kids(n, "node"): pin[(one(q, "ref"), one(q, "pin"))] = nm
    comps = kids(kids(nl, "components")[0], "comp"); assert {one(c, "ref") for c in comps} == set(PLACE), {one(c, "ref") for c in comps} ^ set(PLACE)
    for c in comps:
        ref = one(c, "ref"); lib, name = one(c, "footprint").split(":", 1); fp = P.FootprintLoad(f"lib/{lib}.pretty", name); assert fp, name
        fp.SetFPID(P.LIB_ID(lib, name)); fp.SetReference(ref); fp.SetValue(one(c, "value")); fp.SetPath(P.KIID_PATH("/" + one(c, "tstamps"))); bd.Add(fp)
        lc = next((q[-1] for q in kids((kids(c, "fields") or [[]])[0], "field") if one(q, "name") == "LCSC"), "")
        if isinstance(lc, str) and lc: fp.SetField("LCSC", lc)
        for q in fp.GetFields():
            if q.GetName() not in ("Reference",): q.SetVisible(False)
        x, y, r = PLACE[ref]; fp.SetPosition(V(x, y)); fp.SetOrientation(ANG(r))
        for p in fp.Pads():
            n = pin.get((ref, p.GetNumber()))
            if n: p.SetNet(bd.FindNet(n))
        if ref[0] == "H" or ref[:2] == "TP": fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
        fp.Reference().SetTextSize(P.VECTOR2I(mm(.8), mm(.8))); fp.Reference().SetTextThickness(mm(.13)); fp.Reference().SetLayer(P.F_SilkS)
        if ref[0] == "H": fp.Reference().SetVisible(False)
    c = P.PCB_SHAPE(bd); c.SetShape(P.SHAPE_T_RECT); c.SetStart(V(0, 0)); c.SetEnd(V(W, H)); c.SetLayer(P.Edge_Cuts); c.SetWidth(mm(.1)); bd.Add(c)
    rule_area(bd, "ANTENNA", 46, 0, 78, 6.6)
    zone(bd, "GND", I1, FULL); zone(bd, "+3V3", I2, FULL)
    # buck converter copper, kept short and wide
    zone(bd, "/SW", F, [(33.8,46.3),(34.95,46.3),(34.95,44.4),(34.0,44.4),(34.0,43.4),(35.2,43.4),(35.2,44.9),(36.9,44.9),(36.9,47.1),(35.2,47.1),(35.2,46.9),(33.8,46.9)], 5, True)
    zone(bd, "+3V3", F, [(39.3,43.8),(43.6,43.8),(43.6,48.4),(39.3,48.4)], 5, True)
    for y in (44.3, 47.9): [via(bd, "+3V3", x, y) for x in (40.2, 41.2)]
    # ground vias under the processor
    for x in (-2.2, -.8): [via(bd, "GND", 62+x, 16.5+y, .5) for y in (-1.87, -.47)]
    # a short track and via from each surface pad to the ground or 3.3 V layer
    M = P.ToMM; bx = lambda b: (M(b.GetLeft())-OX, M(b.GetTop())-OY, M(b.GetRight())-OX, M(b.GetBottom())-OY)
    pads = [(p, bx(p.GetBoundingBox())) for f in bd.GetFootprints() for p in f.Pads()]
    vias = [(M(t.GetPosition().x)-OX, M(t.GetPosition().y)-OY) for t in bd.GetTracks()]; runs = []
    # the 12 V / USB feed from both diodes to the converter, laid by hand so it stays wide and short
    for a, b in (((27.8,59.7),(27.6,57.6)), ((27.6,57.6),(27.6,52.6)), ((27.6,52.6),(29.7,52.6)), ((27.6,52.6),(25.5,50.8))):
        t = P.PCB_TRACK(bd); t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(1)); t.SetLayer(F); t.SetNet(bd.FindNet("VIN")); bd.Add(t)
        runs += [(a[0]+(b[0]-a[0])*k/10+d, a[1]+(b[1]-a[1])*k/10) for k in range(11) for d in (-.3, 0, .3)]
    gap = lambda q, r: math.hypot(max(r[0]-q[0], 0, q[0]-r[2]), max(r[1]-q[1], 0, q[1]-r[3])); miss = []
    for p, r in pads:
        net = p.GetNetname(); ref = p.GetParentFootprint().GetReference()
        if net not in ("GND", "+3V3") or p.GetAttribute() != P.PAD_ATTRIB_SMD or (ref == "U1" and p.GetNumber() == "41"): continue
        c = ((r[0]+r[2])/2, (r[1]+r[3])/2); best = None; fc = p.GetParentFootprint().GetPosition(); fc = (M(fc.x)-OX, M(fc.y)-OY)
        near = [(o, b) for o, b in pads if gap(c, b) < 6]   # nothing further away can matter
        for i in range(-30, 31):
            for j in range(-30, 31):
                q = (c[0]+i*.1, c[1]+j*.1); g = gap(q, r)
                if g < .4 or g > 2 or not (.9 < q[0] < W-.9 and .9 < q[1] < H-.9) or (45.6 < q[0] < 78.4 and q[1] < 7.1): continue
                if any(gap(q, b) < (.52 if o.GetNetname() != net else .35) for o, b in near) or any(math.hypot(q[0]-x, q[1]-y) < .85 for x, y in vias) or any(math.hypot(q[0]-x, q[1]-y) < .75 for x, y in runs): continue
                line_ = [(c[0]+(q[0]-c[0])*k/20, c[1]+(q[1]-c[1])*k/20) for k in range(21)]
                if any(gap(z, b) < .4 for z in line_ for o, b in near if o.GetNetname() != net): continue
                d = g + (.25 if i and j else 0) + .02*math.hypot(q[0]-fc[0], q[1]-fc[1]) * (-1 if ref[0] in "RCDQ" else 1)
                if best is None or d < best[0]: best = (d, q, line_)
        if not best: miss.append(f"{ref}.{p.GetNumber()}"); continue
        via(bd, net, *best[1]); vias.append(best[1]); runs += best[2]
        t = P.PCB_TRACK(bd); t.SetStart(V(*c)); t.SetEnd(V(*best[1])); t.SetWidth(mm(.3)); t.SetLayer(F); t.SetNet(bd.FindNet(net)); bd.Add(t)
    print("pads without room for their own via:", miss)
    P.SaveBoard(BRD, bd); assert P.ExportSpecctraDSN(bd, sys.argv[4]); print("placed", len(comps), "parts")
else:
    bd = P.LoadBoard(BRD); assert P.ImportSpecctraSES(bd, sys.argv[3])
    bd.GetDesignSettings().m_NetSettings.GetNetClassByName('Power').SetClearance(mm(.18))
    zone(bd, "GND", F, FULL); zone(bd, "GND", B, FULL)
    toM = P.ToMM; hit = []
    def box(b, g=0): return (toM(b.GetLeft())-OX-g, toM(b.GetTop())-OY-g, toM(b.GetRight())-OX+g, toM(b.GetBottom())-OY+g)
    # ground stitching where there is room on every layer
    cu = [(box(p.GetBoundingBox(), .3), p.GetNetname()) for f in bd.GetFootprints() for p in f.Pads()]
    segs = [((toM(s.GetStart().x)-OX, toM(s.GetStart().y)-OY), (toM(s.GetEnd().x)-OX, toM(s.GetEnd().y)-OY), toM(s.GetWidth(F) if isinstance(s, P.PCB_VIA) else s.GetWidth())/2) for s in bd.GetTracks()]
    def far(p, a, b):
        dx, dy = b[0]-a[0], b[1]-a[1]; l = dx*dx+dy*dy; t = 0 if l == 0 else max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l)); return math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)
    n = 0
    for i in range(1, 13):
        for j in range(1, 10):
            for ddx, ddy in ((0,0),(1,0),(0,1),(-1,0),(0,-1),(1.5,1.5),(-1.5,-1.5)):
                p = (i*7-.5+ddx, j*7+ddy)
                if not (1.5 < p[0] < W-1.5 and 1.5 < p[1] < H-1.5) or (45 < p[0] < 79 and p[1] < 7.6) or (p[0] < 14 and 18.6 < p[1] < 26.4) or any(math.hypot(p[0]-x, p[1]-y) < 4.2 for x in (4,86) for y in (4,66)): continue
                if any(b[0]-.3 < p[0] < b[2]+.3 and b[1]-.3 < p[1] < b[3]+.3 for b, _ in cu) or any(far(p, a, b) < r+.6 for a, b, r in segs): continue
                via(bd, "GND", *p); n += 1; break
    # part labels: nearest free spot beside each part
    busy = [box(p.GetBoundingBox(), .12) for f in bd.GetFootprints() for p in f.Pads()]
    for f in bd.GetFootprints():
        for g in f.GraphicalItems():
            if g.GetLayer() == P.F_SilkS and isinstance(g, P.PCB_SHAPE): busy.append(box(g.GetBoundingBox(), .1))
    over = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    def text(s, x, y, size=1.0, rot=0, layer=P.F_SilkS):
        e = P.PCB_TEXT(bd); e.SetText(s); e.SetPosition(V(x, y)); e.SetLayer(layer); e.SetTextSize(P.VECTOR2I(mm(size), mm(size))); e.SetTextThickness(mm(size*.15)); e.SetTextAngle(ANG(rot)); bd.Add(e); busy.append(box(e.GetBoundingBox(), .1)) if layer == P.F_SilkS else e.SetMirrored(True)
    for i, s in enumerate(("OptoEn", "FFStr", "Data", "FFClk", "+5V", "GND")): text(s, 9.8, 28+i*2.54, .9)
    for i, s in enumerate(("A", "GND", "B", "GND", "Btn")): text(s, 11, 49+i*2.54, .9)
    text("MAIN BOARD", 5, 34.35, 1, 90); text("KNOB", 7.6, 54.08, 1, 90); text("6100", 4, 11.46, .9); text("GND", 4, 14, .9); text("6300", 4, 16.54, .9)
    for i, s in enumerate(("HV SUPPLY SHDN:", "6100 = NCH6100HV", "6300 = NCH6300HV", "USE ONE, NOT BOTH")): text(s, 7.6, 19.6+i*1.45, .8); text("LOW VOLTAGE ONLY", 7.6, 25.4, .8)
    text("12V IN", 14.2, 65.7, 1); text("+", 28.9, 65.7, 1.3); text("-", 19.2, 65.7, 1.3)
    text("RESET", 82, 24.4, .9); text("BOOT", 82, 32.4, .9); text("USB", 45.6, 67.5, .9); text("TRIPPED", 20.5, 25, .8)
    text("NIXIE ESP32-S3 REV A", 58, 45.6, 1.2)
    text("CR2032", 64, 59, 1.2)
    text("SENSOR", 84.5, 41.4, .9); text("STEMMA QT 3.3V", 81.8, 50.6, .8)
    text("+", 45.8, 55.6, 1.5); text("-", 82.2, 55.6, 1.5)
    crt = {f.GetReference(): box(f.GetCourtyard(P.F_CrtYd).BBox()) for f in bd.GetFootprints()}
    bad = []
    for f in sorted(bd.GetFootprints(), key=lambda f: (f.GetReference()[0] in "UJBSL", f.GetReference())):
        r = f.GetReference(); t = f.Reference()
        if r[0] == "H": continue
        c = crt[r]; cx, cy = (c[0]+c[2])/2, (c[1]+c[3])/2; best = None
        for a in (0, 90):
            t.SetTextAngle(ANG(a)); t.SetKeepUpright(True); bb = box(t.GetBoundingBox()); w, h = bb[2]-bb[0], bb[3]-bb[1]
            for sx in range(-12, 13):
                for sy in range(-12, 13):
                    x, y = cx+sx*.4*max(1,(c[2]-c[0])/5), cy+sy*.4*max(1,(c[3]-c[1])/5); q = (x-w/2, y-h/2, x+w/2, y+h/2)
                    if q[0] < .4 or q[1] < .4 or q[2] > W-.4 or q[3] > H-.4 or any(over(q, k) for k in busy) or any(over(q, k) for n_, k in crt.items() if n_[0] != "H"): continue
                    gap = max(q[0]-c[2], c[0]-q[2], q[1]-c[3], c[1]-q[3], 0); d = gap*4 + math.hypot(x-cx, y-cy) + (.4 if a else 0)
                    if best is None or d < best[0]: best = (d, x, y, a, q)
        if best: t.SetTextAngle(ANG(best[3])); t.SetPosition(V(best[1], best[2])); busy.append(best[4])
        else: bad.append(r); t.SetVisible(False)
    for p in bd.FindFootprintByReference("J1").Pads():
        if p.GetNumber() in "1234": p.SetLocalZoneConnection(P.ZONE_CONNECTION_FULL)   # solid ground for the USB shell
    P.ZONE_FILLER(bd).Fill(bd.Zones()); P.SaveBoard(BRD, bd); print("stitching vias", n, "| labels with no room:", bad)
