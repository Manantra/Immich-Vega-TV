# SPDX-License-Identifier: GPL-3.0-only
"""Export a source-only, allowlisted support attachment; no device operations."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import tempfile
import zipfile

from compare_scoped_renderer_memory import MODES, read_run, compare
from scoped_render_assets import assets, generate
from vega_scoped_fixture import thumbnail
from vega_managed_render_fixture import picture

ROOT = Path(__file__).resolve().parents[1]
RUN_DIRS = (
    "scoped-long-gallery-run", "scoped-ownership-run",
    "scoped-asset-render-run", "scoped-asset-render-run",
    "scoped-focus-run", "scoped-thumbnail-run", "scoped-resize-run",
)

def generator_source():
    # Keep the actual tested PNG generation code, without HTTP/TLS fixture imports.
    return ("# SPDX-License-Identifier: GPL-3.0-only\n"
            "import argparse, functools, struct, zlib\nfrom pathlib import Path\n\n"
            + inspect.getsource(thumbnail) + "\n" + inspect.getsource(picture)
            + "\ndef image(i, quality):\n"
              "    return thumbnail(i) if quality == 'thumbnail' else picture(i, 720)\n\n"
            + inspect.getsource(assets) + "\n" + inspect.getsource(generate)
            + "\nif __name__ == '__main__':\n"
              "    p = argparse.ArgumentParser()\n"
              "    p.add_argument('directory', type=Path)\n"
              "    generate(p.parse_args().directory)\n")

def export_bundle(output, roots):
    output = Path(output)
    if output.exists():
        raise ValueError("Refusing to overwrite support attachment")
    if set(roots) != set(MODES):
        raise ValueError("Require all seven validated conditions")
    reports = [read_run(roots[mode], mode) for mode in MODES]
    comparison = compare(reports)
    # Copy only the numeric, validated summaries, not raw logs or process IDs.
    clean = {"schema": 1, "units": "raw Memory Monitor JSON values",
             "limitations": comparison["limitations"],
             "runs": [{k: r[k] for k in ("mode","phase_samples","metrics","pss_growth_percent","phases")}
                      for r in reports],
             "matched_pairs": comparison["matched_pairs"]}
    contents = {
        "REPORT.md": (ROOT/"docs/VEGA_RENDERER_SUPPORT.md").read_bytes(),
        "NativeScopedAssetRenderProbe.tsx": (ROOT/"tests/NativeScopedAssetRenderProbe.tsx").read_bytes(),
        "generate_assets.py": generator_source().encode(),
        "phase-summary.json": (json.dumps(clean, indent=2, allow_nan=False)+"\n").encode(),
        "LICENSE": (ROOT/"LICENSE").read_bytes(),
    }
    # Independently check the standalone generator's byte output before export.
    with tempfile.TemporaryDirectory() as t:
        p = Path(t)
        a,b = p/"a",p/"b"
        a.mkdir(); b.mkdir()
        generate(a)
        scope = {"__name__": "support_asset_generator"}
        exec(compile(contents["generate_assets.py"],"generate_assets.py","exec"),scope)
        scope["generate"](b)
        names = {x.name for x in a.iterdir()}
        if names != {x.name for x in b.iterdir()} or any((a/n).read_bytes() != (b/n).read_bytes() for n in names):
            raise ValueError("Standalone generator output differs")
    contents["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                    for name,data in sorted(contents.items())).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(contents.items()):
            archive.writestr(name,data)
    return clean

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs_root",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    roots={mode:args.runs_root/directory/mode for mode,directory in zip(MODES,RUN_DIRS)}
    report=export_bundle(args.output,roots)
    print("PASS",len(report["runs"]),"validated conditions, source-only attachment",args.output.name)
