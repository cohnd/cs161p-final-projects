"""
End-to-end test: runs real programs in a real browser.

    pip install playwright          (once; uses your installed Chrome)
    python tests/browser_test.py    [--headed]

Starts the hub server in-process, temporarily copies tests/fixtures/selftest
into projects/, and checks input(), Stop/KeyboardInterrupt, Windows paths,
tracebacks, package installs and plots.
"""
import functools
import http.server
import os
import shutil
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hubkit import paths  # noqa: E402
from hubkit.manifest import write_manifest  # noqa: E402
from hubkit.server import HubRequestHandler  # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "selftest")
FIXTURE_ID = "_selftest"


class Browser:
    def __init__(self, page, base):
        self.page, self.base = page, base

    def open(self, project):
        self.page.goto("%srun.html?p=%s" % (self.base, project))

    def text(self):
        return self.page.evaluate("() => window.pyhub ? window.pyhub.terminal.text() : ''")

    def wait_for(self, needle, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            text = self.text()
            if needle in text:
                return text
            time.sleep(0.2)
        raise AssertionError("timed out waiting for %r; terminal shows:\n%s" % (needle, self.text()))

    def type_line(self, text):
        self.page.click("#terminal")
        self.page.keyboard.type(text)
        self.page.keyboard.press("Enter")

    def choose(self, entry):
        self.page.wait_for_selector("#entry option", state="attached")
        self.page.select_option("#entry", entry)


def check(name, fn):
    started = time.time()
    fn()
    print("  ok  %-38s %.1fs" % (name, time.time() - started))


def main():
    from playwright.sync_api import sync_playwright

    dest = os.path.join(paths.PROJECTS_DIR, FIXTURE_ID)
    shutil.copytree(FIXTURE, dest, dirs_exist_ok=True)
    write_manifest()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(HubRequestHandler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://localhost:%d/" % server.server_address[1]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless="--headed" not in sys.argv)
            b = Browser(browser.new_page(viewport={"width": 1400, "height": 900}), base)

            def board():
                b.page.goto(base)
                b.page.wait_for_selector("tbody tr")
                assert b.page.locator("tbody tr").count() >= 1

            def console_example():
                b.open("_example-console")
                b.wait_for("What's your name?")
                b.type_line("Tester")
                for letter in "etaoinsrhlducmfywgpbvkxqjz":
                    text = b.wait_for("?")
                    if "Play again?" in text.splitlines()[-1]:
                        break
                    b.type_line(letter)
                b.type_line("n")
                assert "Thanks for playing, Tester" in b.wait_for("Finished")
                assert "scores.txt" in b.page.inner_text("#out-files")

            def packages_example():
                b.open("_example-packages")
                b.wait_for("Show students scoring at least:", 240)
                b.type_line("80")
                assert "Ana, Chen, Eli" in b.wait_for("Finished")
                assert b.page.locator("#plots img").count() == 1

            def input_and_stop():
                b.open(FIXTURE_ID)
                b.choose("main.py")
                b.wait_for("name?")
                b.type_line("bob")
                b.wait_for("hello bob")
                b.page.click("#stop")
                text = b.wait_for("Exited with code 3", 20)
                assert "file says: secret-data" in text and "caught ctrl-c" in text, text

            def traceback_trimmed():
                b.choose("err.py")
                text = b.wait_for("Exited with code 1", 60)
                assert "ZeroDivisionError" in text and "runpy" not in text and 'err.py", line 2' in text, text

            def gui_hint():
                b.choose("gui.py")
                assert "hint:" in b.wait_for("Exited with code 1", 60)

            def busy_loop_interrupt():
                b.choose("busy.py")
                b.wait_for("python busy.py", 60)
                time.sleep(1)
                b.page.click("#terminal")
                b.page.keyboard.press("Control+c")
                b.wait_for("Interrupted", 20)

            print("Browser tests (%s)" % base)
            for name, fn in [("class board", board), ("console example", console_example),
                             ("packages + plot", packages_example), ("input, Stop, Windows path", input_and_stop),
                             ("traceback trimmed", traceback_trimmed), ("tkinter hint", gui_hint),
                             ("Ctrl+C a busy loop", busy_loop_interrupt)]:
                check(name, fn)
            browser.close()
    finally:
        server.shutdown()
        shutil.rmtree(dest, ignore_errors=True)
        write_manifest()
    print("All browser tests passed.")


if __name__ == "__main__":
    main()
