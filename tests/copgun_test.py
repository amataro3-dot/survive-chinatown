"""警察官のテーザーガン(★2)とピストル(★3から)のテスト(v=46)
使い方(Claude 用): python3 tests/copgun_test.py . <画像フォルダ>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from fakefb import serve, handler_for, FAKE
ROOT, SHOTS = sys.argv[1], sys.argv[2]
URL = serve(ROOT); THREE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'three-stub.js')).read()
fails, errs = [], []
def check(c, what):
    print(('OK  ' if c else 'NG  ') + what)
    if not c: fails.append(what)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
    ctx.route("https://www.gstatic.com/firebasejs/**", lambda r: r.fulfill(content_type="text/javascript", body=FAKE[r.request.url.rsplit("/", 1)[1]]))
    ctx.route("https://cdnjs.cloudflare.com/**", lambda r: r.fulfill(content_type="text/javascript", body=THREE))
    ctx.expose_function("__db", handler_for("u"))
    ctx.add_init_script('window.SC_NO_INTRO = 1'); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    ev = lambda js: pg.evaluate("(() => { const SC = window.SC; return " + js + "; })()")
    wait = lambda ms: pg.wait_for_timeout(ms)
    pg.goto(URL); wait(1200)
    pg.click("#goSolo"); wait(800)
    ev("(()=>{ SC.DAY.speed=0; SC.setClock(350); SC.TUNE.peace=true; SC.TUNE.police.copSpeed=0; SC.COP_W.taser.hit=1; SC.COP_W.pistol.hit=1; return 0 })()")
    # 道の上で、かべのない向き(9m)
    sx, sz = ev("[SC.player.x, SC.player.z]")
    ox, oz = ev(f"(() => {{ for (const [dx, dz] of [[0,9],[0,-9],[9,0],[-9,0]]) {{ let ok = true; for (let k = 1; k <= 10; k++) if (SC.pointBlocked({sx} + dx * k / 10, {sz} + dz * k / 10)) ok = false; if (ok) return [dx, dz]; }} return [0, 9]; }})()")
    def setup(star, d=1.0, car=False):  # ★と、警察官1人(はなれた所に立って動かない)
        ev(f"""(()=>{{ const P = SC.player; if (P.mode === 'car') SC.exitCar(); P.x = {sx}; P.z = {sz}; P.hp = 100; P.armor = 0; P.frozen = 0; SC.G.taseOk = 0; SC.G.stunT = 0; SC.G.bust = 0;
            for (const c of SC.cars) if (c.kind === 'police') c.gone = true; for (const n of [...SC.npcs]) {{ n.hp = 0; n.dead = 99; }}
            for (const c of SC.cars) if (Math.hypot(c.x - {sx}, c.z - {sz}) < 14) c.x += 400;
            SC.G.wanted = {star}; SC.G.spawnCd = 1e9; SC.G.evade = 0;
            {"const c = SC.newCar('parked', P.x, P.z, 0, 0xff0000); SC.enterCar(c);" if car else ""}
            const n = SC.newNpc('cop', {sx} + {ox} * {d}, {sz} + {oz} * {d}, 0); n.state = 'chase'; window.__cop = n; return 0 }})()""")
    keep = lambda: ev("(SC.G.spawnCd = 1e9, 0)")

    # ---------- ★1: 撃たない ----------
    setup(1); wait(2200); keep()
    check(ev("SC.player.hp") == 100 and not ev("SC.player.frozen > 0") and not ev("window.__cop.gun"), "★1では、警察官は撃たない(何も持たない)")

    # ---------- ★2: テーザーガン ----------
    setup(2); wait(1600); keep()
    check(ev("window.__cop.gun") == "taser" and ev("!!window.__cop.item"), "★2では、警察官がテーザーガンを持つ")
    check(ev("SC.player.frozen > 0") and ev("SC.player.hp") == 100 and "テーザーガン" in pg.inner_text("#toast"), f"テーザーガンが当たると、しびれて動けない・体力はへらない(体力 {ev('SC.player.hp')})")
    check(ev("!SC.player.snakeM"), "ヘビは巻きつかない")
    x0, z0 = ev("[SC.player.x, SC.player.z]")
    cx, cy = 80, 390 - 80
    pg.dispatch_event("#touch", "pointerdown", {"pointerId": 7, "clientX": cx, "clientY": cy - 45, "pointerType": "touch", "bubbles": True})
    pg.dispatch_event("#touch", "pointermove", {"pointerId": 7, "clientX": cx, "clientY": cy - 50, "pointerType": "touch", "bubbles": True}); wait(700)
    check(abs(ev("SC.player.x") - x0) + abs(ev("SC.player.z") - z0) < 0.05, "しびれている間は、スティックを倒しても歩けない")
    pg.dispatch_event("#touch", "pointerup", {"pointerId": 7, "bubbles": True})
    ev("(SC.player.frozen = 0, 0)"); wait(1500); keep()
    check(not ev("SC.player.frozen > 0"), "しびれが切れてすぐ(3秒)は、また当たらない")
    ev("(SC.G.taseOk = 0, 0)"); wait(4000); keep()
    check(ev("SC.player.frozen > 0"), "しばらくすると、また撃ってくる")
    # 車の中には効かない
    setup(2, car=True); wait(2000); keep()
    check(not ev("SC.player.frozen > 0") and ev("SC.player.hp") == 100 and ev("SC.player.car.hp") == ev("SC.player.car.mhp"), "★2: 車に乗っていると、テーザーガンは効かない")
    # しびれている間に、つかまる
    setup(2, d=0.12); m0 = ev("SC.G.money"); ev("(SC.G.money = 3000, 0)"); ev("SC.setStatus ? 0 : 0")
    ev("(SC.player.frozen = 5, 0)"); wait(3000)
    check(ev("SC.G.money") == 2000 and ev("SC.G.wanted") == 0 and not ev("SC.player.frozen > 0"), f"しびれている間に警察官がくっつくと、逮捕される(しびれも消える。お金 {ev('SC.G.money')})")

    # ---------- ★3: ピストル ----------
    setup(3); wait(150); keep()
    check(ev("window.__cop.gun") == "pistol", "★3では、警察官がピストルを持つ")
    wait(1100); keep(); h1 = ev("SC.player.hp")
    check(h1 == 90 and not ev("SC.player.frozen > 0"), f"ピストルは1発10(体力 {h1})・しびれない")
    wait(1250); keep(); h2 = ev("SC.player.hp")
    check(h2 == 80, f"1.2秒に1発(体力 {h2})")
    setup(4); ev("(SC.player.armor = 50, 0)"); wait(1000); keep()
    check(ev("SC.player.armor") == 40 and ev("SC.player.hp") == 100, "防弾チョッキから先にへる")
    # 車に乗っていると、車に全部・体に半分
    setup(3, car=True); wait(1000); keep()
    mh = ev("SC.player.car.mhp")
    check(ev("SC.player.car.hp") == mh - 10 and ev("SC.player.hp") == 95, f"車に乗っていると、車に10・体に5(車 {ev('SC.player.car.hp')}/{mh}・体 {ev('SC.player.hp')})")
    # 中華なべ: 前からの弾が半分
    setup(3); ev(f"(() => {{ const P = SC.player; if (!P.inv.includes('wok')) P.inv.push('wok'); P.wi = P.inv.indexOf('wok'); P.h = Math.atan2({ox}, {oz}); return 0; }})()"); wait(1000); keep()
    check(ev("SC.player.hp") == 95, f"中華なべを前に向けていると、半分(体力 {ev('SC.player.hp')})")
    ev("(SC.player.wi = 0, 0)")
    # 遠いと撃たない(22m より先)
    setup(3, d=2.6); wait(2000); keep()
    check(ev("SC.player.hp") == 100, "22mより遠いと撃たない")
    # 近いと撃たないで、つかまえに来る
    setup(3, d=0.15); ev("(SC.G.money = 3000, 0)"); wait(2800)
    check(ev("SC.player.hp") == 100 and ev("SC.G.money") == 2000, "近くまで来たら撃たずに、つかまえる(逮捕)")
    pg.screenshot(path=SHOTS + "/cg1.png")
    b.close()
for e in errs[:5]: print("ERR", e)
print("\n" + ("ぜんぶ OK" if not fails and not errs else f"NG {len(fails)} / エラー {len(errs)}"))
sys.exit(1 if fails or errs else 0)
