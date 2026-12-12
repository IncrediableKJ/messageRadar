from pathlib import Path
from playwright.sync_api import sync_playwright
import json

root = Path(__file__).resolve().parents[1]
out = root / "reports/web/taste"
out.mkdir(parents=True, exist_ok=True)
key = (root / "var/web-access.key").read_text().strip()
sizes = [(1440, 900), (1024, 768), (820, 1180), (768, 1024), (390, 844), (320, 720)]
results = []
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"]
    )
    errors = []
    for w, h in sizes:
        page = browser.new_page(
            viewport={"width": w, "height": h},
            device_scale_factor=1,
            is_mobile=w <= 390,
            has_touch=w <= 390,
        )
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:3000/", wait_until="networkidle")
        page.locator("#key").wait_for(state="visible")
        if w == 1440:
            page.screenshot(path=str(out / "login.png"), animations="disabled")
        page.locator("#key").fill(key)
        page.get_by_role("button", name="进入工作台").click()
        page.get_by_role("heading", name="今日雷达").wait_for()
        page.wait_for_timeout(400)
        page.screenshot(
            path=str(out / f"overview-{w}.png"), animations="disabled", full_page=True
        )
        assert not page.evaluate("document.documentElement.scrollWidth>innerWidth"), (
            f"overflow {w}"
        )
        if w == 1440:
            pause = page.locator(".loop-pause")
            pause.wait_for(state="visible")
            pause.click()
            page.wait_for_timeout(80)
            assert pause.get_attribute("aria-label") == "播放扫描动画"
            pause.click()
            page.wait_for_timeout(80)
            assert pause.get_attribute("aria-label") == "暂停扫描动画"
        page.get_by_role("button", name="回放", exact=True).click()
        page.get_by_text("回放空间 · 使用隔离的合成数据").wait_for()
        page.wait_for_timeout(300)
        if w in (1440, 390):
            page.screenshot(
                path=str(out / f"demo-{w}.png"), animations="disabled", full_page=True
            )
        if w <= 760:
            page.get_by_role("button", name="打开导航").click()
        page.get_by_role("link", name="信息流", exact=True).click()
        page.get_by_role("heading", name="信息流").wait_for()
        assert page.locator(".reader-list .list-row").count() == 6
        page.locator(".reader-list .list-row").filter(has_text="上午减了一半").click()
        if w > 760:
            page.locator("#reader-evidence").get_by_text("结论依据").wait_for()
            assert (
                page.locator("#reader-evidence")
                .get_by_text("甲公司", exact=True)
                .count()
                >= 1
            )
            if w == 1440:
                page.screenshot(
                    path=str(out / "reader-1440.png"),
                    animations="disabled",
                    full_page=True,
                )
                page.get_by_role("button", name="下一条", exact=True).click()
                assert page.locator(".reader-list .selected").count() == 1
                page.get_by_role("button", name="上一条", exact=True).click()
        else:
            page.get_by_role("dialog", name="信息详情").get_by_text(
                "结论依据"
            ).wait_for()
            if w == 390:
                page.screenshot(path=str(out / "reader-390.png"), animations="disabled")
            page.keyboard.press("Escape")
        assert not page.evaluate("document.documentElement.scrollWidth>innerWidth"), (
            f"feed overflow {w}"
        )
        page.get_by_role("button", name="实时", exact=True).click()
        page.get_by_role("heading", name="信息流").wait_for()
        if w <= 760:
            page.get_by_role("button", name="打开导航").click()
        page.get_by_role("link", name="订阅管理").click()
        page.locator(".subscription-grid").wait_for()
        assert not page.evaluate("document.documentElement.scrollWidth>innerWidth"), (
            f"subs overflow {w}"
        )
        if w in (1440, 390):
            page.screenshot(
                path=str(out / f"subscriptions-{w}.png"),
                animations="disabled",
                full_page=True,
            )
        page.get_by_role("button", name="新增订阅").click()
        page.get_by_role("dialog", name="添加订阅").wait_for()
        page.get_by_label("信息来源").select_option("feed")
        assert page.locator("#topic-select").input_value() == "all"
        if w in (1440, 390):
            page.screenshot(path=str(out / f"form-{w}.png"), animations="disabled")
        page.keyboard.press("Escape")
        results.append(
            {
                "viewport": f"{w}×{h}",
                "overview": "pass",
                "reader": "pass",
                "subscription_form": "pass",
                "overflow": False,
            }
        )
        page.close()
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print("page errors", errors)
    assert not errors
    browser.close()
(out / "browser-checks.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2)
)
