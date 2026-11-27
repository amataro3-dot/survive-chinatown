"""車の耐久のテスト(Claude 用): python3 tests/carhp_test.py . <画像フォルダ>
にせ Three.js で、ひとり用の車の体力・けむり・火・爆発・黒こげの車・街の車がまた出る・弾が車に当たる・ミッションの車が爆発すると失敗 を確かめる(v=42)"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from fakefb import serve, handler_for, FAKE
ROOT, SHOTS = sys.argv[1], sys.argv[2]
URL = serve(ROOT); THREE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'three-stub.js')).read()
fails = []
def check(c, what):
    print(('OK  ' if c else 'NG  ') + what)
    if not c: fails.append(what)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
    ctx.route("https://www.gstatic.com/firebasejs/**", lambda r: r.fulfill(content_type="text/javascript", body=FAKE[r.request.url.rsplit("/", 1)[1]]))
    ctx.route("https://cdnjs.cloudflare.com/**", lambda r: r.fulfill(content_type="text/javascript", body=THREE))
    ctx.expose_function("__db", handler_for("u"))
    ctx.add_init_script('window.SC_NO_INTRO = 1'); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e) + " " + (e.stack or "")[:400])); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(URL); pg.wait_for_timeout(1200); pg.click("#goSolo"); pg.wait_for_timeout(800)
    ev = lambda js: pg.evaluate("(() => { const SC = window.SC; return " + js + "; })()")
    wait = lambda ms: pg.wait_for_timeout(ms)
    ev("(()=>{ SC.DAY.speed=0; SC.setClock(350); SC.TUNE.peace=true; SC.TUNE.gang.turf=0; SC.gangs.forEach(g=>g.per.g.visible=false); return 0 })()")

    # ---------- 車の体力 ----------
    hp = ev("(()=>{ const o={}; for (const c of SC.cars) { const k = c.kind==='police' ? 'police' : c.type; if (o[k]===undefined) o[k]=c.hp; else if (o[k]!==c.hp) o[k]=-1; } return o })()")
    print("  車の体力:", hp)
    want = {"sedan": 100, "taxi": 100, "sports": 70, "wagon": 110, "van": 130, "rally": 140, "truck": 220, "bus": 260}
    check(all(hp.get(k) == v for k, v in want.items()), "車の種類ごとの体力(セダン100・スポーツカー70・トラック220・バス260 など)")
    check(ev("SC.newCar('police', 0, 0, 0).hp") == 150, "パトカーは150")

    # 空いた道で試す(ほかの車は消す)
    ev("(()=>{ for (let i=SC.cars.length-1;i>=0;i--) SC.removeCar(SC.cars[i]); SC.G.wanted=0; return 0 })()")
    X0, Z0 = ev("SC.player.x"), ev("SC.player.z")
    def fresh(t="sedan", x=None, z=None, h=math.pi / 2, kind="parked"):
        x = X0 if x is None else x; z = Z0 if z is None else z
        return ev(f"(()=>{{ const c=SC.newCar('{kind}', {x}, {z}, {h}, 0x3c6fd3, '{t}'); return SC.cars.indexOf(c) }})()")
    def ride(i):
        ev(f"(()=>{{ if (SC.player.car) SC.exitCar(); const c=SC.cars[{i}]; SC.player.x=c.x; SC.player.z=c.z; SC.enterCar(c); return 0 }})()")
    i = fresh(); ride(i); wait(300)
    check(pg.is_visible("#carHp"), "車に乗ると、車の体力バーが出る")
    # かべにぶつかる: ゆっくりならへらない、速いとへる
    ev("(()=>{ const c=SC.player.car; c.crCd=0; SC.crashDmg(c, 5, 1); return 0 })()")
    check(ev("SC.player.car.hp") == 100, "ゆっくり(約18km/h)ぶつかっても、へらない")
    ev("(()=>{ const c=SC.player.car; c.crCd=0; SC.crashDmg(c, 20, 1); return 0 })()")
    h1 = ev("SC.player.car.hp"); check(70 < h1 < 85, f"約72km/hでぶつかると、少しへる({100 - h1:.0f})")
    # 本当にかべ(ビル)に向かって走る
    bx = ev("(()=>{ const b=SC.buildings.find(b=>b.h && Math.abs(b.z)<120 && b.x>-100 && b.x<100); const c=SC.player.car; c.hp=100; c.crCd=0; c.x=b.x-b.w/2-14; c.z=b.z; c.h=Math.PI/2; c.v=30; SC.player.x=c.x; SC.player.z=c.z; return [b.x, b.w] })()")
    wx = 14
    pg.dispatch_event("#accBtn", "pointerdown"); wait(1500); pg.dispatch_event("#accBtn", "pointerup")
    h2 = ev("SC.player.car.hp"); check(h2 < 100, f"かべに速くぶつかると、車の体力がへる(かべまで {wx}m・のこり {h2:.0f})")
    # けむり
    ev("(()=>{ const c=SC.player.car; c.hp=60; return 0 })()"); check(ev("SC.carState(SC.player.car)") == 0, "体力60: けむりなし")
    ev("(()=>{ const c=SC.player.car; c.hp=45; return 0 })()"); check(ev("SC.carState(SC.player.car)") == 1, "半分より下: 白いけむり")
    ev("(()=>{ const c=SC.player.car; c.hp=20; return 0 })()"); check(ev("SC.carState(SC.player.car)") == 2, "4分の1より下: 黒いけむり")
    wait(300); col = pg.evaluate("getComputedStyle(document.getElementById('carHpFill')).backgroundColor")
    check(col.replace(" ", "") in ("rgb(232,70,60)", "rgb(232,70,60)"), f"体力バーが赤い({col})")
    # 黒いけむりは遅い
    def top():
        ev("(()=>{ const c=SC.player.car; c.v=34.9; c.h=Math.PI/2; c.x=" + str(X0) + "; c.z=" + str(Z0) + "; return 0 })()")
        pg.dispatch_event("#accBtn", "pointerdown"); wait(1500); pg.dispatch_event("#accBtn", "pointerup"); return ev("SC.player.car.v")
    vs = top(); ev("(()=>{ SC.player.car.hp=100; return 0 })()"); vf = top()
    check(vs < vf * 0.85, f"黒いけむりの車は遅くなる({vs * 3.6:.0f}km/h と {vf * 3.6:.0f}km/h)")

    # ---------- 火 → 爆発(乗ったまま) ----------
    ev("(()=>{ SC.player.hp=100; SC.player.armor=0; const c=SC.player.car; c.v=0; c.x=" + str(X0) + "; c.z=" + str(Z0) + "; SC.carHurt(c, 500); return 0 })()")
    check(ev("SC.player.car.fire") > 3.5 and "燃えて" in pg.inner_text("#toast"), "体力0で火がつく(「車が燃えている！」)")
    wait(4600)
    check(ev("SC.player.mode") == "foot", "4秒で爆発して、車から出る")
    check(ev("SC.player.hp") <= 0 or ev("SC.G.downT") > 0, "乗ったまま爆発すると、やられる(体力100)")
    wreck = ev("SC.cars.filter(c=>c.dead).length"); check(wreck == 1 and ev("SC.cars.find(c=>c.dead).kind") == "wreck", "黒こげの車がのこる")
    wait(3000)  # 病院で目がさめる
    ev("(()=>{ const w=SC.cars.find(c=>c.dead); SC.player.x=w.x+2.6; SC.player.z=w.z; return 0 })()")
    check(ev("SC.nearestEnterable()") is None, "黒こげの車には乗れない")

    # ---------- 降りれば助かる・まわりにダメージ ----------
    ev("(()=>{ for (let i=SC.cars.length-1;i>=0;i--) SC.removeCar(SC.cars[i]); SC.G.downT=0; SC.player.hp=100; SC.player.armor=0; SC.G.wanted=0; return 0 })()")
    i = fresh(); ride(i)
    ev("(()=>{ SC.carHurt(SC.player.car, 500); return 0 })()"); wait(200)
    ev(f"(()=>{{ SC.exitCar(); SC.player.x={X0} + 20; SC.player.z={Z0}; return 0 }})()")
    j = fresh(x=X0 + 4)  # となりの車
    g_hp = ev(f"(()=>{{ const g=SC.newGang({X0}, {Z0} + 3); g.per.g.visible=true; g.state='idle'; g.weapon='fist'; return g.hp }})()")
    wait(3300)
    ev(f"(()=>{{ const p=SC.peds.find(p=>!p.off && !(p.down>0)); window.__pd = p; p.talkT=20; p.x={X0}-3; p.z={Z0}; return 0 }})()")
    wait(1200)
    print("  hp", ev("[SC.player.hp, SC.player.x, SC.player.z, SC.G.downT, SC.player.mode]"), X0, Z0)
    check(ev("SC.player.hp") == 100, "降りてはなれていれば、ダメージなし")
    gang = ev(f"(()=>{{ const g=SC.gangs.find(g=>Math.abs(g.x-{X0})<8 && Math.abs(g.z-{Z0}-3)<8); return g ? g.hp : 999 }})()")
    check(gang < g_hp, f"近くのマフィアにダメージ({g_hp} → {gang:.0f})")
    check(ev(f"SC.cars[{j}] ? SC.cars[{j}].hp : -1") < 100 or ev("SC.cars.filter(c=>c.dead).length") >= 1, "となりの車にもダメージ")
    check(ev("window.__pd.down") > 0, "近くの人がたおれる")
    check(ev("SC.G.wanted") >= 1, "爆発で人をまきこむと★が上がる")

    # ---------- 弾が車に当たる ----------
    ev("(()=>{ for (let i=SC.cars.length-1;i>=0;i--) SC.removeCar(SC.cars[i]); for (const g of SC.gangs) { g.per.g.visible=false; g.hp=0; } for (const n of SC.npcs) n.hp=0; return 0 })()")
    ev(f"(()=>{{ SC.player.x={X0}; SC.player.z={Z0}; SC.player.h=Math.PI/2; SC.player.inv=['fist','pistol']; SC.player.wi=1; SC.player.ammo=10; SC.player.atkCd=0; return 0 }})()")
    k = fresh(x=X0 + 8, h=0)
    pg.dispatch_event("#atkBtn", "pointerdown"); pg.dispatch_event("#atkBtn", "pointerup"); wait(300)
    check(ev(f"SC.cars[{k}].hp") < 100, f"人がいないときにピストルを撃つと、前の車に当たる(のこり {ev(f'SC.cars[{k}].hp')})")

    # ---------- 街の車が燃える → 運転手が逃げる。黒こげは消えて、また出る ----------
    ev("(()=>{ for (let i=SC.cars.length-1;i>=0;i--) SC.removeCar(SC.cars[i]); return 0 })()")
    ev(f"(()=>{{ const c=SC.newCar('traffic', {X0} + 40, {Z0}, 0, 0x3c6fd3, 'sedan'); c.a=[0,0]; c.b=[0,1]; c.p=0.5; c.city=true; return 0 }})()")
    n0 = ev("SC.npcs.length")
    ev("(()=>{ const c=SC.cars.find(c=>c.city); c.v=0; SC.carHurt(c, 999, 'me'); return 0 })()")
    check(ev("SC.npcs.length") == n0 + 1 and ev("SC.cars.find(c=>c.city).kind") == "parked", "街の車が燃えると、運転手が降りて逃げる")
    wait(4500); check(ev("SC.cars.filter(c=>c.dead).length") == 1, "街の車も爆発する")
    ev("(()=>{ SC.cars.find(c=>c.dead).wreckT = 0.1; return 0 })()"); wait(500)
    check(ev("SC.cars.filter(c=>c.dead).length") == 0 and ev("SC.cars.filter(c=>c.kind==='traffic' && c.city).length") == 1, "黒こげの車は消えて、街の車がまた1台出る")
    far = ev("(()=>{ const c=SC.cars.find(c=>c.kind==='traffic'); return Math.hypot(c.x-SC.player.x, c.z-SC.player.z) })()")
    check(far > 80, f"また出る車は、はなれた所({far:.0f}m)")

    # ---------- ミッションの車 ----------
    ev("(()=>{ for (let i=SC.cars.length-1;i>=0;i--) SC.removeCar(SC.cars[i]); SC.G.mi=SC.MISSIONS.length; SC.G.wanted=0; SC.player.hp=100; return 0 })()")
    ev("(()=>{ SC.openOffer(SC.FREE.find(f=>f.id==='taxi')); SC.closeOffer(true); return 0 })()"); wait(300)
    check(ev("SC.G.free && SC.G.free.id") == "taxi", "ミッション「お客さんを送る」を受ける")
    i = fresh(); ride(i); ev("(()=>{ SC.carHurt(SC.player.car, 999); return 0 })()"); wait(4600)
    check(ev("!SC.G.free") and "爆発" in pg.inner_text("#toast"), "お客さんを乗せる車が爆発すると、ミッション失敗")
    # 逃げる車(借金の取り立て)はこわれない
    r = ev("(()=>{ const c=SC.newCar('traffic', 0, 0, 0); c.flee=true; SC.carHurt(c, 999, 'me'); const h=c.hp; SC.removeCar(c); return h })()")
    check(r == 100, "ミッションで逃げる車・守る車は、こわれない")

    pg.screenshot(path=f"{SHOTS}/carhp.png")
    check(not errs, "エラーなし" + ("" if not errs else ": " + " / ".join(errs[:3])))
    b.close()
print("\n全部OK" if not fails else f"\nNG {len(fails)}こ")
sys.exit(1 if fails else 0)
