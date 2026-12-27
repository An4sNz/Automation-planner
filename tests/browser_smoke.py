"""Run with python3 tests/browser_smoke.py using installed Playwright and Chromium."""
import csv
import shutil
import subprocess
import tempfile
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class PlannerSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        site = tempfile.TemporaryDirectory()
        cls.addClassCleanup(site.cleanup)
        for name in ("automation-planner.html", "planner-model.js"):
            shutil.copy(root / name, site.name)
        handler = partial(SimpleHTTPRequestHandler, directory=site.name)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.addClassCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}/automation-planner.html"
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        chromium = shutil.which("chromium")
        if not chromium:
            raise RuntimeError("Browser smoke tests require chromium on PATH")
        cls.browser = playwright.chromium.launch(executable_path=chromium)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = p = self.browser.new_page()
        self.addCleanup(p.close)
        p.set_default_timeout(4000)
        self.errors = []
        p.on("pageerror", lambda error: self.errors.append(str(error)))
        p.goto(self.url)
        p.wait_for_selector("#tb tr")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_keyboard_and_priority(self):
        p = self.page
        p.get_by_role("tab", name="Prioritize").focus()
        for key, name in [("ArrowLeft", "Roadmap"), ("Home", "Prioritize"),
                          ("ArrowRight", "ROI model"), ("End", "Roadmap"),
                          ("ArrowRight", "Prioritize")]:
            p.keyboard.press(key)
            self.assertEqual(p.locator(":focus").inner_text(), name)
            self.assertEqual(p.get_by_role("tabpanel", name=name).count(), 1)
            selected = p.get_by_role("tab", selected=True)
            self.assertEqual(selected.inner_text(), name)
            self.assertEqual(p.locator('[role=tab][tabindex="0"]').count(), 1)
            self.assertEqual(selected.get_attribute("aria-controls"),
                             p.get_by_role("tabpanel").get_attribute("id"))
        p.keyboard.press("Tab")
        self.assertEqual(p.locator(":focus").get_attribute("role"), "tabpanel")
        p.keyboard.press("Shift+Tab")
        self.assertEqual(p.locator(":focus").inner_text(), "Prioritize")
        p.focus("#add")
        p.keyboard.press("Enter")
        self.assertEqual(p.locator(":focus").input_value(), "New process")
        p.keyboard.type("Review invoices")
        for field, value in [("Value", "5"), ("Feasibility", "5"), ("Risk", "1")]:
            p.get_by_role("spinbutton", name=f"{field}, row 9, Review invoices").fill(value)
        p.click("#sort")
        self.assertEqual(p.inner_text("#s0"), "100")
        remove = p.get_by_role("button", name="Remove, row 1, Review invoices")
        remove.press("Space")
        self.assertEqual(p.locator("#tb tr").count(), 8)
        self.assertEqual(p.locator(":focus").inner_text(), "Remove")

    def test_roi_and_empty_selection(self):
        p = self.page
        p.click("#tab2")
        self.assertIn("$42,000", p.inner_text("#kp"))
        p.fill("#rate", "40")
        self.assertIn("$84,000", p.inner_text("#kp"))
        self.assertIn("$81,000", p.inner_text("#kp"))
        p.locator("#p2 summary").click()
        self.assertEqual(p.locator("#cash li").last.inner_text(), "$67,000")
        p.click("#tab1")
        for pilot in p.get_by_role("checkbox").all():
            pilot.uncheck()
        p.click("#tab2")
        self.assertTrue(p.is_visible("#empty"))
        self.assertIn("No payback", p.inner_text("#kp"))
        self.assertIn("N/A", p.inner_text("#kp"))

    def test_editing_accessible_name(self):
        p = self.page
        field = p.get_by_role("textbox", name="Process, row 1", exact=True)
        field.fill("Invoices")
        self.assertEqual(field.input_value(), "Invoices")
        self.assertEqual(p.get_by_role("checkbox", name="Pilot, row 1, Invoices").count(), 1)

    def test_save_limits_and_cancel(self):
        p = self.page
        p.fill("#scenarioName", "  Budget  ")
        for key, limit in [("n", 200), ("d", 100)]:
            field = p.locator(f'#tb input[data-k="{key}"]').first
            field.fill("X" * (limit + 1))
            self.assertEqual(len(field.input_value()), limit)
        p.click("#save")
        self.assertEqual(p.input_value("#scenarioName"), "Budget")
        self.assertEqual(p.input_value("#scenarioList"), "Budget")
        p.fill("#wv", "70")
        for action in ("#save", "#load"):
            p.once("dialog", lambda dialog: dialog.dismiss())
            p.click(action)
        self.assertEqual(p.input_value("#wv"), "70")
        p.once("dialog", lambda dialog: dialog.accept())
        p.click("#load")
        self.assertEqual(p.input_value("#wv"), "40")

    def test_save_reload_and_export(self):
        p = self.page
        p.fill("#scenarioName", "=Review")
        p.locator('#tb input[data-k="n"]').first.fill('Bills, "June"')
        p.click("#tab2")
        p.fill("#rate", "40")
        p.click("#save")
        p.reload()
        p.select_option("#scenarioList", value="=Review")
        p.once("dialog", lambda dialog: dialog.accept())
        p.click("#load")
        self.assertEqual(p.input_value("#rate"), "40")
        self.assertEqual(p.input_value('#tb input[data-k="n"]'), 'Bills, "June"')
        with p.expect_download() as download:
            p.click("#csv")
        with download.value.path().open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        self.assertIn(["Scenario", "'=Review"], rows)
        self.assertIn(["Gross annual benefit", "84000"], rows)
        self.assertIn('Bills, "June"', [row[0] for row in rows if row])
        p.evaluate("window.print = () => { window.printRequested = true }")
        p.click("#pdf")
        self.assertTrue(p.evaluate("window.printRequested"))
        p.emulate_media(media="print")
        self.assertTrue(p.is_visible("#report"))
        self.assertIn("84000", p.inner_text("#report"))
        pdf = p.pdf()
        self.assertTrue(pdf.startswith(b"%PDF"))
        if shutil.which("pdftotext"):
            text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf)
            self.assertIn(b"=Review", text)

    def test_narrow_layout(self):
        p = self.page
        p.set_viewport_size({"width": 360, "height": 800})
        p.locator("summary").first.click()
        for tab in p.get_by_role("tab").all():
            tab.click()
            self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), 360)


if __name__ == "__main__":
    unittest.main(verbosity=2)
