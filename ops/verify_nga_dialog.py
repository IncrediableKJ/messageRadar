"""Browser regression for the authorization UI, using only synthetic NGA states.

The Web server is real and local. The browser never calls NGA: the state/session
API responses are intercepted for this isolated UI test.
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            executable_path="/usr/bin/chromium", headless=True, chromium_sandbox=True
        )
        for width, height in [(1440, 900), (390, 844)]:
            context = await browser.new_context(viewport={"width": width, "height": height})
            page = await context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            fixture = {"state": "login_required", "interactive": False}
            counts = {"status": 0, "check": 0, "authorize": 0}
            delayed = asyncio.Event()
            release = asyncio.Event()
            delay_next = False

            async def state_route(route):
                resp = await route.fetch()
                payload = await resp.json()
                payload["nga_session"] = {"state": "login_required", "interactive": False}
                await route.fulfill(response=resp, json=payload)

            async def session_route(route):
                action = route.request.post_data_json["action"]
                counts[action] += 1
                if action == "status":
                    if delay_next:
                        delayed.set()
                        await release.wait()
                    await route.fulfill(json=dict(fixture))
                elif action == "check":
                    await route.fulfill(status=409, json={"error": "来源需要登录授权"})
                else:
                    await route.fulfill(json=dict(fixture))

            await page.route("**/api/state?*", state_route)
            await page.route("**/api/nga/session", session_route)
            await page.goto("http://127.0.0.1:3000/#subscriptions")
            await page.locator("#key").fill((ROOT / "var/web-access.key").read_text().strip())
            await page.get_by_role("button", name="进入工作台").click()
            await page.get_by_role("button", name="连接 NGA", exact=True).click()
            dialog = page.get_by_role("dialog", name="NGA 授权管理")
            await dialog.wait_for()
            await dialog.get_by_text("唯一登录入口：云端桌面").wait_for()
            assert counts["authorize"] == 0
            assert await dialog.get_by_role("button", name="一键授权").count() == 0
            await page.evaluate("window.originalDialog = document.querySelector('#modal .dialog')")
            fixture.update(state="busy")
            await page.wait_for_timeout(3000)
            assert await dialog.get_by_text("唯一登录入口：云端桌面").is_visible()
            fixture.update(state="login_pending", interactive=True, login_started_at=111,
                           login_finished_hint=True)
            await dialog.get_by_text("等待官方登录", exact=True).wait_for()
            await dialog.get_by_text("自动确认未完成。请在登录后手动检查连接。").wait_for()
            await page.wait_for_timeout(5500)
            assert counts["check"] == 1, counts
            assert counts["authorize"] == 0, counts
            assert await page.locator("#toasts .toast").count() == 0
            assert await page.evaluate("window.originalDialog === document.querySelector('#modal .dialog')")
            # A late status response must not reopen the dialog or update a new one.
            delay_next = True
            await asyncio.wait_for(delayed.wait(), timeout=5)
            await page.keyboard.press("Escape")
            await dialog.wait_for(state="hidden")
            release.set()
            await page.wait_for_timeout(3000)
            assert await dialog.count() == 0
            stopped = counts["status"]
            await page.wait_for_timeout(3000)
            assert counts["status"] == stopped, counts
            assert not errors, errors
            await context.close()
            print(f"{width}×{height}: 单一弹窗、无自动提示、自动确认仅一次、关闭停止轮询，全部通过")
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
