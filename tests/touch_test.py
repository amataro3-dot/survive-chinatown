"""スティックがかたまらないかのテスト(v=44。iPhone で「指をはなした」が届かないときのため)
使い方(Claude 用): python3 tests/touch_test.py . <画像フォルダ>"""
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
    pg.goto(URL); pg.wait_for_timeout(1200)
    pg.click("#goSolo"); pg.wait_for_timeout(800)
    ev("(()=>{ SC.DAY.speed=0; SC.setClock(350); SC.TUNE.peace=true; return 0 })()")
    cx, cy = 80, 390 - 80
    ptr = lambda t, i, x, y: pg.dispatch_event("#touch", t, {"pointerId": i, "clientX": x, "clientY": y, "pointerType": "touch", "isPrimary": i == 1, "bubbles": True})
    knob = lambda: pg.evaluate("[parseFloat(document.getElementById('joyKnob').style.left) || 80, parseFloat(document.getElementById('joyKnob').style.bottom) || 80]")
    ev("(SC.player.x = 0, SC.player.z = 26, 0)"); pg.wait_for_timeout(200)
    # 1本目の指: 右へ倒す。「指をはなした」は届かない(iPhone で起きること)
    ptr("pointerdown", 1, cx + 40, cy); ptr("pointermove", 1, cx + 45, cy); pg.wait_for_timeout(300)
    check(knob()[0] > 120, f"スティックを右に倒すと、つまみが右へ({knob()[0]:.0f})")
    # 2本目の指でスティックをさわり直す → 左へ
    ptr("pointerdown", 2, cx - 40, cy); ptr("pointermove", 2, cx - 45, cy); pg.wait_for_timeout(300)
    check(knob()[0] < 40, f"前の指が残っていても、さわり直すと新しい指で動かせる(左へ {knob()[0]:.0f})")
    ptr("pointermove", 1, cx + 45, cy - 30); pg.wait_for_timeout(100)
    check(knob()[0] < 40, "前の指は、もう動かさない")
    # 指が全部はなれた(touchend の touches が0)→ もどる
    pg.evaluate("dispatchEvent(new TouchEvent('touchend', { touches: [], changedTouches: [] }))"); pg.wait_for_timeout(300)
    check(abs(knob()[0] - 80) < 1 and abs(knob()[1] - 80) < 1, f"画面から指が全部はなれると、スティックはまん中にもどる({knob()})")
    x0 = ev("SC.player.x"); pg.wait_for_timeout(500)
    check(abs(ev("SC.player.x") - x0) < 0.01, "止まる(歩きつづけない)")
    # まだ指がのっているときは、もどさない
    ptr("pointerdown", 3, cx + 40, cy); ptr("pointermove", 3, cx + 45, cy)
    pg.evaluate("(() => { const t = new Touch({ identifier: 3, target: document.getElementById('touch'), clientX: 125, clientY: 310 }); dispatchEvent(new TouchEvent('touchend', { touches: [t], changedTouches: [] })); })()"); pg.wait_for_timeout(300)
    check(knob()[0] > 120, "ほかの指がまだのっているときは、もどさない")
    # ダッシュのボタンも、指が全部はなれるともどる
    pg.dispatch_event("#dashBtn", "pointerdown", {"pointerId": 4}); pg.wait_for_timeout(100)
    check("on" in (pg.get_attribute("#dashBtn", "class") or ""), "ダッシュを押している")
    pg.evaluate("dispatchEvent(new TouchEvent('touchend', { touches: [], changedTouches: [] }))"); pg.wait_for_timeout(300)
    check("on" not in (pg.get_attribute("#dashBtn", "class") or "") and abs(knob()[0] - 80) < 1, "指が全部はなれると、ダッシュもスティックももどる")
    # ほかのアプリに切りかえたときも
    ptr("pointerdown", 5, cx + 40, cy); ptr("pointermove", 5, cx + 45, cy); pg.wait_for_timeout(100)
    pg.evaluate("dispatchEvent(new Event('blur'))"); pg.wait_for_timeout(200)
    check(abs(knob()[0] - 80) < 1, "画面からはなれた(blur)ときも、スティックはもどる")
    b.close()
for e in errs[:5]: print("ERR", e)
print("\n" + ("ぜんぶ OK" if not fails and not errs else f"NG {len(fails)} / エラー {len(errs)}"))
sys.exit(1 if fails or errs else 0)
