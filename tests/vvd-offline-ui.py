#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Opt-in UI smoke test on an installed, fresh offline demo app.
Requires the official Vega Appium driver and a local Appium server.
No server URL, credentials or private photos are entered.
"""
import json

from appium import webdriver
from appium.options.common import AppiumOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException

COMPONENT = "com.manantra.immichvegatv.main"


def run(driver):
    wait = WebDriverWait(driver, 20, ignored_exceptions=(
        NoSuchElementException, StaleElementReferenceException,
    ))

    def visible(text):
        return wait.until(lambda d: d.find_element(
            "UiSelector", json.dumps({"args": {"text": text}})
        ))

    def key(code):
        driver.execute_script("jsonrpc: injectInputKeyEvent", [
            {"inputKeyEvent": str(code), "holdDuration": 100}
        ])

    # Fresh installation, English defaults. The demo action has preferred TV focus.
    visible("Open offline demo")
    key(96)  # D-pad Select
    visible("Library")
    visible("Demo landscapes")
    print("PASS: initial remote selection opened the offline library")

    # Use element clicks for the remaining basic view transitions. This is not
    # a comprehensive D-pad focus traversal test.
    visible("Photos by date").click()
    visible("Sunset (synthetic).png")
    visible("Mountains (synthetic).png")
    visible("Load more from server").click()
    visible("Ocean (synthetic).png")
    print("PASS: timeline and synthetic pagination")

    visible("Sunset (synthetic).png").click()
    visible("Next photo").click()
    visible("Previous photo")
    key(158)  # D-pad Back
    visible("Photos by date")
    visible("Sunset (synthetic).png")
    print("PASS: viewer controls and return to timeline")

    key(158)
    visible("Library")
    visible("Favorites").click()
    visible("Sunset (synthetic).png")
    visible("Ocean (synthetic).png")
    key(158)
    visible("Library")
    visible("Disconnect").click()
    visible("Open offline demo")
    print("PASS: favorites and disconnect")


if __name__ == "__main__":
    options = AppiumOptions().load_capabilities({
        "platformName": "Kepler",
        "appium:automationName": "automation-toolkit/JSON-RPC",
        "kepler:device": "vda://default",
        "appium:appURL": COMPONENT,
    })
    driver = webdriver.Remote("http://127.0.0.1:4723", options=options)
    try:
        run(driver)
    finally:
        driver.quit()
