"""Disposable browser integration plus read-only inspection of the Frontier review."""

import owner, threading, sys, tempfile, smoke, operations
from pathlib import Path as P
from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer
import tasks


def run():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        folder = P(tmp)
        db = folder / "temp.db"
        operations.copy_db(owner.DB, db)
        owner.DB = db
        owner.PORT = 18765
        owner.URL = "http://127.0.0.1:18765"
        server = ThreadingHTTPServer(("127.0.0.1", 18765), owner.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="msedge", headless=True)
        p = browser.new_page(viewport=dict(width=1440, height=990))
        p.set_default_timeout(25000)
        p.on("pageerror", lambda e: print("UI", e.message))

        def click(id):
            p.locator("#" + id).click()

        def fill(id, text):
            p.locator("#" + id).fill(text)

        def wait(s):
            for i in range(90):
                if p.evaluate(s):
                    return
                p.wait_for_timeout(100)
            raise AssertionError(s)

        try:
            p.goto(owner.URL + "/#" + owner.TOKEN)
            p.wait_for_selector("#profileSave")
            assert p.locator("[name=game]:checked").count() == 0
            p.screenshot(path="records08/welcome.png", full_page=True)
            p.locator('[data-brand="Kit"]').click()
            fill("person", "Test Owner")
            fill("prefs", "Compare footage first")
            p.check("#share")
            p.locator('[value="frontier"][name=game]').check()
            click("profileSave")
            p.wait_for_selector("#open0")
            p.reload()
            p.wait_for_selector("#open0")
            assert p.locator(".game").count() == 1
            p.screenshot(path="records08/home.png")
            click("open0")
            wait(
                "document.querySelector('#after')?.readyState>=2 && document.querySelector('#before')?.readyState>=2"
            )
            p.wait_for_timeout(500)
            print(
                "clocks",
                p.eval_on_selector_all(
                    "video", "vs=>vs.map(v=>[v.currentTime,v.duration,v.videoWidth])"
                ),
            )
            p.screenshot(path="records08/window.png")
            click("dry")
            click("flow")
            click("reveal")
            click("pair")
            wait(
                "document.querySelector('#after').currentTime>4.5 && !document.querySelector('#after').paused"
            )
            for n in ["1", "2", "3", "0"]:
                p.select_option("#which", n)
                wait("document.querySelector('#after')?.readyState>=2")
            click("launch")
            p.locator(".close").click()
            p.locator('[data-page="corrections"]').click()
            p.get_by_text("Applied changes").wait_for()
            p.locator("summary").first.click()
            p.screenshot(path="records08/corrections.png")
            click("map")
            click("new")
            root = folder / "blank"
            root.mkdir()
            fill("name", "Fixture")
            fill("idea", "Inspect a marker")
            click("nextStep")
            fill("experience", "Recognize it")
            click("suspend")
            p.wait_for_selector("#resumeSetup")
            p.reload()
            click("resumeSetup")
            assert p.input_value("#experience") == "Recognize it"
            fill("endpoint", "End")
            fill("bound", "One")
            fill("milestone", "First marker")
            click("nextStep")
            fill("folders", "ResearchNotes = Interviews")
            fill("root", str(root))
            click("nextStep")
            p.wait_for_selector("#key")
            assert not list(root.iterdir())
            click("nextStep")
            click("laterCheck")
            assert (root / "game.json").is_file() and (root / "ResearchNotes").is_dir()
            click("adopt")
            other = folder / "demo"
            other.mkdir()
            (other / "AGENTS.md").write_text("Local instruction\n")
            fill("root", str(other))
            click("nextStep")
            fill("role0", "Owner correction")
            click("nextStep")
            fill("milestone", "First")
            click("nextStep")
            fill("key", "adopted")
            click("nextStep")
            click("firstCheck")
            p.wait_for_selector("#fix0")
            p.screenshot(path="records08/check.png")
            click("later0")
            fill("why", "Test decline")
            click("saveChoice")
            click("undoChoice0")
            click("saveChoice")
            click("fix0")
            click("noFix")
            assert (other / "AGENTS.md").read_text() == "Local instruction\n"
            click("fix0")
            click("confirmFix")
            click("history")
            p.get_by_text("Applied changes").wait_for()
            assert (
                (other / "AGENTS.md")
                .read_text(encoding="utf8")
                .startswith("Local instruction")
            )
            p.locator("summary").first.click()
            click("undo0")
            click("confirmUndo")
            p.get_by_text("Rolled back", exact=True).first.wait_for()
            assert (other / "AGENTS.md").read_text() == "Local instruction\n"
            p.locator('[data-page="review"]').click()
            click("start")
            ref = other / "reference.txt"
            ref.write_text("original")
            fill("intent", "Fixture only")
            fill("refs", str(ref))
            click("begin")
            p.get_by_text("No interpretation submitted yet.").wait_for()
            key = "adopted"
            t = tasks.execute(db, "task", key)["tasks"][0]["task"]

            def do(a, **kw):
                return tasks.execute(db, a, key, t, data=kw, owner=True)["id"]

            proposal = do(
                "task-plan",
                behavior="Inspect file",
                system="fixture",
                feedback="Read text",
                judge="Text",
                visual=False,
                scope="detail",
            )
            do(
                "task-decide",
                proposal=proposal,
                verdict="approve",
                reason="fixture",
                ack_change=False,
            )
            do(
                "task-pass",
                proposal=proposal,
                build="fixture",
                scene="temp",
                mode="headless",
                changes=[],
                launch="fixture",
                artifacts=[dict(path=str(ref), kind="log")],
            )
            p.reload()
            fill("words", "Fixture round trip")
            fill("moment", "2 s")
            click("save")
            p.get_by_text("Feedback · Fixture round trip", exact=False).first.wait_for()
            switched = ref.rename(other / "moved.txt")
            owner.picker = lambda folder: str(switched)
            p.reload()
            click("link0")
            p.get_by_text("moved.txt", exact=False).first.wait_for()
            r = smoke.data(
                smoke.exchange(
                    [sys.executable, "workbench.py", "--db", str(db)],
                    [smoke.call("open_task", project=key, task=t)],
                )[0]
            )
            assert (
                r["records"][0]["refs"][0]["original_path"] == str(ref)
                and r["first"] == "Fixture round trip"
            )
            print(
                "PASS Edge controls, both projects, reviewed update, rollback, disposable feedback, relink, fresh MCP"
            )
        except Exception:
            print(p.locator("body").inner_text()[-530:])
            raise
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    run()
