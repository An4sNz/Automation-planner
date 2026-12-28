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
        p.get_by_text("Monthly cash position in USD", exact=True).click()
        self.assertEqual(p.locator("#cash li").last.inner_text(), "$67,000")
        p.click("#tab1")
        for pilot in p.get_by_role("checkbox").all():
            pilot.uncheck()
        p.click("#tab2")
        self.assertTrue(p.is_visible("#empty"))
        self.assertEqual(p.locator("#costs dd").all_text_contents(), ["$0"] * 3)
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

    def test_investment_keyboard_edits(self):
        p = self.page
        p.get_by_role("tab", name="ROI model").press("Enter")
        costs = p.locator("#costs dd")
        self.assertEqual(costs.all_text_contents(),
                         ["$6,000", "$3,500", "$2,500", "$12,000", "$2,000", "$14,000"])
        p.get_by_role("button", name="Edit build costs in Prioritize").press("Enter")
        self.assertEqual(p.locator(":focus").get_attribute("data-k"), "c")
        p.keyboard.press("Control+a")
        p.keyboard.type("6700")
        p.get_by_role("checkbox", name="Pilot, row 2, Bank reconciliation").press("Space")
        p.click("#tab2")
        p.fill("#trn", "500")
        p.fill("#lic", "6000")
        self.assertEqual(costs.all_text_contents(), ["$6,700", "$2,500", "$9,200", "$500", "$9,700"])
        self.assertNotIn("Bank reconciliation", p.inner_text("#costs"))
        self.assertIn("$9,700", p.inner_text("#kp"))
        # Invoice processing and onboarding remain selected.
        gross = (150 + 40) * 70 // 100 * 12 * 20
        self.assertIn(f"${gross - 6000:,}", p.inner_text("#kp"))
        self.assertIn("4.5 months", p.inner_text("#kp"))
        self.assertIn("246%", p.inner_text("#kp"))

    def test_existing_scenario_and_cost_exports(self):
        p = self.page
        key = "automation-planner.scenarios.v1"
        scenario = dict(name="Legacy", inputs=dict(wv=40, wf=35, wr=25, rate=20,
                        auto=50, lic=120, trn=200), processes=[
            dict(n="<Invoices>", d="Finance", h=50, v=5, f=3, r=1, c=720.25, on=True),
            dict(n="Skipped", d="IT", h=45, v=2, f=2, r=4, c=555, on=False)])
        p.evaluate("([k,s]) => localStorage.setItem(k, JSON.stringify([s]))", [key, scenario])
        p.reload()
        p.select_option("#scenarioList", value="Legacy")
        p.once("dialog", lambda dialog: dialog.accept())
        p.click("#load")
        p.click("#tab2")
        self.assertIn("<Invoices>", p.inner_text("#costs"))
        self.assertEqual(p.locator("#costs dd").last.inner_text(), "$920.25")
        self.assertEqual(p.evaluate("k => JSON.parse(localStorage.getItem(k))", key), [scenario])
        with p.expect_download() as download:
            p.click("#csv")
        with download.value.path().open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        for row in [["Build 1 · <Invoices> (Finance)", "720.25"],
                    ["Selected build subtotal", "720.25"],
                    ["One-time investment", "920.25"], ["Three-year cost", "1280.25"]]:
            self.assertIn(row, rows)
        p.evaluate("window.print = () => {}")
        p.click("#pdf")
        p.emulate_media(media="print")
        self.assertIn("Build 1 · <Invoices>", p.inner_text("#report"))
        self.assertIn("920.25", p.inner_text("#report"))
        if shutil.which("pdftotext"):
            text = subprocess.check_output(["pdftotext", "-", "-"], input=p.pdf())
            self.assertIn(b"920.25", text)

    def test_literal_names_mobile_and_print_refresh(self):
        p = self.page
        p.set_viewport_size({"width": 360, "height": 800})
        name = '=1+1, "<b>literal</b>"'.ljust(200, "x")
        p.locator('[data-k="n"]').first.fill(name)
        build = p.locator('[data-k="c"]').first
        build.fill("100.005")
        self.assertTrue(build.evaluate("e => e.validity.valid"))
        p.click("#tab3")
        self.assertEqual(p.locator("#sl li b").first.text_content(), name)
        p.click("#tab2")
        self.assertIn(name, p.inner_text("#costs"))
        amount = p.locator("#costs dd").first
        self.assertEqual(amount.inner_text(), "$100.01")
        self.assertGreater(amount.bounding_box()["width"], 45)
        self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), 360)
        with p.expect_download() as download:
            p.click("#csv")
        with download.value.path().open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        self.assertIn("'" + name, [row[0] for row in rows if row])
        self.assertIn([f"Build 1 · {name} (Finance)", "100.005"], rows)
        p.evaluate("window.print = () => {}")
        p.click("#pdf")
        self.assertEqual(p.locator("#report b").count(), 0)
        self.assertIn(name, p.locator("#report").text_content())
        line = p.locator("#report tr").filter(has_text="Build 1 ·")
        self.assertEqual(line.locator("td").last.text_content(), "100.01")
        p.fill("#trn", "500")
        p.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        total = p.locator("#report tr").filter(has_text="One-time investment")
        self.assertEqual(total.locator("td").last.text_content(), "6600.01")

    def test_mobile_score_and_pilot(self):
        p = self.page
        p.set_viewport_size({"width": 360, "height": 800})
        editor = p.locator("#p1 .scroll")
        for row in p.locator("#tb tr").all():
            score = row.locator(".sc")
            pilot = row.get_by_role("checkbox")
            self.assertTrue(score.inner_text().isdigit())
            for control in (score, pilot):
                box = control.bounding_box()
                self.assertGreaterEqual(box["x"], 0)
                self.assertLessEqual(box["x"] + box["width"], 360)
        self.assertEqual(p.inner_text("#s0"), "88")
        p.locator('[data-k="c"]').first.focus()
        p.keyboard.press("Tab")
        pilot = p.get_by_role("checkbox", name="Pilot, row 1, Invoice processing")
        self.assertTrue(pilot.evaluate("e => e === document.activeElement"))
        self.assertEqual(editor.evaluate("e => e.scrollLeft"), 0)
        self.assertEqual(pilot.get_attribute("aria-describedby"), "scoreLabel s0")
        self.assertEqual(p.locator("#scoreLabel").text_content(), "Priority score out of 100")
        p.keyboard.press("Space")
        self.assertFalse(pilot.is_checked())
        p.click("#tab2")
        self.assertEqual(p.locator("#costs dd").last.inner_text(), "$8,000")
        p.click("#tab1")
        p.locator("#tb label .mobileLabel").first.click()
        self.assertTrue(pilot.is_checked())
        self.assertEqual(editor.evaluate("e => e.scrollLeft"), 0)

    def test_narrow_layout(self):
        p = self.page
        p.locator("summary").first.click()
        for width in (320, 360, 768):
            p.set_viewport_size({"width": width, "height": 800})
            for tab in p.get_by_role("tab").all():
                tab.click()
                self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), width)
                for area in p.locator(".panel.on .scroll, .panel.on table, #tabs").all():
                    self.assertTrue(area.evaluate("e => e.scrollWidth <= e.clientWidth"))
            p.click("#tab1")
            self.assertTrue(p.locator("#tb .mobileLabel").first.is_visible())
            p.get_by_role("checkbox").first.press("Space")
            p.click("#tab2")
            self.assertEqual(p.locator("#sens tr").count(), 9)
            self.assertTrue(p.locator("#sens .mobileLabel").first.is_visible())


if __name__ == "__main__":
    unittest.main(verbosity=2)
