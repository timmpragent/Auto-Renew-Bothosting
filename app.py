#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bot-Hosting 自动续期（nodriver 版）"""
import asyncio, os, re, sys, time, random, subprocess, shutil

try:
    import zendriver as uc
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "zendriver"])
    import zendriver as uc

EMAIL = os.environ.get("EMAIL") or ""
PASSWORD = os.environ.get("PASSWORD") or ""
BASE = "https://bot-hosting.net"
IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
PROXY = os.environ.get("PROXY_SERVER", "").strip() or "socks5://127.0.0.1:1080"
if PROXY.startswith("http://127.0.0.1"):
    PROXY = "socks5://127.0.0.1:1080"

if not (EMAIL and PASSWORD):
    print("未配置 EMAIL/PASSWORD"); sys.exit(1)

DATE_RE = r"(\d{4}年\d{1,2}月\d{1,2}日|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"

def unwrap(v):
    return getattr(v, "value", v)

async def token(tab):
    try:
        v = await tab.evaluate(
            "(()=>{try{if(window.turnstile&&window.turnstile.getResponse){var t=window.turnstile.getResponse();if(t)return t;}}catch(e){}"
            "var el=document.querySelector('input[name=\"cf-turnstile-response\"]');return el?(el.value||''):'';})()",
            return_by_value=True)
        v = unwrap(v)
        return v if isinstance(v, str) else ""
    except Exception:
        return ""

async def handle_turnstile(tab, tag):
    print(f"🛡️ 处理 {tag} Turnstile...")
    for i in range(1, 7):
        if await token(tab):
            print(f"✅ {tag} Turnstile已通过"); return True
        # 定位 widget 并真人式点击复选框位置
        try:
            coords = unwrap(await tab.evaluate(
                "(()=>{var els=document.querySelectorAll('iframe[src*=\"challenges.cloudflare.com\"],.cf-turnstile');"
                "for(var i=0;i<els.length;i++){var r=els[i].getBoundingClientRect();"
                "if(r.width>50&&r.height>20){els[i].scrollIntoView({block:'center'});"
                "var r2=els[i].getBoundingClientRect();return Math.round(r2.x+30)+','+Math.round(r2.y+r2.height/2);}}return '';})()",
                return_by_value=True))
        except Exception:
            coords = ""
        if coords and "," in str(coords):
            x, y = [int(v) for v in str(coords).split(",")]
            print(f"🖱️ 第 {i} 次点击 Turnstile ({x},{y})")
            try:
                await tab.mouse_move(x - random.randint(60, 140), y - random.randint(30, 80))
                await tab.sleep(random.uniform(0.4, 0.9))
                await tab.mouse_move(x, y)
                await tab.sleep(random.uniform(0.3, 0.7))
                await tab.mouse_click(x, y)
            except Exception as e:
                print(f"⚠️ 鼠标点击失败: {e}")
                try:
                    el = await tab.select('iframe[src*="challenges.cloudflare.com"]', timeout=3)
                    await el.mouse_click()
                except Exception:
                    pass
        else:
            print("⚠️ 未定位到 Turnstile widget，等待加载")
            try:
                diag = unwrap(await tab.evaluate(
                    "location.href+' | '+document.title+' | iframes='+document.querySelectorAll('iframe').length"
                    "+' | ts='+document.querySelectorAll('[class*=turnstile],[id*=turnstile],input[name=\"cf-turnstile-response\"]').length"
                    "+' | window.turnstile='+typeof window.turnstile"
                    "+' | body='+(document.body?document.body.innerText.slice(0,160):'')",
                    return_by_value=True))
                print(f"   [diag] {diag}")
            except Exception as e:
                print(f"   [diag] 失败: {e}")
            try:
                info = unwrap(await tab.evaluate(
                    "(()=>{var els=document.querySelectorAll('[class*=turnstile],[id*=turnstile],input[name=\"cf-turnstile-response\"]');"
                    "var out=[];for(var i=0;i<els.length;i++){var r=els[i].getBoundingClientRect();"
                    "out.push(els[i].tagName+' class='+(els[i].className||'')+' id='+(els[i].id||'')+' '+Math.round(r.width)+'x'+Math.round(r.height)"
                    "+' sitekey='+(els[i].getAttribute('data-sitekey')||''));}return out.join(' ; ');})()",
                    return_by_value=True))
                print(f"   [diag-el] {info}")
                await tab.evaluate("try{window.turnstile&&window.turnstile.execute&&window.turnstile.execute()}catch(e){}")
                print("   [diag] 已调用 turnstile.execute()")
                rendered = unwrap(await tab.evaluate(
                    "(()=>{if(window.__ts_rendered)return 'already';"
                    "var d=document.createElement('div');d.id='manual-ts';"
                    "d.style.cssText='position:fixed;left:20px;top:20px;z-index:999999;background:#fff;padding:10px;width:320px;height:80px;min-height:65px';"
                    "document.body.appendChild(d);window.__ts_token='';"
                    "try{window.__ts_id=window.turnstile.render('#manual-ts',{sitekey:'0x4AAAAAADQmbqPdInKayDXc',"
                    "appearance:'always',execution:'render',callback:function(t){window.__ts_token=t;},'error-callback':function(c){window.__ts_err=c;},'expired-callback':function(){window.__ts_err='expired';}});window.__ts_rendered=true;try{window.turnstile.execute(window.__ts_id);}catch(e){}return 'rendered+execute '+window.__ts_id;}"
                    "catch(e){return 'err '+e}})()",
                    return_by_value=True))
                print(f"   [diag] 手动渲染: {rendered}")
                err = unwrap(await tab.evaluate("window.__ts_err||''", return_by_value=True))
                if err:
                    print(f"   [diag] Turnstile 错误码: {err}")
            except Exception as e:
                print(f"   [diag-el] 失败: {e}")
            try:
                el = await tab.select('iframe[src*="challenges.cloudflare.com"]', timeout=3)
                if el:
                    print("🖱️ 直接点击 Turnstile iframe 元素")
                    await el.mouse_click()
            except Exception:
                pass
        for _ in range(8):
            await tab.sleep(2)
            extra = unwrap(await tab.evaluate("window.__ts_token||''", return_by_value=True))
            if extra:
                print(f"✅ {label} Turnstile 已通过（手动渲染）")
                return True
            if await token(tab):
                print(f"✅ {tag} Turnstile已通过"); return True
    print(f"❌ {tag} Turnstile未通过")
    return bool(await token(tab))

async def expiry(tab):
    try:
        text = unwrap(await tab.evaluate("document.body.innerText", return_by_value=True)) or ""
    except Exception:
        text = ""
    m = re.search(DATE_RE + r"\s*到期", text) or re.search(r"到期\s*[:\-]?\s*" + DATE_RE, text)
    return (m.group(1) if m else None), text

async def main():
    print("Bot-hosting 自动续期 (zendriver)")
    args = ["--window-size=1366,900", "--lang=zh-CN", "--no-sandbox", "--disable-dev-shm-usage"]
    if IS_PROXY:
        print(f"🔗 挂载代理: {PROXY}")
        args.append(f"--proxy-server={PROXY}")
    else:
        print("🌐 未使用代理（直连）")
    exe = shutil.which("google-chrome") or shutil.which("google-chrome-stable") or shutil.which("chromium") or shutil.which("chromium-browser")
    print(f"Chrome 路径: {exe}")
    try:
        print(subprocess.check_output([exe, "--version"], text=True).strip())
    except Exception as e:
        print(f"Chrome 版本获取失败: {e}")
    browser = None
    import tempfile
    for label, kwargs in [
        ("headed", dict(headless=False, browser_args=args, no_sandbox=True, browser_executable_path=exe)),
        ("headless", dict(headless=True, browser_args=args, no_sandbox=True, browser_executable_path=exe)),
    ]:
        for i in range(1, 4):
            try:
                print(f"尝试启动浏览器: {label} 第{i}次")
                browser = await uc.start(user_data_dir=tempfile.mkdtemp(prefix="bh-chrome-"), **kwargs)
                print(f"✅ 浏览器启动成功: {label}")
                break
            except Exception as e:
                print(f"⚠️ {label} 第{i}次启动失败: {type(e).__name__}: {str(e)[:200]}")
                await asyncio.sleep(3)
        if browser is not None:
            break
    if browser is None:
        print("❌ 浏览器启动全部失败"); sys.exit(1)
    try:
        tab = await browser.get(f"{BASE}/login")
        login_ok = False
        for attempt in range(1, 4):
            print(f"🔁 登录尝试 {attempt}/3")
            await tab.get(f"{BASE}/login")
            await tab.sleep(4)
            try:
                btn = await tab.select('button[type="submit"]', timeout=10)
                await btn.mouse_click()
            except Exception:
                pass
            print("⏳ 点击 Continue 后等待 12 秒让 Turnstile 渲染")
            await tab.sleep(12)
            d = unwrap(await tab.evaluate(
                "'iframes='+document.querySelectorAll('iframe').length+' ts='+typeof window.turnstile",
                return_by_value=True))
            print(f"   [diag-after-continue] {d}")
            coords = unwrap(await tab.evaluate(
                "(()=>{var els=document.querySelectorAll('button,a,[role=button],div,span');var best=null;"
                "for(var i=0;i<els.length;i++){var t=(els[i].innerText||'').trim();"
                "if(t==='Sign in with email'||t==='Continue with email'){best=els[i];break;}}"
                "if(!best)return '';"
                "best.scrollIntoView({block:'center'});var r=best.getBoundingClientRect();"
                "return Math.round(r.left+r.width/2)+','+Math.round(r.top+r.height/2)+','+best.tagName;})()",
                return_by_value=True))
            print(f"🖱️ Sign in with email 入口坐标: {coords}")
            hit = unwrap(await tab.evaluate(
                "(()=>{var e=document.elementFromPoint(683,544);"
                "return 'dpr='+window.devicePixelRatio+' vw='+window.innerWidth+'x'+window.innerHeight"
                "+' hit='+(e?e.tagName+' '+(e.innerText||'').slice(0,40):'none')"
                "+' inputs='+document.querySelectorAll('input').length;})()",
                return_by_value=True))
            print(f"   [diag-hit] {hit}")
            inputs_info = unwrap(await tab.evaluate(
                "(()=>{var out=[];var els=document.querySelectorAll('input');"
                "for(var i=0;i<els.length;i++){var r=els[i].getBoundingClientRect();"
                "out.push(els[i].type+'/'+(els[i].name||'')+' '+Math.round(r.width)+'x'+Math.round(r.height)"
                "+' vis='+getComputedStyle(els[i]).visibility+' disp='+getComputedStyle(els[i]).display);}"
                "var btns=document.querySelectorAll('button');var bo=[];"
                "for(var i=0;i<btns.length;i++){bo.push((btns[i].innerText||'').trim().slice(0,30)+' dis='+btns[i].disabled);}"
                "return out.join(' ; ')+' || buttons: '+bo.join(' ; ');})()",
                return_by_value=True))
            print(f"   [diag-inputs] {inputs_info}")
            try:
                el = await tab.find("Sign in with email", timeout=5)
                if el:
                    await el.click()
                    print("🖱️ 已用元素 click 点入口")
                    await tab.sleep(random.uniform(2, 4))
            except Exception as e:
                print(f"⚠️ 元素 click 失败: {e}")
            if coords:
                cx, cy = [int(v) for v in str(coords).split(",")[:2]]
                try:
                    await tab.mouse_move(cx + random.randint(-40, 40), cy + random.randint(-20, 20))
                    await tab.sleep(random.uniform(0.4, 0.9))
                    await tab.mouse_click(cx, cy)
                    print("🖱️ 已真实鼠标点击入口")
                except Exception as e:
                    print(f"⚠️ 真实鼠标点击失败: {e}")
            await tab.sleep(random.uniform(2, 4))
            email_el = None
            for _ in range(10):
                email_el = await tab.select('input[type="email"]', timeout=3)
                if email_el:
                    break
                await tab.sleep(2)
            if not email_el:
                diag = unwrap(await tab.evaluate("location.href+' | '+document.title", return_by_value=True))
                print(f"⚠️ 邮箱框未找到 页面: {diag}")
                await tab.sleep(5)
                continue
            await email_el.click()
            await email_el.send_keys(EMAIL)
            await tab.sleep(random.uniform(0.8, 1.6))
            clicked = unwrap(await tab.evaluate(
                "(()=>{var bs=document.querySelectorAll('button');"
                "for(var i=0;i<bs.length;i++){if(bs[i].innerText.includes('Continue with email')||bs[i].innerText.includes('Sign in with email')){bs[i].click();return 'clicked';}}"
                "return 'not-found';})()", return_by_value=True))
            print(f"🖱️ Continue with email: {clicked}")
            await tab.sleep(random.uniform(2, 4))
            pw_el = None
            for _ in range(10):
                pw_el = await tab.select('input[type="password"]', timeout=3)
                if pw_el:
                    break
                await tab.sleep(2)
            if not pw_el:
                diag = unwrap(await tab.evaluate(
                    "location.href+' | '+(document.body?document.body.innerText.slice(0,200):'')", return_by_value=True))
                print(f"⚠️ 密码框未找到 页面: {diag}")
                await tab.sleep(5)
                continue
            await pw_el.click()
            await pw_el.send_keys(PASSWORD)
            await tab.sleep(random.uniform(1.5, 3))
            if not await handle_turnstile(tab, "登录"):
                print("⚠️ Turnstile 未拿到 token，仍提交登录试一次（可能是隐形验证，提交时触发）")
            btn = await tab.select('button[type="submit"]', timeout=10)
            await btn.mouse_click()
            print("🖱️ 提交登录")
            await tab.sleep(7)
            await tab.get(f"{BASE}/dash/billings")
            await tab.sleep(4)
            url = unwrap(await tab.evaluate("location.href", return_by_value=True))
            print(f"📝 当前URL: {url}")
            if url and "/dash/billings" in url and "/login" not in url:
                login_ok = True
                print("✅ 登录成功，到达账单页")
                break
            print("❌ 登录后未到达账单页")
            await tab.sleep(5)
        if not login_ok:
            print("❌ 登录失败"); sys.exit(1)

        cur, text = await expiry(tab)
        print(f"📅 当前到期日期: {cur}")
        m = re.search(r"(\d{1,2}:\d{2}:\d{2})\s*后可续期", text)
        if m:
            print(f"⏳ 续期冷却中: {m.group(1)} 后可续期"); return

        # 点续期按钮
        clicked = False
        for sel_text in ("续期免费套餐", "Renew free plan"):
            try:
                el = await tab.find(sel_text, best_match=True, timeout=5)
                await el.mouse_click(); clicked = True
                print(f"🔄 点击续期按钮: {sel_text}"); break
            except Exception:
                continue
        if not clicked:
            print("❌ 未找到续期按钮"); sys.exit(1)
        await tab.sleep(6)
        if not await handle_turnstile(tab, "续期弹窗"):
            print("❌ 弹窗 Turnstile 未通过"); sys.exit(1)
        await tab.sleep(2)
        done = False
        for sel_text in ("续期 4 天", "Renew 4 days", "Renew"):
            try:
                el = await tab.find(sel_text, best_match=True, timeout=5)
                await el.mouse_click(); done = True
                print(f"✅ 点击确认续期: {sel_text}"); break
            except Exception:
                continue
        if not done:
            print("❌ 未找到确认续期按钮"); sys.exit(1)
        await tab.sleep(6)
        await tab.get(f"{BASE}/dash/billings")
        await tab.sleep(4)
        new, text2 = await expiry(tab)
        print(f"📅 新到期日期: {new}")
        m2 = re.search(r"(\d{1,2}:\d{2}:\d{2})\s*后可续期", text2)
        if (new and cur and new != cur) or m2:
            print("✅ 续期成功")
        else:
            print("⚠️ 续期结果未知，到期日期未变化"); sys.exit(1)
    finally:
        try:
            browser.stop()
        except Exception:
            pass

if __name__ == "__main__":
    asyncio.run(main())
