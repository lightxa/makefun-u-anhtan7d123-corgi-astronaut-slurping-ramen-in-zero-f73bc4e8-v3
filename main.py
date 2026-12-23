#!/usr/bin/env python3
"""Original programmatic picture: corgi astronaut slurping ramen in zero gravity.
Pure Python stdlib. Draws at 2x supersampling, downsamples to 1024x1024 PNG.
"""
import math, os, struct, zlib, random

SS = 2
W = H = 1024
IW = W * SS
IH = H * SS
buf = bytearray(IW * IH * 3)
clip = None  # (cx, cy, r) in final coords

def S(v): return v * SS

def blend(x, y, color, a=1.0):
    if x < 0 or y < 0 or x >= IW or y >= IH:
        return
    if clip is not None:
        cx, cy, r = clip
        dx = x / SS - cx; dy = y / SS - cy
        if dx * dx + dy * dy > r * r:
            return
    i = (y * IW + x) * 3
    if a >= 0.999:
        buf[i], buf[i+1], buf[i+2] = color[0], color[1], color[2]
    else:
        ia = 1.0 - a
        buf[i]   = int(buf[i] * ia + color[0] * a)
        buf[i+1] = int(buf[i+1] * ia + color[1] * a)
        buf[i+2] = int(buf[i+2] * ia + color[2] * a)

def ellipse(cx, cy, rx, ry, color, rot=0.0, a=1.0):
    R = max(rx, ry) + 2
    x0, x1 = int(S(cx-R)), int(S(cx+R))
    y0, y1 = int(S(cy-R)), int(S(cy+R))
    c, s = math.cos(rot), math.sin(rot)
    irx, iry = 1.0/rx, 1.0/ry
    for y in range(y0, y1+1):
        fy = y/SS - cy
        for x in range(x0, x1+1):
            fx = x/SS - cx
            u = (fx*c + fy*s) * irx
            v = (-fx*s + fy*c) * iry
            if u*u + v*v <= 1.0:
                blend(x, y, color, a)

def circle(cx, cy, r, color, a=1.0):
    ellipse(cx, cy, r, r, color, 0.0, a)

def ring(cx, cy, r, width, color, a=1.0, a0=None, a1=None):
    R = r + width
    x0, x1 = int(S(cx-R)), int(S(cx+R))
    y0, y1 = int(S(cy-R)), int(S(cy+R))
    ri, ro = r - width/2, r + width/2
    for y in range(y0, y1+1):
        fy = y/SS - cy
        for x in range(x0, x1+1):
            fx = x/SS - cx
            d2 = fx*fx + fy*fy
            if ri*ri <= d2 <= ro*ro:
                if a0 is not None:
                    ang = math.atan2(fy, fx)
                    if not (a0 <= ang <= a1):
                        continue
                blend(x, y, color, a)

def capsule(x1, y1, x2, y2, width, color, a=1.0):
    r = width/2 + 2
    x0, x1b = int(S(min(x1,x2)-r)), int(S(max(x1,x2)+r))
    y0, y1b = int(S(min(y1,y2)-r)), int(S(max(y1,y2)+r))
    dx, dy = x2-x1, y2-y1
    L2 = dx*dx + dy*dy or 1.0
    rr = (width/2)**2
    for y in range(y0, y1b+1):
        fy = y/SS
        for x in range(x0, x1b+1):
            fx = x/SS
            t = max(0.0, min(1.0, ((fx-x1)*dx + (fy-y1)*dy)/L2))
            px, py = x1+t*dx-fx, y1+t*dy-fy
            if px*px + py*py <= rr:
                blend(x, y, color, a)

def poly(points, color, a=1.0):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    x0, x1 = int(S(min(xs))), int(S(max(xs)))
    y0, y1 = int(S(min(ys))), int(S(max(ys)))
    n = len(points)
    for y in range(y0, y1+1):
        fy = y/SS
        for x in range(x0, x1+1):
            fx = x/SS
            inside = False
            j = n-1
            for i in range(n):
                xi, yi = points[i]; xj, yj = points[j]
                if (yi > fy) != (yj > fy) and fx < (xj-xi)*(fy-yi)/(yj-yi)+xi:
                    inside = not inside
                j = i
            if inside:
                blend(x, y, color, a)

def curve(points, width, color, a=1.0):
    for i in range(len(points)-1):
        capsule(points[i][0], points[i][1], points[i+1][0], points[i+1][1], width, color, a)

def bez(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n+1):
        t = i/n; u = 1-t
        x = u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0]
        y = u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]
        pts.append((x, y))
    return pts

def rrect(cx, cy, w, h, r, color, rot=0.0, a=1.0):
    # rounded rect via 4 corner circles + cross rects (rot ignored for small panels: use ellipse approx if rot)
    if rot:
        ellipse(cx, cy, w/2, h/2, color, rot, a); return
    poly([(cx-w/2+r, cy-h/2),(cx+w/2-r, cy-h/2),(cx+w/2-r, cy+h/2),(cx-w/2+r, cy+h/2)], color, a)
    poly([(cx-w/2, cy-h/2+r),(cx+w/2, cy-h/2+r),(cx+w/2, cy+h/2-r),(cx-w/2, cy+h/2-r)], color, a)
    for sx in (-1,1):
        for sy in (-1,1):
            circle(cx+sx*(w/2-r), cy+sy*(h/2-r), r, color, a)

def sparkle(cx, cy, r, color, a=1.0):
    poly([(cx,cy-r),(cx+r*0.22,cy-r*0.22),(cx+r,cy),(cx+r*0.22,cy+r*0.22),
          (cx,cy+r),(cx-r*0.22,cy+r*0.22),(cx-r,cy),(cx-r*0.22,cy-r*0.22)], color, a)

# palette
NAVY=(16,26,58); TEAL=(18,74,86); TEALD=(10,46,60); WALL=(24,96,110)
METAL=(148,178,196); METALD=(84,116,140); METALL=(206,228,240)
ORANGE=(238,144,52); ORANGED=(196,102,30); CREAM=(255,243,220); WHITE=(250,250,246)
SUIT=(238,242,246); SUITSH=(196,210,224); RED=(222,62,58); REDD=(168,36,40)
BLUE=(52,130,220); EARTH=(38,116,210); EARTHD=(22,74,160); GREEN=(72,190,110)
YELLOW=(255,206,84); NOODLE=(255,214,110); NOODLED=(232,168,62); PINK=(255,150,150)
BROWN=(92,52,30); DARK=(38,30,34); GOLD=(255,184,64)

random.seed(7)

# ---- cabin wall gradient ----
for y in range(IH):
    t = y/IH
    col = (int(14+10*t), int(52+34*(1-t)), int(78+30*(1-t)))
    row = bytes(col) * IW
    buf[y*IW*3:(y+1)*IW*3] = row
# wall panel seams + rivets
for x in (86, 938):
    capsule(x, 0, x, 1024, 5, TEALD, 0.55)
for y in (92, 932):
    capsule(0, y, 1024, y, 5, TEALD, 0.45)
for x in range(60, 1000, 118):
    for y in (46, 978):
        circle(x, y, 7, METALD); circle(x-2, y-2, 2.5, METALL)
# small wall lights / stickers
rrect(120, 210, 86, 54, 12, TEALD)
circle(100, 210, 12, GOLD); circle(132, 210, 12, RED); circle(164, 210, 12, GREEN)
sparkle(905, 150, 20, GOLD, 0.9); sparkle(120, 820, 16, PINK, 0.8)

# ---- big porthole window ----
WX, WY, WR = 575, 415, 352
circle(WX+10, WY+16, WR+34, (6,30,44), 0.55)          # shadow
circle(WX, WY, WR+30, METALD)
circle(WX, WY, WR+16, METAL)
circle(WX, WY, WR+4, METALL)
# space inside
circle(WX, WY, WR, (8,14,44))
global_clip = (WX, WY, WR)
clip = global_clip
# nebula blobs
ellipse(430, 230, 210, 90, (52,44,120), -0.4, 0.55)
ellipse(760, 250, 180, 80, (24,90,130), 0.3, 0.5)
ellipse(640, 560, 260, 110, (36,40,110), -0.2, 0.45)
# stars
for _ in range(170):
    ang = random.uniform(0, 6.283); rr = WR * math.sqrt(random.random()) * 0.98
    x, y = WX+rr*math.cos(ang), WY+rr*math.sin(ang)
    r = random.choice([1.6,2.2,2.8,3.6])
    circle(x, y, r, (255,255,240), random.uniform(0.5,1.0))
for (x,y,r) in [(360,180,13),(820,190,16),(860,470,12),(330,560,11)]:
    sparkle(x, y, r, (255,244,190), 0.95)
# moon small
circle(812, 268, 34, (232,236,240)); circle(800, 258, 8, (196,204,214)); circle(824, 282, 6, (196,204,214))
# Earth: big limb lower right
EX, EY, ER = 800, 640, 285
circle(EX, EY, ER, EARTHD)
circle(EX-18, EY-22, ER-14, EARTH)
ellipse(EX-60, EY-150, 130, 66, GREEN, -0.5)
ellipse(EX+70, EY-110, 105, 58, (96,205,120), 0.4)
ellipse(EX-150, EY-40, 95, 52, GREEN, 0.3)
ellipse(EX+90, EY+30, 105, 58, (60,175,105), -0.3)
ellipse(862, 512, 74, 42, GREEN, -0.4)
for (x,y,w) in [(660,478,130),(820,448,140),(872,586,110),(720,622,150),(840,700,130)]:
    ellipse(x, y, w/2, 17, WHITE, -0.06, 0.8)
    ellipse(x-w/4, y-12, w/4, 14, WHITE, 0, 0.7)
    ellipse(x+w/5, y+12, w/3.4, 12, WHITE, 0, 0.55)
ring(EX, EY, ER-4, 10, (150,220,255), 0.8, a0=math.radians(150), a1=math.radians(330))
clip = None
# window frame bolts + highlight
for i in range(14):
    ang = i/14*6.283
    x, y = WX+(WR+16)*math.cos(ang), WY+(WR+16)*math.sin(ang)
    circle(x, y, 11, METALD); circle(x-3, y-3, 4, METALL)
ring(WX, WY, WR+2, 7, WHITE, 0.35, a0=math.radians(180), a1=math.radians(300))

# warm glow behind corgi
ellipse(450, 520, 360, 360, (255,190,110), 0, 0.13)

# ---- backpack + hose ----
rrect(238, 600, 130, 230, 34, SUITSH)
rrect(238, 600, 104, 200, 26, SUIT)
circle(238, 535, 20, RED); circle(238, 600, 20, BLUE); rrect(238, 675, 62, 34, 8, METALD)
curve(bez((300,520),(180,430),(300,300),(392,300)), 26, METALD)
curve(bez((300,520),(180,430),(300,300),(392,300)), 16, METAL)

# ---- tail + legs (behind body) ----
ellipse(255, 760, 62, 42, ORANGE, 0.7)
ellipse(238, 748, 34, 24, CREAM, 0.7)
# stubby legs kicking in zero-g, boots
capsule(420, 760, 350, 860, 86, SUIT)
capsule(420, 760, 350, 860, 86, SUITSH, 0.0)
ellipse(338, 882, 66, 44, RED, 0.5); ellipse(318, 866, 40, 24, (255,120,110), 0.5)
capsule(560, 770, 620, 872, 86, SUIT)
ellipse(640, 892, 68, 44, RED, -0.4); ellipse(622, 876, 40, 24, (255,120,110), -0.4)
capsule(330, 812, 402, 858, 16, REDD); capsule(572, 858, 646, 820, 16, REDD)

# ---- body suit, tilted ----
ellipse(478, 648, 238, 190, SUITSH, -0.28)
ellipse(466, 632, 232, 184, SUIT, -0.28)
ellipse(500, 690, 150, 118, WHITE, -0.28)          # belly
ellipse(392, 540, 120, 60, WHITE, -0.5, 0.7)       # shoulder light
# belt + chest panel
curve(bez((300,712),(430,790),(590,760),(668,668)), 34, RED)
rrect(455, 612, 132, 96, 18, TEALD)
rrect(455, 612, 118, 82, 14, (16,64,84))
circle(420, 592, 15, RED); circle(458, 592, 15, GOLD); circle(496, 592, 15, GREEN)
rrect(455, 634, 84, 22, 8, (120,230,255))
# heart patch
circle(318, 634, 18, PINK); circle(348, 634, 18, PINK)
poly([(302,644),(364,644),(333,688)], PINK)
# collar
ellipse(452, 500, 150, 58, METALD, -0.15)
ellipse(452, 492, 150, 54, METAL, -0.15)

# ---- left arm waving ----
capsule(330, 590, 218, 500, 78, SUIT)
circle(205, 486, 46, ORANGE)
for (dx,dy) in [(-30,-34),(-4,-44),(24,-34)]:
    capsule(205, 486, 205+dx, 486+dy, 26, ORANGE)
ellipse(205, 496, 24, 18, PINK)

# ---- head inside helmet ----
HX, HY = 448, 352
# ears
poly([(330,300),(300,150),(420,215)], ORANGED)
poly([(345,278),(330,185),(405,228)], PINK)
poly([(560,290),(620,150),(500,205)], ORANGED)
poly([(548,272),(588,188),(512,222)], PINK)
# head
ellipse(HX, HY, 168, 148, ORANGE, -0.06)
ellipse(HX-70, HY+58, 92, 76, ORANGE, 0.3)
ellipse(HX+78, HY+52, 88, 72, ORANGE, -0.3)
# white blaze + muzzle
ellipse(HX+6, HY-58, 52, 96, CREAM, 0.05)
ellipse(HX+18, HY+72, 104, 72, CREAM, -0.05)
ellipse(HX-96, HY+30, 46, 58, CREAM, 0.4, 0.85)
ellipse(HX+118, HY+22, 44, 56, CREAM, -0.4, 0.85)
# blush
ellipse(HX-104, HY+52, 34, 20, PINK, 0.2, 0.75)
ellipse(HX+128, HY+44, 34, 20, PINK, -0.2, 0.75)
# eyes looking down-right at noodles, happy
for ex in (HX-66, HX+82):
    ellipse(ex, HY-6, 27, 34, DARK)
    circle(ex+9, HY-18, 10, WHITE)
    circle(ex-7, HY+10, 5, WHITE, 0.9)
    curve(bez((ex-30,HY-44),(ex-6,HY-62),(ex+22,HY-58),(ex+34,HY-40)), 9, ORANGED)
# nose + slurping mouth
ellipse(HX+22, HY+52, 34, 24, DARK)
ellipse(HX+12, HY+44, 12, 7, WHITE, -0.4, 0.8)
ellipse(HX+30, HY+104, 40, 30, (120,44,44))          # open mouth
ellipse(HX+34, HY+118, 28, 16, (255,120,140))        # tongue
poly([(HX+2,HY+84),(HX+26,HY+84),(HX+14,HY+102)], WHITE)  # tooth
# freckles
for (x,y) in [(HX-52,HY+78),(HX-30,HY+90),(HX+92,HY+80),(HX+108,HY+66)]:
    circle(x, y, 4.5, ORANGED, 0.8)

# helmet glass + ring
circle(HX, HY-6, 216, (170,225,255), 0.14)
ring(HX, HY-6, 216, 26, METAL)
ring(HX, HY-6, 216, 26, METALL, 0.55, a0=math.radians(170), a1=math.radians(300))
ring(HX, HY-6, 202, 5, WHITE, 0.5, a0=math.radians(185), a1=math.radians(275))
ellipse(HX-118, HY-118, 78, 30, WHITE, -0.7, 0.38)   # glass shine
ellipse(HX+132, HY+118, 52, 18, WHITE, -0.7, 0.20)
circle(HX-216, HY-6, 20, RED); circle(HX+216, HY-6, 20, RED)  # side lamps
circle(HX-222, HY-14, 7, (255,170,160)); circle(HX+210, HY-14, 7, (255,170,160))

# ---- ramen cup (front, lower right of chin) ----
CX, CY = 668, 672
ellipse(CX+8, CY+118, 150, 34, (6,30,44), 0.35)      # soft shadow
poly([(CX-138,CY-58),(CX+138,CY-58),(CX+104,CY+118),(CX-104,CY+118)], RED)
poly([(CX-138,CY-58),(CX-40,CY-58),(CX-52,CY+118),(CX-104,CY+118)], (238,96,84))
poly([(CX-122,CY+18),(CX+122,CY+18),(CX+112,CY+66),(CX-112,CY+66)], CREAM)
# cup emblem: little planet
circle(CX, CY+42, 24, BLUE); ellipse(CX, CY+42, 40, 12, GOLD, -0.25)
circle(CX-8, CY+34, 7, GREEN)
# broth + noodle surface
ellipse(CX, CY-58, 142, 46, (255,170,80))
ellipse(CX, CY-62, 130, 40, (255,196,110))
for i in range(9):
    yy = CY-84+i*7
    pts = [(CX-108+216*t/24, yy+7*math.sin(t*1.7+i)) for t in range(25)]
    curve(pts, 7, NOODLE if i%2 else NOODLED)
ellipse(CX, CY-58, 142, 46, (0,0,0), 0, 0.0)
ring(CX, CY-58, 140, 8, CREAM, 0.0)
# toppings on surface
circle(CX-72, CY-72, 26, WHITE); circle(CX-72, CY-72, 13, GOLD)      # egg
circle(CX+66, CY-80, 22, WHITE); ring(CX+66, CY-80, 11, 7, PINK)     # narutomaki
for (x,y) in [(CX+10,CY-88),(CX+34,CY-66),(CX-24,CY-52)]:
    ring(x, y, 9, 6, GREEN)

# ---- right arm + paw holding chopsticks ----
capsule(618, 578, 762, 498, 66, SUIT)
capsule(618, 578, 762, 498, 66, SUITSH, 0.0)
circle(782, 490, 46, ORANGE)
ellipse(782, 502, 25, 18, PINK)
for (dx,dy) in [(-32,-26),(-8,-42),(20,-38)]:
    capsule(782, 490, 782+dx, 490+dy, 23, ORANGE)
# chopsticks from paw down into cup / up to lifted noodles
capsule(806, 438, 676, 612, 13, BROWN)
capsule(838, 462, 706, 618, 13, (122,74,40))
circle(806, 438, 8, GOLD); circle(838, 462, 8, GOLD)

# ---- zero-g noodles: lifted bundle + strand to mouth + floating loops ----
# lifted bundle between chopstick tips and cup
for k in range(7):
    off = (k-3)*13
    pts = bez((688+off, 606), (660+off*1.6, 540), (716+off*1.4, 500), (700+off, 462), 36)
    curve(pts, 9, NOODLED)
    curve([(x-2,y-2) for x,y in pts], 5, NOODLE)
# one heroic strand from bundle to mouth
strand = bez((682, 520), (640, 430), (560, 470), (486, 452), 44)
curve(strand, 11, NOODLED)
curve([(x-2,y-3) for x,y in strand], 6, NOODLE)
# floating noodle loops escaping
for (cx, cy, r, ph) in [(852,352,42,0),(888,486,32,2),(168,300,34,4),(868,648,28,1)]:
    pts = [(cx+r*(1+0.28*math.sin(3*t+ph))*math.cos(t+ph),
            cy+r*0.66*(1+0.28*math.cos(2*t+ph))*math.sin(t+ph)) for t in [i*0.28 for i in range(23)]]
    curve(pts, 8, NOODLED); curve([(x-2,y-2) for x,y in pts], 4.5, NOODLE)
# floating toppings + broth droplets
circle(742, 158, 28, WHITE); circle(742, 158, 14, GOLD)
circle(180, 392, 26, WHITE); ring(180, 392, 12, 8, PINK)
for (x,y,r) in [(790,300,13),(716,238,10),(238,646,12),(880,566,11),(600,300,9),(150,560,9)]:
    circle(x, y, r, (255,176,92)); circle(x-r*0.35, y-r*0.35, r*0.32, WHITE, 0.85)
for (x,y) in [(812,420),(268,452),(902,330),(196,724)]:
    ring(x, y, 11, 7, GREEN)
# motion sparkles around corgi
for (x,y,r) in [(250,300,18),(700,330,15),(820,760,17),(300,900,14),(640,180,13)]:
    sparkle(x, y, r, GOLD, 0.9)
# tiny floating heart near face
circle(668, 300, 15, PINK); circle(694, 300, 15, PINK)
poly([(655,308),(707,308),(681,344)], PINK)

# vignette corners
for (x,y) in [(0,0),(1024,0),(0,1024),(1024,1024)]:
    ellipse(x, y, 300, 300, (4,16,30), 0, 0.20)

# ---- downsample 2x ----
out = bytearray(W*H*3)
for y in range(H):
    for x in range(W):
        i = (y*W+x)*3
        j = ((2*y)*IW + 2*x)*3
        for c in range(3):
            out[i+c] = (buf[j+c] + buf[j+3+c] + buf[j+IW*3+c] + buf[j+IW*3+3+c]) // 4

def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data) & 0xffffffff)

raw = b"".join(b"\x00" + bytes(out[y*W*3:(y+1)*W*3]) for y in range(H))
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw, 9))
       + chunk(b"IEND", b""))
os.makedirs("output", exist_ok=True)
with open("output/entry.png", "wb") as f:
    f.write(png)
print("wrote output/entry.png", W, H, len(png))
