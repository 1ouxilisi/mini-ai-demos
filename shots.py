# -*- coding: utf-8 -*-
"""给三个 demo 各拍一张 1280 宽的截图，用于作品集封面。"""
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
SHOTS = BASE / "shots"
SHOTS.mkdir(exist_ok=True)


def shoot(page, url, actions, name):
    page.goto(url, wait_until="networkidle")
    page.wait_for_timeout(600)
    actions(page)
    page.wait_for_timeout(1200)
    out = SHOTS / name
    page.screenshot(path=str(out), full_page=True)
    print("saved", out)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1.5)

    def rag(page):
        page.fill("#q", "Why is the answer quality worse on scanned PDFs")
        page.click("#go")
        page.wait_for_selector(".src", timeout=15000)

    def agent(page):
        page.click("#run")
        page.wait_for_selector("#gate", state="visible", timeout=15000)

    def inbox(page):
        page.click("#scan")
        page.wait_for_selector(".row", timeout=15000)
        page.click(".row:nth-child(2)")

    shoot(page, "http://127.0.0.1:8101/", rag, "01-rag.png")
    shoot(page, "http://127.0.0.1:8102/", agent, "02-agent.png")
    shoot(page, "http://127.0.0.1:8103/", inbox, "03-inbox.png")
    browser.close()
