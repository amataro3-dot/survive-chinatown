"""サバイバルの追加(v=42)のテスト: チーム戦・せまくなる安全地帯・車の爆発(サバイバルと配達競争)
にせ Firebase と、にせ Three.js で、スマホ4台ぶんを同時に動かす
使い方(Claude 用): python3 tests/survival2_test.py . <スクリーンショットを置くフォルダ>"""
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
        pg.evaluate(f"(() => {{ const p = SC.player; if (p.mode === 'car') SC.exitCar(); p.x = {x}; p.z = {z}; p.h = {h}; }})()")
    def tap(pg):
        pg.dispatch_event("#atkBtn", "pointerdown"); pg.dispatch_event("#atkBtn", "pointerup")
    hp = lambda pg: ev(pg, "SC.player.hp")
    def end_now(rp):
        set_at(rp + "/game/endAt", int(time.time() * 1000) + 1200); set_at(rp + "/game/rev", 99999)

    names = {"A": "あか", "B": "あお", "C": "みどり", "D": "きいろ"}
    ph = {k: open_phone(k) for k in "ABCD"}
    a = ph["A"]
    a.click("#goOnline"); a.fill("#lbName", names["A"]); a.click("#lbCreate"); wait(a, 600)
    code = a.inner_text("#lbRoomCode"); rp = f"sc-rooms/{code}"
    for k in "BC":
        q = ph[k]; q.click("#goOnline"); q.fill("#lbName", names[k]); q.fill("#lbCode", code); q.click("#lbJoin"); wait(q, 600)
    a.click("#lbRshoot"); wait(a, 500)
    check(a.is_visible("#lbTeamRow") and a.is_disabled("#lbMteam") and "4人のとき" in a.inner_text("#lbTeamNote"), "3人のときは、チーム戦はえらべない")
    check("安全地帯" in a.inner_text("#lbRuleNote"), "ルールの説明に「安全地帯」")
    d = ph["D"]; d.click("#goOnline"); d.fill("#lbName", names["D"]); d.fill("#lbCode", code); d.click("#lbJoin"); wait(d, 800)
    check(not a.is_disabled("#lbMteam") and ph["B"].is_disabled("#lbMteam"), "4人になると、ホストだけチーム戦をえらべる")
    a.click("#lbMteam"); wait(a, 500)
    check(get_at(rp + "/meta/team") is True and "on" in (ph["B"].get_attribute("#lbMteam", "class") or ""), "チーム戦をえらぶと、みんなの画面で「チーム」")
    a.screenshot(path=f"{SHOTS}/t1_lobby.png")

    # ---------- チーム戦 ----------
    a.click("#lbStart"); wait(a, 1200)
    g = get_at(rp + "/game"); team = g.get("team") or {}
    check(sorted(team.values()) == [0, 0, 1, 1], "2人ずつ赤と青に分かれる")
    cols = {id_: g["players"][id_]["color"] for id_ in g["players"]}
    red = {0xff4a4a, 0xff8c6a}; blue = {0x3c8cff, 0x5ad0e8}
    check(all((cols[i] in red) if t == 0 else (cols[i] in blue) for i, t in team.items()), "チームの色(赤・青)")
    ta = team["uid_A"]; mate = next(i for i, t in team.items() if t == ta and i != "uid_A"); foe = next(i for i, t in team.items() if t != ta)
    mk, fk = mate[-1], foe[-1]
    wait(a, 800)
    check(ev(a, f"SC.mateOf('{mate}')") and not ev(a, f"SC.mateOf('{foe}')"), "味方と敵がわかる")
    check(("赤チーム" if ta == 0 else "青チーム") in a.inner_text("#mission"), "画面に「あなたは〇チーム」")
    for k in "ABCD": place(ph[k], 120, 120 + "ABCD".index(k) * 30)
    ev(a, "SC.applyItem('pistol')")
    place(a, 0, 0, 0); place(ph[mk], 0, 8); wait(a, 900)
    tap(a); wait(a, 900)
    check(hp(ph[mk]) == 100, "味方を撃っても当たらない")
    place(ph[mk], 120, 200); place(ph[fk], 0, 8); wait(a, 900)
    ev(a, "(SC.player.atkCd = 0, 0)"); tap(a); wait(a, 900)
    check(hp(ph[fk]) == 75, f"敵には当たる(体力 {hp(ph[fk])})")
    # 敵をたおして、時間切れ
    for _ in range(3): ev(a, "(SC.player.atkCd = 0, 0)"); tap(a); wait(a, 800)
    wait(a, 600)
    check((get_at(rp + "/game/kills") or {}).get("uid_A") == 1, "たおした数が数えられる")
    end_now(rp); wait(a, 2500)
    g = get_at(rp + "/game")
    check(g["phase"] == "end" and g.get("winTeam") == ta, "時間切れで、たおした数の合計が多いチームの勝ち")
    want = "赤チームの勝ち" if ta == 0 else "青チームの勝ち"
    check(all(want in ph[k].inner_text("#resTitle") for k in "ABCD") and "チーム戦" in a.inner_text("#resNote"), f"結果画面に「{want}！」(みんなの画面)")
    a.screenshot(path=f"{SHOTS}/t2_result.png")

    # ---------- ひとりずつ・安全地帯・車の爆発 ----------
    a.click("#resLobby"); wait(a, 900); a.click("#lbMsolo"); wait(a, 400); a.click("#lbStart"); wait(a, 1200)
    g = get_at(rp + "/game"); z = g.get("zone") or {}
    check(not g.get("team") and z.get("tt") == 180 and z.get("r0") == 260 and z.get("r1") == 35 and math.hypot(z["x"], z["z"]) < 95, "ひとりずつのサバイバルには、安全地帯がある(まん中は街のまん中の近く)")
    check(not ev(a, "SC.zoneNow().shrink"), "始まってすぐは、せまくならない")
    # 130秒たったことにする(のこり50秒) → 半径 約102m
    set_at(rp + "/game/endAt", int(time.time() * 1000) + 50000); set_at(rp + "/game/rev", 199999); wait(a, 1600)
    zn = ev(a, "SC.zoneNow()")
    check(zn["shrink"] and 90 < zn["r"] < 115, f"時間がたつと、安全地帯がせまくなる(半径 {zn['r']:.0f}m)")
    for k in "BCD": place(ph[k], z["x"], z["z"] + 10 + "BCD".index(k) * 15)
    place(a, z["x"] + (150 if z["x"] < 0 else -150), z["z"]); wait(a, 1600)  # 街の外に出ないように、まん中から遠い方へ
    check(hp(a) < 100 and "外" in a.inner_text("#mission"), f"円の外にいると体力がへる(体力 {hp(a):.0f})・画面に「安全地帯の外！」")
    place(a, z["x"], z["z"]); wait(a, 300); h0 = hp(a); wait(a, 1200)
    check(hp(a) == h0, "円の中なら、へらない")
    # 車の爆発: A の車をこわしたのは B。近くの C にもダメージ
    ev(a, f"(() => {{ const c = SC.newCar('parked', {z['x']}, {z['z']}, 0, 0xff0000); SC.enterCar(c); return 0; }})()")
    place(ph["C"], z["x"] + 4, z["z"]); wait(a, 500)
    ev(a, "(SC.carHurt(SC.player.car, 999, 'uid_B'), 0)"); wait(a, 600)
    check(ev(a, "SC.player.car && SC.player.car.fire > 0"), "車が燃える")
    check(ev(ph["B"], "SC.R.remotes['uid_A'] && SC.R.remotes['uid_A'].cb") == 3, "ほかの人にも、燃えているのが伝わる")
    wait(a, 4200)
    check(ev(a, "SC.G.shDown > 0"), "乗ったまま爆発すると、やられる")
    check(hp(ph["C"]) < 100, f"近くにいた人にもダメージ(体力 {hp(ph['C']):.0f})")
    wait(a, 800)
    check((get_at(rp + "/game/kills") or {}).get("uid_B") == 1, "車をこわした人の「たおした数」に入る")
    wait(a, 3000)
    zn = ev(a, "SC.zoneNow()"); ax, az = ev(a, "SC.player.x"), ev(a, "SC.player.z")
    check(ev(a, "SC.G.shDown <= 0") and math.hypot(ax - zn["x"], az - zn["z"]) < zn["r"], f"安全地帯の中に復活({math.hypot(ax - zn['x'], az - zn['z']):.0f}m / 半径 {zn['r']:.0f}m)")
    # サバイバルで、車に乗っている人が撃たれると、車にも当たる
    sx, sz = zn["x"], zn["z"]  # 安全地帯のまん中(道の上)。A は、かべのない向きに8mはなれる
    ox, oz = ev(a, f"(() => {{ for (const [dx, dz] of [[8,0],[-8,0],[0,8],[0,-8]]) {{ let ok = true; for (let k = 1; k <= 10; k++) if (SC.pointBlocked({sx} + dx * k / 10, {sz} + dz * k / 10)) ok = false; if (ok) return [dx, dz]; }} return [0, -8]; }})()")
    for c_ in ph.values(): place(c_, 150, 150)
    ev(ph["B"], f"(() => {{ for (const c of SC.cars) if (Math.hypot(c.x - {sx}, c.z - {sz}) < 14) c.x += 300; const c = SC.newCar('parked', {sx}, {sz}, 0, 0x00ff00); SC.enterCar(c); return 0; }})()")
    place(a, sx + ox, sz + oz, math.atan2(-ox, -oz)); ev(a, "(SC.applyItem('pistol'), SC.player.atkCd = 0, 0)")
    ev(ph["B"], "(SC.player.hp = 100, SC.player.armor = 0, 0)"); wait(a, 900)
    tap(a); wait(a, 900)
    check(ev(ph["B"], "SC.player.car ? SC.player.car.hp : -1") == 75 and hp(ph["B"]) == 87.5, f"車の人を撃つと、車に25・体に半分(車 {ev(ph['B'], 'SC.player.car ? SC.player.car.hp : -1')}・体 {hp(ph['B'])})")
    a.screenshot(path=f"{SHOTS}/t3_zone.png")
    end_now(rp); wait(a, 2500)

    # ---------- 配達競争: 車が爆発すると、たおれて荷物を落とす ----------
    a.click("#resLobby"); wait(a, 900); a.click("#lbRdeliver"); wait(a, 400); a.click("#lbStart"); wait(a, 1200)
    b = ph["B"]
    bx, bz = ev(b, "SC.player.x"), ev(b, "SC.player.z")
    set_at(rp + "/game/pkg", {"state": "held", "holder": "uid_B", "since": int(time.time() * 1000) - 9000, "x": bx, "z": bz}); set_at(rp + "/game/rev", 299999); wait(a, 800)
    check(get_at(rp + "/game/pkg/holder") == "uid_B", "B が荷物を持っている")
    ev(b, "(SC.carHurt(SC.player.car, 999), 0)"); wait(b, 4300)
    check(ev(b, "SC.player.mode") == "foot" and ev(b, "SC.G.stunT") > 0 and "爆発" in b.inner_text("#toast"), "車が爆発すると、3秒たおれる")
    wait(a, 600)
    pk = get_at(rp + "/game/pkg") or {}
    check(pk.get("state") == "free", "持っていた荷物は、その場に落ちる")
    check(ev(a, "SC.R.remotes['uid_B'] && SC.R.remotes['uid_B'].ex") == 1, "ほかの人の画面にも、爆発が伝わる")
    wait(b, 600)
    check((get_at(rp + "/game/pkg") or {}).get("state") == "free", "たおれている間は、荷物を拾えない")
    wait(b, 2500)
    check(ev(b, "SC.G.stunT") <= 0 and ev(b, "SC.player.per.g.rotation.x") == 0, "3秒で起き上がる")

    check(not errors, "エラーなし" + ("" if not errors else ": " + " / ".join(errors[:5])))
    browser.close()

print("\n" + ("全部OK" if not fails else f"NG が {len(fails)} こ"))
sys.exit(1 if fails else 0)
