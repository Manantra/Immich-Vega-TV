# SPDX-License-Identifier: GPL-3.0-only
"""Compare exact RGB pixels in a manually reviewed, fixed video-only PNG crop.

Local synthetic evidence only. Not a decoder timestamp or playback correctness
test. No screenshots are captured, modified, or uploaded by this script.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

MAX_FILE=32*1024*1024
MAX_PIXELS=8192*8192

def dimensions(path):
    if path.suffix.lower()!=".png" or not path.is_file() or path.is_symlink() or not 33<=path.stat().st_size<=MAX_FILE:
        raise ValueError("Require bounded regular PNG file")
    with path.open("rb") as f:header=f.read(33)
    if header[:8]!=b"\x89PNG\r\n\x1a\n" or header[8:16]!=b"\x00\x00\x00\rIHDR":
        raise ValueError("Invalid PNG header")
    width,height=struct.unpack(">II",header[16:24])
    if not (0<width<=8192 and 0<height<=8192 and width*height<=MAX_PIXELS):
        raise ValueError("Invalid PNG dimensions")
    return width,height

def compare(paths,crop):
    if not 2<=len(paths)<=20 or len(set(p.resolve() for p in paths))!=len(paths):
        raise ValueError("Require 2–20 distinct screenshots")
    if len(crop)!=4 or not all(type(v) is int for v in crop):
        raise ValueError("Require integer crop x,y,width,height")
    x,y,w,h=crop
    if min(x,y)<0 or min(w,h)<1 or w*h>4*1024*1024:
        raise ValueError("Invalid crop")
    geometry=dimensions(paths[0])
    if x+w>geometry[0] or y+h>geometry[1]:
        raise ValueError("Crop outside screenshot")
    result=[]
    reference=None
    for path in paths:
        if dimensions(path)!=geometry:
            raise ValueError("Screenshot geometry changed")
        before=hashlib.sha256(path.read_bytes()).hexdigest()
        pixels=subprocess.run(["ffmpeg","-nostdin","-v","error","-threads","1",
            "-filter_threads","1","-f","png_pipe","-i",str(path.resolve()),"-vf",
            f"format=rgb24,crop={w}:{h}:{x}:{y}","-frames:v","1","-c:v","rawvideo",
            "-threads","1","-f","rawvideo","pipe:1"],
            check=True,capture_output=True,timeout=20).stdout
        if len(pixels)!=w*h*3 or hashlib.sha256(path.read_bytes()).hexdigest()!=before:
            raise ValueError("Unexpected RGB length or changed screenshot")
        digest=hashlib.sha256(pixels).hexdigest()
        if reference is None:reference=pixels
        result.append({"file":path.name,"png_sha256":before,"rgb_sha256":digest,
                       "matches_first_crop":pixels==reference})
    return {"geometry":list(geometry),"crop_xywh":list(crop),"frames":result,
            "limitation":"Exact equality only inside reviewed crop; no timestamp, seek or continuous playback proof."}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crop",type=int,nargs=4,required=True,metavar=("X","Y","WIDTH","HEIGHT"))
    parser.add_argument("screenshots",type=Path,nargs="+")
    args=parser.parse_args()
    print(json.dumps(compare(args.screenshots,args.crop),indent=2))
