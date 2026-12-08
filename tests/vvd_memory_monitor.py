# SPDX-License-Identifier: GPL-3.0-only
"""Collect scoped samples from the official Vega Memory Monitor CLI."""
import json
import math
import os
from pathlib import Path
import pty
import select
import signal
import statistics
import subprocess
import threading
import time

FIELDS = ("TOTAL_Pss", "OTHER_Uss", "OTHER_Rss", "TOTAL_NativeHeap")

HEAP_FIELDS = ("allocated_bytes", "external_bytes", "num_gc_events", "yg_gc_cpu_time_ms", "og_gc_cpu_time_ms")

def summarize(rows, fields=FIELDS):
    if len(rows) < 3 or len({r["pid"] for r in rows}) != 1:
        raise ValueError("Insufficient samples or changed process")
    for row in rows:
        for name in fields:
            value = row[name]
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError("Invalid memory sample")
    return {"pid": rows[0]["pid"], "samples": len(rows),
            **{name: statistics.median(r[name] for r in rows) for name in fields}}

class MemoryMonitor:
    def __init__(self, output, heap=False, component="com.manantra.immichvegatv.main"):
        self.output = Path(output).resolve()
        if component not in ("com.manantra.immichvegatv.main", "com.manantra.immichvegatv.mediaprobe.main", "com.manantra.immichvegatv.netprobe.main", "com.manantra.immichofflinenavprofile.main", "com.manantra.immichofflinenavprofile2.main", "com.manantra.immichofflinenavprofile3.main", "com.manantra.immichofflinenavprofile4.main"):
            raise ValueError("Unexpected profiling target")
        self.component = component
        self.heap = heap
        self.fields = HEAP_FIELDS if heap else FIELDS
        self.rows = []
        self.phases = []
        self.errors = []
        self.lock = threading.Lock()
    def __enter__(self):
        self.output.mkdir(parents=True, exist_ok=False)
        self.master, slave = pty.openpty()
        try:
            self.process = subprocess.Popen(
                ["vega", "exec", "perf", "memory-monitor", "--app-name",
                 self.component, "--exact-component",
                 "--device-serial-number", "emulator-5554", "--disable-telemetry",
                 "--output", "json", "--output-dir", str(self.output)] +
                (["--js-heap", "--js-heap-interval", "1"] if self.heap else []),
                stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        finally:
            os.close(slave)
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()
        return self
    def read(self):
        buffer = b""
        with (self.output / "monitor.log").open("wb") as raw:
            while True:
                try:
                    if not select.select([self.master], [], [], .25)[0]:
                        if self.process.poll() is not None:
                            break
                        continue
                    chunk = os.read(self.master, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                raw.write(chunk)
                raw.flush()
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if not line.startswith(b"{"):
                        continue
                    try:
                        data = json.loads(line)
                        if self.heap:
                            # Official heap JSON lacks a PID. Do not invent one.
                            row = {"pid": None, "received": time.monotonic(),
                                   **{name: data["js_heap"][name] for name in self.fields}}
                        else:
                            processes = data["process"]
                            if len(processes) != 1:
                                raise ValueError("Expected one app process")
                            p = processes[0]
                            row = {"pid": p["pid"], "received": time.monotonic(),
                                   **{name: p["memory"][name] for name in self.fields}}
                        if any(type(row[name]) not in (int, float) or not math.isfinite(row[name]) or row[name] < 0
                               for name in self.fields):
                            raise ValueError("Invalid memory sample")
                        with self.lock:
                            self.rows.append(row)
                    except (ValueError, KeyError, TypeError) as error:
                        self.errors.append(str(error))
    def phase(self, label, seconds=3):
        start = time.monotonic()
        time.sleep(seconds)
        end = time.monotonic()
        with self.lock:
            rows = [r for r in self.rows if start <= r["received"] <= end]
        summary = summarize(rows, self.fields)
        summary["phase"] = label
        if self.phases and summary["pid"] != self.phases[0]["pid"]:
            raise ValueError("App process changed during measurement")
        self.phases.append(summary)
        print("HEAP" if self.heap else "MEMORY", json.dumps(summary), flush=True)
    def __exit__(self, typ, value, tb):
        if self.process.poll() is None:
            try: os.write(self.master, b"q\n")
            except OSError: pass
        try:
            self.process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGTERM)
            try: self.process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait()
        self.thread.join(timeout=3)
        os.close(self.master)
        (self.output / "samples.json").write_text(json.dumps(self.rows, indent=2))
        (self.output / "phases.json").write_text(json.dumps(self.phases, indent=2))
        if typ is None and (self.process.returncode != 0 or self.errors):
            raise RuntimeError("Memory monitor did not complete cleanly")
