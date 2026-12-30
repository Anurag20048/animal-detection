"""Run after starting the monitor; screenshots show actual state, never seeded data."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8000")
p.add_argument("--output",type=Path,default=Path("screenshots"))
a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True)
pages={"Overview":"01_dashboard","Image detection":"02_image_detection","Video detection":"04_video_detection",
       "Live monitoring":"05_live_monitoring","Analytics":"08_analytics_dashboard","Detection history":"09_detection_history",
       "Alerts":"10_alert_management","Model performance":"11_model_performance","Settings":"13_settings"}
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={"width":1920,"height":1080})
    page.goto(a.url,wait_until="networkidle")
    for label,name in pages.items():
        page.locator("#nav button").filter(has_text=label).click()
        page.wait_for_load_state("networkidle")
        page.wait_for_function("document.querySelector('#content').children.length>0")
        page.screenshot(path=str(a.output/f"{name}.png"),full_page=True)
        print("Captured actual page:",name)
    browser.close()
