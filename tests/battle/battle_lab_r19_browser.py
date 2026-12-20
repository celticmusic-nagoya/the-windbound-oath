"""R19 browser QA: actual standalone candidate, local file only. No install or policy bypass."""
import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "dev/battle-lab-r18-standalone.html"
digest = hashlib.sha256(FILE.read_bytes()).hexdigest()
results = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for label, size, mobile in [
        ("desktop", {"width": 1280, "height": 800}, False),
        ("mobile-emulation", {"width": 390, "height": 844}, True),
    ]:
        context = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            page.goto(FILE.as_uri(), wait_until="domcontentloaded", timeout=15000)
            expect(page.locator("#party .unit")).to_have_count(4)
            expect(page.locator("#enemy .unit")).to_have_count(2)
            for actor, skill, target in [
                ("エイダン", "guard", "aidan"),
                ("フィオナ", "fiona.windbloom", "e2"),
                ("リアム", "attack", "e1"),
                ("セレナ", "dancer.inspire", ""),
            ]:
                expect(page.locator("#actor")).to_contain_text(actor)
                page.locator("#skill").select_option(skill)
                page.locator("#target").select_option(target)
                page.locator("#choose").click()
            observed = []
            for _ in range(12):
                if not page.locator("#challenge").is_visible():
                    break
                observed.append(page.locator("#mode").inner_text())
                if mobile:
                    page.locator("#skip").tap()
                else:
                    page.locator("#skip").click()
            assert any("魔力増幅" in x for x in observed), observed
            assert any("リズム入力" in x for x in observed), observed
            assert any("ウィークショット" in x for x in observed), observed
            expect(page.locator("#state")).to_contain_text("ROUND")
            page.locator("#reset").click()
            expect(page.locator("#actor")).to_contain_text("エイダン")
            expect(page.locator("#challenge")).to_be_hidden()
            assert not errors, errors
            results.append({"device": label, "status": "PASS", "observed": observed})
        except Exception as e:
            results.append({"device": label, "status": "FAIL", "error": str(e), "pageerrors": errors})
        finally:
            context.close()
    browser.close()
print(json.dumps({"sha256": digest, "results": results, "android-real": "NOT_RUN"}, ensure_ascii=False))
sys.exit(0 if len(results) == 2 and all(x["status"] == "PASS" for x in results) else 1)
