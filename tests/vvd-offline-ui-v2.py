#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline UI smoke test using stable IDs and synthetic fixtures only."""
import json
import base64
import os
from pathlib import Path
import struct

from appium import webdriver
from appium.options.common import AppiumOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, WebDriverException

COMPONENT = "com.manantra.immichvegatv.main"
SCREENSHOTS = Path(os.environ.get("IMMICH_UI_SCREENSHOTS", "ui-screenshots"))

def screenshot(driver, name):
    # Only use on the offline synthetic test device; never upload private photos.
    data = base64.b64decode(driver.get_screenshot_as_base64(), validate=True)
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("Appium did not return a valid PNG header")
    width, height = struct.unpack(">II", data[16:24])
    if not (0 < width <= 8192 and 0 < height <= 8192 and len(data) <= 32 * 1024 * 1024):
        raise ValueError("Unexpected screenshot size")
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    (SCREENSHOTS / (name + ".png")).write_bytes(data)
    print(f"Captured {name}: {width}x{height}, {len(data)} bytes", flush=True)



def run(driver):
    wait = WebDriverWait(driver, 20, ignored_exceptions=(
        NoSuchElementException, StaleElementReferenceException,
    ))

    def visible(test_id, enabled=False):
        def find(d):
            try:
                element = d.find_element(
                    "UiSelector", json.dumps({"args": {"test_id": test_id}})
                )
            except WebDriverException as error:
                # Kepler driver 3.30.0 reports an absent element as UnknownError.
                # Retry that exact condition; never mask transport or session errors.
                if "No element found using the selector UiSelector" in str(error):
                    return False
                raise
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
    screenshot(driver, "01-start")
    key(96)
    visible("library-heading")
    screenshot(driver, "02-library")
    click("open-timeline")
    visible("photo-card-0")
    visible("photo-card-1")
    click("load-more-photos")
    visible("photo-card-2")
    screenshot(driver, "03-timeline")
    print("PASS: offline library and third synthetic photo after pagination")

    click("photo-card-0")
    visible("viewer-position-1")
    visible("viewer-image-ready")
    screenshot(driver, "04-first-photo")
    click("next-photo")
    visible("viewer-position-2")
    visible("viewer-image-ready")
    screenshot(driver, "05-next-photo")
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
    screenshot(driver, "06-favorites")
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
    except Exception:
        try:
            screenshot(driver, "99-failure")
        except Exception as capture_error:
            print("Failure screenshot unavailable:", type(capture_error).__name__)
        raise
    finally:
        driver.quit()
