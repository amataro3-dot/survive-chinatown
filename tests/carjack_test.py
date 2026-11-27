"""サバイバルで相手の車を奪う・チーム戦で味方の車の助手席に乗る(v=43)のテスト
にせ Firebase と、にせ Three.js で、スマホ4台ぶんを同時に動かす
使い方(Claude 用): python3 tests/carjack_test.py . <スクリーンショットを置くフォルダ>"""
import sys, os, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from fakefb import get_at, set_at, serve, handler_for, FAKE

ROOT, SHOTS = sys.argv[1], sys.argv[2]
URL = serve(ROOT)
STUB = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "three-stub.js")).read()
fails, errors = [], []
def check(cond, what):
    print(("OK  " if cond else "NG  ") + what)
    if not cond: fails.append(what)

with sync_playwright() as p:
    browser = p.chromium.launch()
    def open_phone(name):
        ctx = browser.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
        ctx.route("https://www.gstatic.com/firebasejs/**", lambda route: route.fulfill(
            content_type="text/javascript", body=FAKE[route.request.url.rsplit("/", 1)[1]]))
        ctx.route("https://cdnjs.cloudflare.com/**", lambda route: route.fulfill(content_type="text/javascript", body=STUB))
        ctx.expose_function("__db", handler_for("uid_" + name))
        ctx.add_init_script('window.SC_NO_INTRO = 1'); pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(f"{name}: {e}"))
        pg.on("console", lambda m: m.type == "error" and errors.append(f"{name}: {m.text}"))
        pg.goto(URL); pg.wait_for_timeout(300)
        return pg
    wait = lambda pg, ms=700: pg.wait_for_timeout(ms)
    ev = lambda pg, js: pg.evaluate("(() => { const SC = window.SC; return " + js + "; })()")
    def place(pg, x, z, h=0):
        pg.evaluate(f"(() => {{ const p = SC.player; if (p.mode === 'car') SC.exitCar(); if (p.mode === 'ride') SC.leaveRide(); p.x = {x}; p.z = {z}; p.h = {h}; }})()")
    def drive(pg, x, z, h=0, hp=None):  # その場に車を出して乗る(まわりの街の車はどける)
        ev(pg, f"(() => {{ const p = SC.player; if (p.mode === 'car') SC.exitCar(); if (p.mode === 'ride') SC.leaveRide(); for (const c of SC.cars) if (Math.hypot(c.x - {x}, c.z - {z}) < 14) c.x += 400; const c = SC.newCar('parked', {x}, {z}, {h}, 0x22aa44, 'wagon'); {'' if hp is None else f'c.hp = {hp};'} SC.enterCar(c); return 0; }})()")
    def enter(pg): pg.dispatch_event("#enterBtn", "pointerdown")
    def tap(pg):
        pg.dispatch_event("#atkBtn", "pointerdown"); pg.dispatch_event("#atkBtn", "pointerup")
    hp = lambda pg: ev(pg, "SC.player.hp")
    def until(pg, js, ms=3000):  # 位置が届くまで待つ(重いときのため)
        for _ in range(ms // 100):
            if ev(pg, js): return True
            pg.wait_for_timeout(100)
        return False
    mode = lambda pg: ev(pg, "SC.player.mode")
    full = lambda pg: ev(pg, "(SC.player.hp = 100, SC.player.armor = 0, SC.G.stunT = 0, SC.player.per.g.rotation.x = 0, 0)")

    names = {"A": "あか", "B": "あお", "C": "みどり", "D": "きいろ"}
    ph = {k: open_phone(k) for k in "ABCD"}
    a = ph["A"]
    a.click("#goOnline"); a.fill("#lbName", names["A"]); a.click("#lbCreate"); wait(a, 600)
    code = a.inner_text("#lbRoomCode"); rp = f"sc-rooms/{code}"
    for k in "BCD":
        q = ph[k]; q.click("#goOnline"); q.fill("#lbName", names[k]); q.fill("#lbCode", code); q.click("#lbJoin"); wait(q, 600)
    a.click("#lbRshoot"); wait(a, 500); a.click("#lbMteam"); wait(a, 400)
    a.click("#lbStart"); wait(a, 1500)
    g = get_at(rp + "/game"); team = g.get("team") or {}
    ta = team["uid_A"]; mid = next(i for i, t in team.items() if t == ta and i != "uid_A"); foes = [i for i, t in team.items() if t != ta]
    M, F, F2 = ph[mid[-1]], ph[foes[0][-1]], ph[foes[1][-1]]; fid, f2id = foes
    for k, q in ph.items(): place(q, 150, 150 + "ABCD".index(k) * 40)
    # 道の上の場所(スタートの交差点の近く)
    sx, sz = ev(a, "[SC.R.state.zone.x, SC.R.state.zone.z]")
    ox, oz = ev(a, f"(() => {{ for (const [dx, dz] of [[0,9],[0,-9],[9,0],[-9,0]]) {{ let ok = true; for (let k = 1; k <= 10; k++) if (SC.pointBlocked({sx} + dx * k / 10, {sz} + dz * k / 10)) ok = false; if (ok) return [dx, dz]; }} return [0, 9]; }})()")
    lx, lz = (3, 0) if ox == 0 else (0, 3)  # 車の横(かべのない向き)

    # ---------- 敵の車を奪う ----------
    drive(F, sx, sz, 0, hp=60); wait(a, 300)
    place(a, sx + lx, sz + lz); full(a); full(F); wait(a, 900); until(a, f"SC.remoteCarNear() && SC.remoteCarNear().id === '{fid}'")
    check(ev(a, "SC.remoteCarNear() && SC.remoteCarNear().id") == fid, "敵の車のそばで、奪える車が見つかる")
    check("near" in (a.get_attribute("#enterBtn", "class") or ""), "「乗る」ボタンが光る")
    ev(F, "(SC.player.car.v = 6, 0)"); wait(a, 250)  # 走っていても奪える(A は車についていく)
    fx, fz = ev(F, "[SC.player.car.x, SC.player.car.z]"); place(a, fx + lx, fz + lz); until(a, f"SC.remoteCarNear() && SC.remoteCarNear().id === '{fid}'", 1500)
    enter(a); wait(a, 900)
    check(mode(a) == "car" and ev(a, "SC.player.car.type") == "wagon" and ev(a, "SC.player.car.hp") == 60, f"奪うと、同じ種類・同じ体力の車に乗る(体力 {ev(a, 'SC.player.car && SC.player.car.hp')})")
    check("奪った" in a.inner_text("#toast"), "画面に「〇〇の車を奪った！」")
    check(mode(F) == "foot" and hp(F) == 85 and ev(F, "SC.G.stunT") > 0, f"奪われた人は放り出されて、たおれて、体力 -15(体力 {hp(F)})")
    check("奪われた" in F.inner_text("#toast"), "奪われた人の画面に「〇〇に車を奪われた！」")
    check(ev(F, f"SC.cars.filter(c => Math.hypot(c.x - {sx}, c.z - {sz}) < 3).length") == 0, "奪われた人の画面から、その車は消える(車が2台にならない)")
    check(ev(M, f"SC.R.remotes['{fid}'] && SC.R.remotes['{fid}'].jd") == 1, "たおれているのが、ほかの人にも伝わる")
    wait(F, 1000)
    check(ev(F, "SC.G.stunT") <= 0, "1.5秒で起きる")
    ev(F, f"(() => {{ const c = SC.player; c.x = SC.player.x; return 0; }})()")
    ax, az = ev(a, "SC.player.x"), ev(a, "SC.player.z")
    place(F, ax + lx, az + lz); wait(F, 700)
    enter(F); wait(F, 600)
    check(mode(F) == "foot" and mode(a) == "car" and "奪い返せない" in F.inner_text("#toast"), "奪われた人は、すぐには奪い返せない")
    wait(F, 2600); ax, az = ev(a, "SC.player.x"), ev(a, "SC.player.z"); place(F, ax + lx, az + lz); wait(F, 700); enter(F); wait(a, 900)
    check(mode(F) == "car" and mode(a) == "foot" and hp(a) == 85, f"3秒たつと奪い返せる(F {mode(F)}・A {mode(a)}・A の体力 {hp(a)})")

    # 火がついている車も奪える
    full(a); full(F); place(a, 150, 150); wait(a, 1300)
    drive(F, sx, sz, 0); wait(F, 200); ev(F, "(SC.carHurt(SC.player.car, 999, 'x'), 0)"); wait(F, 300)
    ev(a, "(SC.G.jackCd = 0, 0)"); place(a, sx + lx, sz + lz); wait(a, 900); enter(a); wait(a, 700)
    check(mode(a) == "car" and ev(a, "SC.player.car.fire") > 0, f"火がついている車を奪うと、火もそのまま(のこり {ev(a, 'SC.player.car ? SC.player.car.fire : 0'):.1f}秒)")
    place(a, 150, 150); wait(a, 3600)
    full(a); full(F); place(F, 150, 230)

    # ---------- 味方の車の助手席 ----------
    hd = math.atan2(ox, oz)
    drive(M, sx, sz, hd); place(a, sx + lx, sz + lz); full(a); full(M); wait(a, 900)
    check(ev(a, "SC.remoteCarNear() && SC.remoteCarNear().id") == mid, "味方の車も見つかる")
    enter(a); wait(a, 900)
    check(mode(a) == "ride" and mode(M) == "car", "味方の車では、奪わずに助手席に乗る")
    check("助手席" in a.inner_text("#toast"), "画面に「助手席に乗った！」")
    check(ev(M, "document.body.classList.contains('incar')") and ev(a, "document.body.classList.contains('riding')"), "助手席の画面は riding")
    check(a.is_visible("#atkBtn") and not a.is_visible("#dashBtn") and "降りる" in a.inner_text("#enterBtn"), "助手席: こうげきボタンが出る・ダッシュは出ない・「降りる」")
    check(ev(M, f"SC.R.remotes['uid_A'] && SC.R.remotes['uid_A'].ri") == mid, "ほかの人には「助手席」が伝わる")
    check(not ev(F, "SC.R.avatars['uid_A'].per.g.visible"), "ほかの人の画面で、助手席の人は車の中(見えない)")
    ev(M, f"(SC.player.car.x = {sx + ox * 0.3}, SC.player.car.z = {sz + oz * 0.3}, 0)"); wait(a, 1200)
    check(math.hypot(ev(a, "SC.player.x") - (sx + ox * 0.3), ev(a, "SC.player.z") - (sz + oz * 0.3)) < 1.0, "助手席の人は、車といっしょに動く")
    # 助手席から撃つ
    ev(a, "(SC.applyItem('pistol'), SC.player.atkCd = 0, 0)")
    place(F2, sx + ox * 1.1, sz + oz * 1.1); full(F2); wait(a, 900)
    tap(a); wait(a, 900)
    check(hp(F2) == 75, f"助手席からピストルで撃てる(敵の体力 {hp(F2)})")
    ev(a, "(SC.applyItem('rifle'), 0)"); ev(a, "(SC.player.wi = SC.player.inv.indexOf('rifle'), 0)")
    tap(a); wait(a, 300)
    check("ピストルとマシンガンだけ" in a.inner_text("#toast") and not ev(a, "!!SC.G.scope"), "ライフルは助手席では使えない")
    ev(a, "(SC.player.wi = SC.player.inv.indexOf('pistol'), 0)")
    # 助手席の人が撃たれる: 車に全部・体に半分
    full(a); ev(M, "(SC.player.car.hp = SC.player.car.mhp, 0)"); ch0 = ev(M, "SC.player.car.hp")
    ev(F2, "(SC.G.jackCd = 0, 0)")
    ev(F2, "(SC.shootHit('uid_A', 25), 0)"); wait(a, 1000)  # 敵の弾が、助手席の人に当たった
    check(hp(a) == 87.5 and ev(M, "SC.player.car.hp") == ch0 - 25, f"助手席の人が撃たれると、車に25・体に半分(体 {hp(a)}・車 {ev(M, 'SC.player.car.hp')}/{ch0})")
    # 敵が2人乗りの車を奪う → 2人とも放り出される
    full(a); full(M); mx, mz = ev(M, "SC.player.x"), ev(M, "SC.player.z")
    place(F2, mx + lx, mz + lz); wait(F2, 900)
    check(ev(F2, "SC.remoteCarNear() && SC.remoteCarNear().id") == mid, "敵からは、運転している人の車として見える")
    enter(F2); wait(a, 1000)
    check(mode(F2) == "car" and mode(M) == "foot" and mode(a) == "foot", "2人乗りの車を奪うと、2人とも放り出される")
    check(hp(M) == 85 and hp(a) == 85, f"2人とも体力 -15(運転 {hp(M)}・助手席 {hp(a)})")
    a.screenshot(path=f"{SHOTS}/j1_jacked.png")
    place(F2, 150, 300); wait(a, 1800)

    # 運転している人が降りると、いっしょに降りる
    full(a); full(M); drive(M, sx, sz, 0); place(a, sx + lx, sz + lz); ev(a, "(SC.G.jackCd = 0, 0)"); wait(a, 900); enter(a); wait(a, 800)
    check(mode(a) == "ride", "もう一度助手席に乗る")
    enter(M); wait(a, 1000)
    check(mode(M) == "foot" and mode(a) == "foot", "運転している人が降りると、助手席の人もいっしょに降りる")
    ad = math.hypot(ev(a, "SC.player.x") - ev(M, "SC.player.x"), ev(a, "SC.player.z") - ev(M, "SC.player.z"))
    check(ad > 2.5, f"運転席の反対がわに降りる(2人の間 {ad:.1f}m)")
    # 自分で降りる
    enter(M); wait(a, 900); enter(a); wait(a, 900)
    check(mode(a) == "ride", "助手席に乗る")
    enter(a); wait(a, 600)
    check(mode(a) == "foot" and mode(M) == "car", "助手席の人は、自分で降りられる(運転している人はそのまま)")
    # 車が爆発すると、2人ともやられる
    enter(a); wait(a, 900)
    k0 = (get_at(rp + "/game/kills") or {}).get(f2id, 0)
    ev(M, f"(SC.carHurt(SC.player.car, 999, '{f2id}'), 0)"); wait(a, 5000)
    check(ev(M, "SC.G.shDown") > 0 and ev(a, "SC.G.shDown") > 0, "乗っている車が爆発すると、運転している人も助手席の人もやられる")
    wait(a, 800)
    k1 = (get_at(rp + "/game/kills") or {}).get(f2id, 0)
    check(k1 - k0 == 2, f"車をこわした人の「たおした数」に2人とも入る(+{k1 - k0})")

    for k, q in ph.items(): q.screenshot(path=f"{SHOTS}/j2_{k}.png")
    browser.close()

for e in errors[:10]: print("ERR", e)
print("\n" + ("ぜんぶ OK" if not fails and not errors else f"NG {len(fails)} / エラー {len(errors)}"))
sys.exit(1 if fails or errors else 0)
