#!/usr/bin/env python3
"""Bot-Hosting 自动续期 (patchright 版)"""
import asyncio, os, random, re, subprocess, sys

EMAIL = os.environ.get("EMAIL", "")
PASSWORD = os.environ.get("PASSWORD", "")
IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
PROXY_SERVER = os.environ.get("PROXY_SERVER", "")

try:
    from patchright.async_api import async_playwright
except ImportError:
    print("📦 安装 patchright...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "patchright"])
    from patchright.async_api import async_playwright


async def token(page):
    try:
        v = await page.evaluate(
            "() => { try { return window.turnstile ? window.turnstile.getResponse() : '' } catch(e){ return '' } }")
        if v:
            return v
        v = await page.evaluate(
            "() => { var el=document.querySelector('input[name=\"cf-turnstile-response\"]'); return el ? el.value : '' }")
        return v or ""
    except Exception:
        return ""


async def handle_turnstile(page, label):
    print(f"🛡️ 处理 {label} Turnstile...")
    for i in range(8):
        if await token(page):
            print(f"✅ {label} Turnstile 已通过")
            return True
        coords = await page.evaluate(
            """() => {
              var el=document.querySelector('iframe[src*="challenges.cloudflare.com"]')
                    ||document.querySelector('.cf-turnstile');
              if(!el) return '';
              el.scrollIntoView({block:'center'});
              var r=el.getBoundingClientRect();
              if(r.width<10||r.height<10) return '';
              return Math.round(r.left+30)+','+Math.round(r.top+r.height/2);
            }""")
        if coords:
            x, y = [int(v) for v in str(coords).split(",")]
            print(f"🖱️ 点击 Turnstile 复选框 ({x},{y}) 第{i+1}次")
            await page.mouse.move(x + random.randint(-60, 60), y + random.randint(-30, 30), steps=12)
            await asyncio.sleep(random.uniform(0.4, 1.0))
            await page.mouse.move(x, y, steps=8)
            await asyncio.sleep(random.uniform(0.3, 0.8))
            await page.mouse.click(x, y)
            await asyncio.sleep(random.uniform(6, 10))
        else:
            diag = await page.evaluate(
                "() => location.href+' | iframes='+document.querySelectorAll('iframe').length"
                "+' | ts='+document.querySelectorAll('[class*=turnstile],[id*=turnstile]').length"
                "+' | window.turnstile='+typeof window.turnstile")
            print(f"⚠️ 未定位到 Turnstile widget [diag] {diag}")
            await asyncio.sleep(4)
    if await token(page):
        print(f"✅ {label} Turnstile 已通过")
        return True
    print(f"❌ {label} Turnstile未通过")
    return False


async def body_text(page):
    try:
        return await page.evaluate("() => document.body ? document.body.innerText : ''") or ""
    except Exception:
        return ""


def parse_expiry(text):
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日\s*到期", text)
    if m:
        return f"{m.group(1)}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"
    m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", text)
    if m:
        return f"{m.group(1)}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"
    return None


async def main():
    print("Bot-hosting 自动续期 (patchright)")
    if not EMAIL or not PASSWORD:
        print("❌ 缺少 EMAIL/PASSWORD")
        sys.exit(1)
    proxy = None
    if IS_PROXY and PROXY_SERVER:
        server = PROXY_SERVER
        if "127.0.0.1" in server:
            server = "socks5://127.0.0.1:1080"
        proxy = {"server": server}
        print(f"🔗 挂载代理: {server}")

    async with async_playwright() as pw:
        browser = None
        for label, kwargs in [
            ("chrome-headed", dict(channel="chrome", headless=False)),
            ("chromium-headed", dict(headless=False)),
            ("chrome-headless", dict(channel="chrome", headless=True)),
        ]:
            try:
                print(f"尝试启动浏览器: {label}")
                browser = await pw.chromium.launch(
                    args=["--no-sandbox", "--disable-dev-shm-usage",
                          "--window-size=1280,900", "--lang=zh-CN"],
                    proxy=proxy, **kwargs)
                print(f"✅ 浏览器启动成功: {label}")
                break
            except Exception as e:
                print(f"⚠️ {label} 启动失败: {type(e).__name__}: {str(e)[:200]}")
        if browser is None:
            print("❌ 浏览器启动全部失败")
            sys.exit(1)

        ctx = await browser.new_context(locale="zh-CN", viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()

        logged_in = False
        for attempt in range(1, 4):
            print(f"🔁 登录尝试 {attempt}/3")
            await page.goto("https://bot-hosting.net/login?redirect=/dash/billings",
                            wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(random.uniform(3, 5))
            try:
                await page.fill('input[type="email"]', EMAIL, timeout=15000)
                await asyncio.sleep(random.uniform(0.8, 1.6))
                cont = await page.query_selector('button:has-text("Continue with email")')
                if cont:
                    print("🖱️ 点击 Continue with email 进入密码步")
                    await cont.click()
                    await asyncio.sleep(random.uniform(2, 4))
                await page.fill('input[type="password"]', PASSWORD, timeout=15000)
            except Exception as e:
                diag = await page.evaluate(
                    "() => location.href+' | '+document.title+' | '+(document.body?document.body.innerText.slice(0,200):'')")
                print(f"⚠️ 登录表单未找到: {e} 页面: {diag}")
                continue
            await handle_turnstile(page, "登录")
            print("🖱️ 提交登录")
            try:
                await page.click('button[type="submit"]', timeout=10000)
            except Exception:
                await page.keyboard.press("Enter")
            await asyncio.sleep(8)
            print(f"📝 当前URL: {page.url}")
            await page.goto("https://bot-hosting.net/dash/billings",
                            wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(5)
            print(f"📝 账单页URL: {page.url}")
            btext = await body_text(page)
            print(f"📝 账单页摘要: {btext[:300]!r}")
            if "/dash/billings" in page.url and "login" not in page.url:
                logged_in = True
                break
            print("❌ 登录后未到达账单页")
        if not logged_in:
            print("❌ 登录失败")
            await browser.close()
            sys.exit(1)

        print("✅ Password 登录成功")
        text = await body_text(page)
        expiry = parse_expiry(text)
        print(f"📅 当前到期日期: {expiry}")

        cooldown = re.search(r"(\d{1,2}:\d{2}:\d{2})\s*后可续期", text)
        if cooldown:
            print(f"⏳ 续期冷却中，{cooldown.group(1)} 后可续期，无需操作")
            await browser.close()
            return

        btn = None
        for sel in ['button:has-text("续期免费套餐")', 'button:has-text("Renew free plan")']:
            el = await page.query_selector(sel)
            if el:
                btn = el
                break
        if not btn:
            print("❌ 未找到续期按钮或倒计时，状态未知")
            await browser.close()
            sys.exit(1)

        print("🖱️ 点击续期按钮")
        await btn.click()
        await asyncio.sleep(4)
        await handle_turnstile(page, "续期")
        confirm = None
        for sel in ['button:has-text("续期 4 天")', 'button:has-text("Renew")']:
            el = await page.query_selector(sel)
            if el and await el.is_enabled():
                confirm = el
                break
        if not confirm:
            print("❌ 续期确认按钮不可用（Turnstile 未通过？）")
            await browser.close()
            sys.exit(1)
        await confirm.click()
        await asyncio.sleep(8)
        text2 = await body_text(page)
        expiry2 = parse_expiry(text2)
        print(f"📅 续期后到期日期: {expiry2}")
        if expiry2 and expiry and expiry2 > expiry:
            print("🎉 续期成功")
            await browser.close()
            return
        if re.search(r"\d{1,2}:\d{2}:\d{2}\s*后可续期", text2):
            print("🎉 续期成功（已进入冷却）")
            await browser.close()
            return
        print("❌ 续期结果未确认")
        await browser.close()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
