#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline UI smoke test using stable IDs and synthetic fixtures only."""
import json
import base64
import os
from pathlib import Path
import struct
import subprocess
import time

from appium import webdriver
from appium.options.common import AppiumOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, WebDriverException

COMPONENT = ("com.manantra.immichvegatv.mediaprobe.main"
             if os.environ.get("IMMICH_UI_SCENARIO") == "media-probe"
             else "com.manantra.immichvegatv.netprobe.main"
             if os.environ.get("IMMICH_UI_SCENARIO") in ("quality-probe", "scoped-navigation")
             else "com.manantra.immichvegatv.main")
MINIMAL_NETWORK = os.environ.get("IMMICH_UI_MINIMAL_NETWORK") == "1"
if MINIMAL_NETWORK:
    if (os.environ.get("IMMICH_MINIMAL_UI_APPROVED") != "1" or
        os.environ.get("IMMICH_UI_DEVICE_SERIAL") != "emulator-5554" or
        os.environ.get("IMMICH_UI_SCENARIO") not in
        ("full","extended-demo","fullscreen","server-setup-de","server-setup","slideshow","video","quality-main")):
        raise ValueError("Invalid minimal-network UI admission")
    COMPONENT = "com.manantra.immichscopedminimalnet.main"

from vvd_minimal_ui_target import read_identity,ensure_identity

EXPECTED_CANDIDATE=None
def guard_candidate():
    if MINIMAL_NETWORK:
        ensure_identity(EXPECTED_CANDIDATE)

SCREENSHOTS = Path(os.environ.get("IMMICH_UI_SCREENSHOTS", "ui-screenshots"))
DEVICE_SERIAL = os.environ.get("IMMICH_UI_DEVICE_SERIAL", "default")
VDA_TARGET = [] if DEVICE_SERIAL == "default" else ["-s", DEVICE_SERIAL]
DEVICE_TARGET = [] if DEVICE_SERIAL == "default" else ["--device", DEVICE_SERIAL]


def screenshot(driver, name):
    if os.environ.get("IMMICH_UI_NO_SCREENSHOTS") == "1":
        return
    guard_candidate()
    # Only use on the offline synthetic test device; never upload private photos.
    data = base64.b64decode(driver.get_screenshot_as_base64(), validate=True)
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("Appium did not return a valid PNG header")
    width, height = struct.unpack(">II", data[16:24])
    if not (0 < width <= 8192 and 0 < height <= 8192 and len(data) <= 32 * 1024 * 1024):
        raise ValueError("Unexpected screenshot size")
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    guard_candidate()
    dest=SCREENSHOTS / (name + ".png")
    if MINIMAL_NETWORK:
        with dest.open("xb") as f:f.write(data)
    else:
        dest.write_bytes(data)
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
        element=wait.until(find, message=f"Expected visible element: {test_id}")
        guard_candidate()
        return element

    def key(code):
        guard_candidate()
        driver.execute_script("jsonrpc: injectInputKeyEvent", [
            {"inputKeyEvent": str(code), "holdDuration": 100}
        ])

    # Use real remote focus, never coordinate-based element.click().
    # https://developer.amazon.com/docs/vega/2.0/appium-commands
    def focus(test_id, directions=()):
        target = visible(test_id, enabled=True)
        for code in (None, *directions):
            if code is not None:
                key(code)
            # Give the native focus transaction time to settle.
            time.sleep(0.25)
            target = visible(test_id, enabled=True)
            if str(target.get_attribute("UiObject:focused")).lower() == "true":
                return
        try:
            focused = driver.find_elements("UiSelector", json.dumps({"args": {"focused": True}}))
            print("Current focus IDs:", [item.get_attribute("UiObject:test-id") for item in focused], flush=True)
        except WebDriverException as error:
            print("Focus diagnostics unavailable:", type(error).__name__, flush=True)
        raise AssertionError(f"Remote focus could not reach {test_id}")

    def click(test_id, directions=()):
        focus(test_id, directions)
        key(96)

    # Official LCM transition procedure, simulated TV only:
    # https://developer.amazon.com/docs/vega/2.0/foreground-background
    def command(command):
        return subprocess.check_output(["vega", "exec", "vda", *VDA_TARGET, "shell", command],
                                       text=True, timeout=15)
    def app_state():
        lines = [line.split() for line in command("vlcm list").splitlines()
                 if line.split() and line.split()[0] == COMPONENT]
        if len(lines) != 1 or len(lines[0]) < 5:
            return None
        return int(lines[0][2]), lines[0][4]

    def background_roundtrip(idle_seconds=2):
        initial = app_state()
        assert initial is not None and initial[1] == "VISIBLE", initial
        pid = initial[0]
        print(f"BACKGROUND_TEST_PID {pid}", flush=True)
        # Launch the installed system launcher with the official CLI.
        # On this VVD, os://home returned 255 and KEY_HOMEPAGE did not
        # change LCM visibility.
        try:
            subprocess.run(["vega", "device", "launch-app", *DEVICE_TARGET, "--appName",
                            "com.amazon.keplerlauncherapp.main"],
                           check=True, timeout=15)
            wait.until(lambda _: app_state() == (pid, "NOT_VISIBLE"),
                       message="Expected same app process in LCM background")
            print("PASS: LCM confirmed background transition", flush=True)
            time.sleep(idle_seconds)
        finally:
            try:
                # The documented warm route retains the component process.
                command("vmsgr send orpheus://"+COMPONENT)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                # Restore the app, but do not count a cold restart as a pass.
                subprocess.run(["vega", "device", "launch-app", *DEVICE_TARGET, "--appName", COMPONENT],
                               check=True, timeout=15)
                raise
        wait.until(lambda _: app_state() == (pid, "VISIBLE"),
                   message="Expected same app process in LCM foreground")

    if os.environ.get("IMMICH_UI_SCENARIO") == "media-probe":
        from vvd_memory_monitor import MemoryMonitor
        mode = os.environ["IMMICH_MEDIA_PROBE_MODE"]
        if mode not in ("init", "source", "surface", "lean", "detach"):
            raise ValueError("Invalid media probe mode")
        visible("probe-state-idle")
        if mode != "init":
            click("probe-mode-"+mode, (103, 105, 105, 106, 106, 106, 106))
        visible("probe-selected-"+mode)
        with MemoryMonitor(os.environ["IMMICH_MEMORY_OUTPUT"], component=COMPONENT) as monitor:
            time.sleep(8)
            monitor.phase("baseline")
            for cycle in range(1, 7):
                click("probe-action", (108,))
                visible("probe-state-ready")
                monitor.phase(f"open-{cycle}")
                click("probe-action", (108, 103))
                visible("probe-state-idle")
                visible(f"probe-cycle-{cycle}")
                time.sleep(1)
                monitor.phase(f"closed-{cycle}")
            monitor.phase("final-idle", 5)
        print(f"PASS: six {mode} native media cycles", flush=True)
        return

    if os.environ.get("IMMICH_UI_SCENARIO") in ("quality-probe", "quality-main"):
        # Both scenarios finish with the default server preview selected.
        if os.environ.get("IMMICH_UI_SCENARIO") == "quality-main":
            assert os.environ.get("IMMICH_QUALITY_APPROVED") == "1"
        initial=app_state()
        assert initial and initial[1]=="VISIBLE",initial
        def open_settings(quality):
            visible("open-demo", enabled=True)
            click("open-settings", (103,))
            visible("quality-preview", enabled=True)
            visible("quality-thumbnail", enabled=True)
            if os.environ.get("IMMICH_UI_SCENARIO") == "quality-main":
                from vvd_quality_focus import reach_quality
                def focused_id():
                    guard_candidate()
                    items=driver.find_elements("UiSelector",json.dumps({"args":{"focused":True}}))
                    if len(items)!=1:
                        raise AssertionError("Expected exactly one focused settings control")
                    current=items[0].get_attribute("UiObject:test-id")
                    print("QUALITY FOCUS",current,flush=True)
                    return current
                def move(code):
                    key(code)
                    time.sleep(.35)
                reach_quality(quality,focused_id,move)
                # Revalidate exact visible enabled target before issuing Select.
                click("quality-"+quality)
            else:
                click("quality-"+quality, (108, 108, 106) if quality=="thumbnail" else (108, 108, 105))
            key(158)
            visible("open-demo", enabled=True)
        def view(quality):
            click("open-demo", (108,))
            visible("library-heading")
            click("open-favorites", (106,))
            visible("gallery-heading")
            click("photo-card-0", (108, 108))
            visible("viewer-image-ready")
            visible("viewer-quality-"+quality)
            visible("viewer-position-1")
            assert app_state()==initial
            screenshot(driver,"quality-"+quality+"-ready")
            print("PASS offline viewer mode", quality, flush=True)
            key(158)
            visible("gallery-heading")
            key(158)
            visible("library-heading")
            key(158)
            visible("open-demo")
        open_settings("thumbnail")
        view("thumbnail")
        open_settings("preview")
        view("preview")
        assert app_state()==initial
        print("PASS remote quality selection and viewer labels in same process; preview restored", flush=True)
        return

    if os.environ.get("IMMICH_UI_SCENARIO") == "scoped-navigation":
        assert os.environ.get("IMMICH_SCOPED_NAV_APPROVED") == "1"
        initial = app_state()
        assert initial and initial[1] == "VISIBLE"
        print(f"SCOPED_NAVIGATION_PID {initial[0]}", flush=True)
        click("open-gallery")
        visible("gallery-all-ready")
        for i in range(12):
            visible(f"photo-card-{i}")
        print("PASS scoped navigation full gallery", flush=True)
        click("photo-card-1", (106,))
        visible("viewer-position-2")
        visible("viewer-image-ready")
        visible("viewer-quality-thumbnail")
        click("previous-photo", (105, 105))
        visible("viewer-position-1")
        visible("viewer-image-ready")
        print("PASS scoped navigation selection and previous photo", flush=True)
        click("slideshow-toggle", (106,))
        visible("slideshow-playing")
        visible("viewer-position-2")
        visible("viewer-image-ready")
        click("slideshow-toggle")
        visible("slideshow-paused")
        deadline = time.monotonic() + 11
        while time.monotonic() < deadline:
            element = driver.find_element("UiSelector", json.dumps({"args":{"test_id":"viewer-position-2"}}))
            assert element.is_displayed()
            time.sleep(.5)
        click("slideshow-toggle")
        visible("slideshow-playing")
        visible("viewer-position-3")
        visible("viewer-image-ready")
        click("slideshow-toggle")
        visible("slideshow-paused")
        print("PASS scoped navigation slideshow pause and resume", flush=True)
        key(158)
        visible("gallery-all-ready")
        focus("photo-card-2")
        print("PASS scoped navigation return focus", flush=True)
        key(158)
        visible("session-closed")
        assert app_state() == initial
        print("PASS scoped navigation closed same process", flush=True)
        return

    # The demo button has preferred TV focus.
    scenario = os.environ.get("IMMICH_UI_SCENARIO", "full")
    if scenario == "tv-design":
        visible("welcome-title")
        visible("login-disabled-note")
    visible("open-demo", enabled=True)
    if scenario in ("server-setup","server-setup-de"):
        def capture(name):
            screenshot(driver, scenario+"-"+name)
        click("open-settings",(103,106))
        time.sleep(1)
        if scenario=="server-setup":
            key(106)
        key(96)
        capture("00-language")
        key(158)
        visible("open-demo",enabled=True)
        capture("01-welcome")
        def absent(test_id):
            try:
                driver.find_element("UiSelector",json.dumps({"args":{"test_id":test_id}}))
            except WebDriverException as error:
                if "No element found using the selector UiSelector" in str(error):
                    return
                raise
            raise AssertionError(f"Unexpected element in locked setup: {test_id}")
        initial=app_state()
        assert initial and initial[1]=="VISIBLE",initial
        click("open-server-setup",(108,106,108))
        visible("setup-toolbar")
        visible("server-setup-heading")
        visible("setup-step-1")
        visible("setup-offline-note")
        visible("setup-address-ready")
        visible("setup-api-root")
        absent("setup-server-input")
        absent("setup-key-input")
        absent("setup-connect")
        capture("02-valid-example")
        click("setup-example-insecure",(106,))
        visible("setup-address-https")
        # Query the native enabled filter directly: the driver serializes
        # a false attribute as null in this SDK/driver combination.
        disabled=driver.find_element("UiSelector",json.dumps({"args":{"test_id":"setup-next","enabled":False}}))
        assert disabled.is_displayed()
        assert not driver.find_elements("UiSelector",json.dumps({"args":{"test_id":"setup-next","enabled":True}}))
        absent("setup-api-root")
        capture("03-http-rejected")
        click("setup-example-extra",(106,))
        visible("setup-address-format")
        # Query the native enabled filter directly: the driver serializes
        # a false attribute as null in this SDK/driver combination.
        disabled=driver.find_element("UiSelector",json.dumps({"args":{"test_id":"setup-next","enabled":False}}))
        assert disabled.is_displayed()
        assert not driver.find_elements("UiSelector",json.dumps({"args":{"test_id":"setup-next","enabled":True}}))
        absent("setup-api-root")
        capture("04-query-rejected")
        click("setup-example-secure",(105,105))
        visible("setup-address-ready")
        click("setup-next",(108,))
        visible("setup-toolbar")
        visible("server-setup-heading")
        visible("setup-step-2")
        visible("setup-login-locked")
        for permission in ("album.read","asset.read","asset.view","person.read"):
            visible("setup-permission-"+permission)
        focus("setup-demo")
        visible("server-setup-heading")
        absent("setup-key-input")
        absent("setup-connect")
        capture("05-key-help")
        key(158)
        visible("setup-step-1")
        visible("setup-address-ready")
        key(158)
        visible("open-demo",enabled=True)
        click("open-server-setup",(108,106,108))
        visible("setup-address-ready")
        click("setup-next",(108,))
        visible("setup-step-2")
        click("setup-demo")
        visible("library-heading")
        assert app_state()==initial
        capture("06-offline-library")
        key(158)
        visible("open-demo",enabled=True)
        print("PASS: locked server setup examples, step navigation and offline fallback",flush=True)
        return
    if scenario=="preferences-reset":
        # Explicit approval to change/reset the disposable demo preferences is
        # required before running this scenario on a developer's device.
        assert os.environ.get("IMMICH_RESET_APPROVED")=="1"
        click("open-settings",(103,106))
        def present(test_id):
            try:
                return driver.find_element("UiSelector",json.dumps({"args":{"test_id":test_id}})).is_displayed()
            except WebDriverException as error:
                if "No element found using the selector UiSelector" in str(error):
                    return False
                raise
        wait.until(lambda _: present("shuffle-on") or present("shuffle-off"))
        if present("shuffle-off"):
            click("shuffle-off",(108,108))
        visible("shuffle-on")
        def reach_reset():
            for _ in range(12):
                if present("reset-preferences"):
                    target=visible("reset-preferences",enabled=True)
                    if str(target.get_attribute("UiObject:focused")).lower()=="true":
                        key(96)
                        visible("reset-confirm-heading")
                        focus("reset-cancel")
                        return
                key(108)
                time.sleep(.25)
            raise AssertionError("Could not reach reset action with D-pad Down")
        reach_reset()
        screenshot(driver,"reset-confirmation")
        click("reset-cancel")
        visible("shuffle-on")
        reach_reset()
        key(158)
        visible("shuffle-on")
        reach_reset()
        click("reset-confirm",(106,))
        visible("shuffle-off")
        visible("repeat-on")
        visible("auto-fullscreen-off")
        visible("fullscreen-hint-on")
        screenshot(driver,"reset-defaults")
        key(158)
        visible("open-demo",enabled=True)
        print("PASS reset cancellation by Select and Back; explicit reset returns defaults",flush=True)
        return
    if scenario in ("slideshow-options", "slideshow-options-repeat", "slideshow-options-default"):
        def present(test_id):
            try:
                el=driver.find_element("UiSelector",json.dumps({"args":{"test_id":test_id}}))
                return el.is_displayed()
            except WebDriverException as error:
                if "No element found using the selector UiSelector" in str(error):
                    return False
                raise
        def lifecycle(label):
            state=app_state()
            print("LCM",label,state,flush=True)
            assert state and state[1]=="VISIBLE",(label,state)
            return state[0]
        def capture(name):
            screenshot(driver, name)
        def select_option(old,new,route):
            wait.until(lambda _: present(old) or present(new), message=f"Expected either {old} or {new}")
            if present(old):
                click(old,route)
            else:
                focus(new,route)
            visible(new)
        lifecycle("setup")
        click("open-settings",(103,106))
        if scenario=="slideshow-options":
            select_option("shuffle-off","shuffle-on",(108,108))
            select_option("repeat-on","repeat-off",(106,))
            select_option("auto-fullscreen-off","auto-fullscreen-on",(106,))
            select_option("fullscreen-hint-off","fullscreen-hint-on",(106,))
            time.sleep(.5)
            capture("01-options-shuffle")
        elif scenario=="slideshow-options-default":
            for marker in ("shuffle-on","repeat-on","auto-fullscreen-on","fullscreen-hint-off"):
                visible(marker)
            select_option("shuffle-on","shuffle-off",(108,108))
            focus("repeat-on",(106,))
            select_option("auto-fullscreen-on","auto-fullscreen-off",(106,))
            select_option("fullscreen-hint-off","fullscreen-hint-on",(106,))
            time.sleep(.5)
            capture("09-options-default")
        else:
            for marker in ("shuffle-on","repeat-off","auto-fullscreen-on","fullscreen-hint-on"):
                visible(marker)
            print("PASS: all four option values persisted across cold component start",flush=True)
            focus("shuffle-on",(108,108))
            select_option("repeat-off","repeat-on",(106,))
            focus("auto-fullscreen-on",(106,))
            select_option("fullscreen-hint-on","fullscreen-hint-off",(106,))
            time.sleep(.5)
            capture("05-options-repeat-no-hint")
        key(158)
        visible("open-demo",enabled=True)
    screenshot(driver, "01-start")
    if scenario in ("extended-demo", "pinned-browse", "fullscreen", "slideshow-options", "slideshow-options-default"):
        click("open-extended-demo", (106, 108))
    else:
        click("open-demo")
    visible("library-heading")
    print("PASS: opened offline library via remote select", flush=True)
    screenshot(driver, "02-library")
    if scenario in ("slideshow-options","slideshow-options-repeat","slideshow-options-default"):
        pid=lifecycle("library")
        click("open-favorites",(106,))
        visible("gallery-heading")
        visible("photo-card-0")
        visible("slide-duration-5")
        click("start-slideshow",(103,105))
        if scenario=="slideshow-options-default":
            visible("slideshow-playing")
            visible("viewer-position-1")
            visible("viewer-image-ready")
            assert not present("fullscreen-reveal")
            for n in (2,3):
                visible(f"viewer-position-{n}")
                visible("viewer-image-ready")
                assert lifecycle(f"sequential-{n}")==pid
            click("slideshow-toggle",(105,))
            visible("slideshow-paused")
            capture("10-default-sequential")
            key(158)
            visible("gallery-heading")
            assert lifecycle("gallery-return")==pid
            print("PASS: default options, chronological 1-2-3, normal viewer and pause",flush=True)
            return
        focus("fullscreen-reveal")
        visible("viewer-image-ready")
        assert lifecycle("direct-fullscreen")==pid
        if scenario=="slideshow-options":
            visible("fullscreen-position-1")
            seen=[1]
            capture("02-first-slide")
            deadline=time.monotonic()+65
            while len(seen)<6 and time.monotonic()<deadline:
                assert lifecycle("cycle-poll")==pid
                n=next((i for i in range(1,7) if present(f"fullscreen-position-{i}")),None)
                if n is not None and n!=seen[-1]:
                    visible("viewer-image-ready")
                    # Position must still be the same after image readiness.
                    if not present(f"fullscreen-position-{n}"):continue
                    assert n not in seen,(seen,n)
                    seen.append(n)
                    print("Observed ready slide",n,"sequence",seen,flush=True)
                    if len(seen)==2:capture("03-shuffled-slide")
                if present("slideshow-finished"):break
                time.sleep(.2)
            assert sorted(seen)==list(range(1,7)),seen
            visible("slideshow-finished")
            visible(f"viewer-position-{seen[-1]}")
            visible("viewer-image-ready")
            assert lifecycle("finished")==pid
            capture("04-finished")
            print("PASS: shuffled no-repeat cycle",seen,flush=True)
            click("slideshow-toggle",(105,))
            visible("slideshow-playing")
            visible("viewer-position-1")
            visible("viewer-image-ready")
            click("slideshow-toggle",(105,106))
            visible("slideshow-paused")
            print("PASS: replay and pause",flush=True)
        else:
            assert not any(present(f"fullscreen-position-{n}") for n in (1,2))
            capture("06-fullscreen-no-hint")
            key(96)
            visible("slideshow-playing")
            visible("viewer-position-1")
            visible("viewer-image-ready")
            capture("07-controls-revealed")
            visible("viewer-position-2")
            visible("viewer-image-ready")
            visible("viewer-position-1")
            visible("viewer-image-ready")
            assert lifecycle("repeat-wrap")==pid
            capture("08-repeat-wrapped")
            print("PASS: hidden hint OK reveal, repeat wraps 1-2-1",flush=True)
            click("slideshow-toggle",(105,))
            visible("slideshow-paused")
        key(158)
        visible("gallery-heading")
        assert lifecycle("gallery-return")==pid
        print("PASS: options scenario complete",flush=True)
        return
    if scenario == "fullscreen":
        click("open-timeline")
        visible("gallery-heading")
        click("photo-card-0")
        visible("viewer-image-ready")
        visible("viewer-position-1")
        click("enter-fullscreen", (106, 106, 108, 106))
        visible("fullscreen-position-1")
        focus("fullscreen-reveal")
        screenshot(driver, "fullscreen-photo")
        key(96)
        visible("viewer-position-1")
        visible("viewer-image-ready")
        focus("next-photo")
        click("enter-fullscreen", (106, 106, 108, 106))
        focus("fullscreen-reveal")
        key(158)
        visible("viewer-position-1")
        click("slideshow-toggle", (105,))
        visible("slideshow-playing")
        click("enter-fullscreen", (106, 106, 106, 108, 106))
        focus("fullscreen-reveal")
        visible("fullscreen-position-2")
        visible("viewer-image-ready")
        key(158)
        visible("slideshow-playing")
        click("slideshow-toggle", (105,))
        visible("slideshow-paused")
        key(158)
        visible("gallery-heading")
        print("PASS: fullscreen enter, OK/Back reveal, slideshow advance and gallery return", flush=True)
        return
    if scenario in ("extended-demo", "pinned-browse"):
        visible("album-card-0")
        if scenario == "pinned-browse":
            # Focus the last card of the full album page, verify toolbar
            # accessibility while scrolled, then return to the first card.
            visible("album-toolbar")
            focus("album-card-0", (108,))
            for direction in (108, 108, 106, 106, 106):
                key(direction)
                time.sleep(.25)
            focus("album-card-11")
            visible("album-next-page", enabled=True)
            visible("album-page-position")
            screenshot(driver, "pinned-albums-bottom")
            for direction in (105, 105, 105, 103, 103):
                key(direction)
                time.sleep(.25)
            focus("album-card-0")
            focus("open-timeline", (103, 103))
        # Page controls sit above the card grid. These D-pad routes are
        # deliberately checked by the emulator, not coordinate clicks.
        click("album-next-page", (106, 106, 106, 108))
        visible("album-card-12")
        focus("album-card-12")
        click("album-card-12")
        visible("gallery-heading")
        visible("photo-card-0")
        key(158)
        visible("library-heading")
        focus("album-card-12")
        click("album-previous-page", (103, 106, 106, 106, 108))
        focus("album-card-0")
        click("album-card-0")
        visible("gallery-heading")
        focus("photo-card-0")
        if scenario == "pinned-browse":
            visible("photo-toolbar")
            for direction in (108, 108, 106, 106, 106):
                key(direction)
                time.sleep(.25)
            focus("photo-card-11")
            visible("load-more-photos", enabled=True)
            visible("photo-page-position")
            screenshot(driver, "pinned-photos-bottom")
            for direction in (105, 105, 105, 103, 103):
                key(direction)
                time.sleep(.25)
            focus("photo-card-0")
        click("load-more-photos", (103, 103, 105, 106) if scenario == "pinned-browse" else (103, 105, 106))
        visible("photo-card-12")
        focus("photo-card-12")
        click("photo-card-12")
        visible("viewer-position-13")
        visible("viewer-image-ready")
        key(158)
        visible("gallery-heading")
        focus("photo-card-12")
        click("photo-previous-page", (103, 105))
        focus("photo-card-0")
        click("photo-card-0")
        visible("viewer-position-1")
        visible("viewer-image-ready")
        key(158)
        visible("gallery-heading")
        focus("photo-card-0")
        key(158)
        visible("library-heading")
        focus("album-card-0")
        print("PASS: extended demo album/photo page changes and restored focus", flush=True)
        return
    if scenario in ("browse-focus", "tv-design"):
        # Verify preferred focus without injecting a corrective direction on return.
        visible("album-page-position")
        click("open-favorites", (106,))
        visible("gallery-heading")
        if scenario == "tv-design":
            screenshot(driver, "03-design-gallery")
        click("photo-card-1", (106,))
        visible("viewer-position-2")
        visible("viewer-image-ready")
        if scenario == "tv-design":
            screenshot(driver, "04-design-viewer")
        key(158)
        visible("gallery-heading")
        focus("photo-card-1")
        key(158)
        visible("library-heading")
        focus("open-favorites")
        click("open-people", (106,))
        visible("people-heading")
        click("person-card-1", (106,))
        visible("gallery-heading")
        visible("photo-card-0")
        key(158)
        visible("people-heading")
        focus("person-card-1")
        key(158)
        visible("library-heading")
        focus("open-people")
        click("open-videos", (106,))
        visible("videos-heading")
        key(158)
        visible("library-heading")
        focus("open-videos")
        # From the category row, navigate to the first album with the D-pad.
        click("album-card-0", (105, 105, 105, 108, 108))
        visible("gallery-heading")
        key(158)
        visible("library-heading")
        focus("album-card-0")
        print("PASS: return focus to photo, favorites, person, people, videos and album", flush=True)
        return
    if scenario not in ("full", "slideshow", "slideshow-background", "video", "video-memory", "video-background"):
        raise ValueError("Unknown offline UI scenario")
    if scenario in ("video", "video-memory", "video-background"):
        def position_in(values):
            def find(d):
                for second in values:
                    try:
                        element = d.find_element("UiSelector", json.dumps({"args": {"test_id": f"video-position-{second}"}}))
                    except WebDriverException as error:
                        if "No element found using the selector UiSelector" in str(error):
                            continue
                        raise
                    if element.is_displayed():
                        return second + 1
                return False
            return wait.until(find, message=f"Expected native video position within {list(values)}") - 1
        click("open-videos", (106, 106, 106))
        visible("videos-heading")
        if scenario == "video-background":
            click("video-card-0")
            visible("video-state-paused")
            click("video-play-pause", (105, 105))
            visible("video-state-playing")
            position_in(range(1, 5))
            background_roundtrip()
            visible("videos-heading")
            print("PASS: returned to video list in same process", flush=True)
            click("video-card-0")
            visible("video-state-paused")
            visible("video-position-0")
            click("video-play-pause", (105, 105))
            visible("video-state-playing")
            position_in(range(1, 5))
            key(158)
            visible("videos-heading")
            key(158)
            visible("library-heading")
            print("PASS: reopened and played after background release", flush=True)
            return
        if scenario == "video-memory":
            from vvd_memory_monitor import MemoryMonitor
            mode = os.environ.get("IMMICH_MEMORY_MODE", "play")
            if mode not in ("play", "paused", "navigation"):
                raise ValueError("Unknown memory control mode")
            print(f"Memory control mode: {mode}", flush=True)
            heap = os.environ.get("IMMICH_MEMORY_HEAP") == "1"
            extended_idle = os.environ.get("IMMICH_MEMORY_EXTENDED_IDLE") == "1"
            # Separate profiler sessions avoid contention. Heap JSON has no PID.
            with MemoryMonitor(os.environ["IMMICH_MEMORY_OUTPUT"], heap=heap) as monitor:
                time.sleep(8)
                window = 5 if heap else 3
                monitor.phase("baseline", window)
                for cycle in range(1, 13):
                    if mode == "navigation":
                        key(158)
                        visible("library-heading")
                        time.sleep(2)
                        click("open-videos", (106, 106, 106))
                        visible("videos-heading")
                    else:
                        click("video-card-0")
                        visible("video-state-paused")
                        visible("video-position-0")
                        if mode == "play":
                            click("video-play-pause", (105, 105))
                            visible("video-state-playing")
                            position_in(range(1, 5))
                        else:
                            time.sleep(2)
                            visible("video-position-0")
                            visible("video-state-paused")
                        if cycle in (1, 6, 12):
                            monitor.phase(f"{'playing' if mode == 'play' else 'paused'}-{cycle}", window)
                        key(158)
                        visible("videos-heading")
                    time.sleep(1)
                    monitor.phase(f"closed-{cycle}", window)
                monitor.phase("final-idle", 5)
                if extended_idle:
                    # No navigation during these windows; same video-list state.
                    for elapsed in (15, 30, 60):
                        time.sleep(elapsed - (5 if elapsed == 15 else 15 if elapsed == 30 else 30) - 5)
                        monitor.phase(f"idle-{elapsed}s", 5)
                        visible("videos-heading")
            key(158)
            visible("library-heading")
            print(f"PASS: 12 measured {mode} cycles", flush=True)
            return
        click("video-card-0")
        visible("video-state-paused")
        visible("video-position-0")
        click("video-play-pause", (105, 105))
        visible("video-state-playing")
        position_in(range(1, 5))
        click("video-play-pause", (105, 106))
        visible("video-state-paused")
        paused_at = position_in(range(1, 7))
        time.sleep(2)
        visible(f"video-position-{paused_at}")
        print("PASS: native clock advances during playback and stops on pause", flush=True)
        screenshot(driver, "video-01-paused-before-seek")
        click("video-seek-ahead", (106,))
        position_in(range(paused_at + 9, paused_at + 12))
        visible("video-state-paused")
        screenshot(driver, "video-02-paused-forward")
        click("video-seek-back", (105, 105))
        position_in(range(max(0, paused_at - 1), paused_at + 2))
        visible("video-state-paused")
        screenshot(driver, "video-03-paused-back")
        print("PASS: displayed native clock changes after forward and backward seek; decoded frame not asserted", flush=True)
        # Seek close to the end and let the native player reach EOS.
        click("video-seek-ahead", (106, 106))
        forward_at = position_in(range(paused_at + 9, paused_at + 12))
        click("video-play-pause", (105,))
        visible("video-state-playing")
        resumed_at = position_in(range(forward_at, 20))
        screenshot(driver, "video-04-resumed-forward")
        print(f"PASS: displayed clock resumed at {resumed_at}s after forward target {forward_at}s; review screenshot frame separately", flush=True)
        position_in(range(19, 21))
        visible("video-state-ended")
        print("PASS: native playback reached the end", flush=True)
        click("video-play-pause", (105, 106))
        visible("video-state-playing")
        position_in(range(0, 5))
        print("PASS: replay restarted from the beginning", flush=True)
        # Leave while playing, not after pausing.
        key(158)
        visible("videos-heading")
        click("video-card-0")
        visible("video-state-paused")
        visible("video-position-0")
        key(158)
        visible("videos-heading")
        key(158)
        visible("library-heading")
        print("PASS: reopen resets playback and remote Back returns to library", flush=True)
        # Repeatedly leave active playback. The separate device-log verifier
        # must also confirm serialized native initialization/deinitialization.
        click("open-videos", (106, 106, 106))
        visible("videos-heading")
        for cycle in range(3):
            click("video-card-0")
            visible("video-state-paused")
            visible("video-position-0")
            click("video-play-pause", (105, 105))
            visible("video-state-playing")
            position_in(range(1, 5))
            key(158)
            visible("videos-heading")
            print(f"PASS: active playback close cycle {cycle + 1}", flush=True)
        key(158)
        visible("library-heading")
        return
    if scenario == "full":
        # The timeline has preferred remote focus. Enter through the actual D-pad.
        click("open-timeline")
        visible("gallery-heading")
        visible("photo-card-0")
        visible("photo-card-1")
        click("load-more-photos", (103, 105, 106))
        visible("photo-card-2")
        screenshot(driver, "03-timeline")
        print("PASS: offline library and third synthetic photo after pagination")

        click("photo-card-0", (105, 105, 108, 105, 105))
        visible("viewer-position-1")
        visible("viewer-image-ready")
        screenshot(driver, "04-first-photo")
        click("next-photo", (108, 106, 106))
        visible("viewer-position-2")
        visible("viewer-image-ready")
        screenshot(driver, "05-next-photo")
        click("previous-photo", (105, 105))
        visible("viewer-position-1")
        visible("viewer-image-ready")
        print("PASS: photo loading and next/previous position changes")

        key(158)
        visible("gallery-heading")
        visible("photo-card-2")
        key(158)
        visible("library-heading")
    click("open-favorites", (106,))
    visible("photo-card-0")
    visible("photo-card-1")
    screenshot(driver, "06-favorites")
    # Two synthetic favorites: check auto advance, pause, wrap, and manual return.
    # Do not change any stored preferences: read the actual interval.
    duration = None
    for seconds in (5, 10, 15):
        try:
            candidate = driver.find_element("UiSelector", json.dumps({"args": {"test_id": f"slide-duration-{seconds}"}}))
        except WebDriverException as error:
            if "No element found using the selector UiSelector" in str(error):
                continue
            raise
        if candidate.is_displayed():
            duration = seconds
            break
    assert duration in (5, 10, 15), "Missing slideshow duration"
    print(f"Slideshow interval: {duration}s", flush=True)
    click("start-slideshow", (103, 105))
    visible("slideshow-playing")
    visible("viewer-position-1")
    visible("viewer-image-ready")
    print("PASS: slideshow started and first image rendered", flush=True)
    if scenario == "slideshow-background":
        background_roundtrip(duration + 1)
        visible("slideshow-paused")
        visible("viewer-image-ready")
        # A timer can fire before the actual LCM transition. Capture the
        # position on return and verify it stays put for an entire interval.
        paused_at = None
        for position in (1, 2):
            try:
                element = driver.find_element("UiSelector", json.dumps({"args": {"test_id": f"viewer-position-{position}"}}))
            except WebDriverException as error:
                if "No element found using the selector UiSelector" in str(error):
                    continue
                raise
            if element.is_displayed():
                paused_at = position
                break
        assert paused_at in (1, 2), "Missing slideshow position on warm return"
        deadline = time.monotonic() + duration + 1
        while time.monotonic() < deadline:
            element = driver.find_element("UiSelector", json.dumps({"args": {"test_id": f"viewer-position-{paused_at}"}}))
            assert element.is_displayed(), "Slideshow moved after warm return"
            time.sleep(0.5)
        visible("slideshow-paused")
        print("PASS: slideshow stays paused after warm return", flush=True)
        click("slideshow-toggle", (105, 106))
        visible("slideshow-playing")
        visible(f"viewer-position-{3-paused_at}")
        visible("viewer-image-ready")
        click("slideshow-toggle", (105, 106))
        visible("slideshow-paused")
        key(158)
        visible("gallery-heading")
        key(158)
        visible("library-heading")
        print("PASS: slideshow advances only after explicit resume", flush=True)
        return
    visible("viewer-position-2")
    visible("viewer-image-ready")
    print("PASS: slideshow auto-advanced", flush=True)
    click("slideshow-toggle", (105, 106))
    visible("slideshow-paused")
    deadline = time.monotonic() + duration + 1
    while time.monotonic() < deadline:
        element = driver.find_element("UiSelector", json.dumps({"args": {"test_id": "viewer-position-2"}}))
        assert element.is_displayed(), "Paused slideshow changed position"
        time.sleep(0.5)
    screenshot(driver, "07-slideshow-paused")
    click("slideshow-toggle", (105, 106))
    visible("slideshow-playing")
    visible("viewer-position-1")
    visible("viewer-image-ready")
    click("slideshow-toggle", (105, 106))
    visible("slideshow-paused")
    screenshot(driver, "08-slideshow-wrapped")
    key(158)
    visible("gallery-heading")
    print("PASS: slideshow timed advance, pause beyond selected interval, resume and wrap")
    if scenario == "slideshow":
        return
    # Verify a favorite can be opened, not just that the cards exist.
    click("photo-card-1", (106,))
    visible("viewer-position-2")
    visible("viewer-image-ready")
    visible("slideshow-paused")
    key(158)
    visible("gallery-heading")
    key(158)
    visible("library-heading")
    click("disconnect", (103, 106, 106, 106, 106))
    visible("open-demo")
    print("PASS: favorites viewer, remote Back and disconnect")


if __name__ == "__main__":
    options = AppiumOptions().load_capabilities({
        "platformName": "Kepler",
        "appium:automationName": "automation-toolkit/JSON-RPC",
        "kepler:device": f"vda://{DEVICE_SERIAL}",
        "appium:appURL": COMPONENT,
    })
    driver = webdriver.Remote("http://127.0.0.1:4723", options=options)
    try:
        if MINIMAL_NETWORK:
            EXPECTED_CANDIDATE=read_identity()
        run(driver)
        guard_candidate()
    except Exception:
        print("UI scenario failed", flush=True)
        try:
            screenshot(driver, "99-failure")
        except Exception as capture_error:
            print("Failure screenshot unavailable:", type(capture_error).__name__)
        raise
    finally:
        driver.quit()
