#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline UI smoke test using stable IDs and synthetic fixtures only."""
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

    def visible(test_id, enabled=False):
        def find(d):
            element = d.find_element(
                "UiSelector", json.dumps({"args": {"test_id": test_id}})
            )
            if element.is_displayed() and (not enabled or element.is_enabled()):
                return element
            return False
        return wait.until(find, message=f"Expected visible element: {test_id}")

    def click(test_id):
        visible(test_id, enabled=True).click()

    def key(code):
        driver.execute_script("jsonrpc: injectInputKeyEvent", [
            {"inputKeyEvent": str(code), "holdDuration": 100}
        ])

    # Fresh installation; the demo button has preferred TV focus.
    visible("open-demo", enabled=True)
    key(96)
    visible("library-heading")
    click("open-timeline")
    visible("photo-card-0")
    visible("photo-card-1")
    click("load-more-photos")
    visible("photo-card-2")
    print("PASS: offline library and third synthetic photo after pagination")

    click("photo-card-0")
    visible("viewer-position-1")
    visible("viewer-image-ready")
    click("next-photo")
    visible("viewer-position-2")
    visible("viewer-image-ready")
    click("previous-photo")
    visible("viewer-position-1")
    visible("viewer-image-ready")
    print("PASS: photo loading and next/previous position changes")

    key(158)
    visible("gallery-heading")
    visible("photo-card-2")
    key(158)
    visible("library-heading")
    click("open-favorites")
    visible("photo-card-0")
    visible("photo-card-1")
    # Verify a favorite can be opened, not just that the cards exist.
    click("photo-card-1")
    visible("viewer-position-2")
    visible("viewer-image-ready")
    key(158)
    visible("gallery-heading")
    key(158)
    visible("library-heading")
    click("disconnect")
    visible("open-demo")
    print("PASS: favorites viewer, remote Back and disconnect")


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
