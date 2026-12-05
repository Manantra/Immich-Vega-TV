# SPDX-License-Identifier: GPL-3.0-only
"""Bounded, allowlisted container state only; no logs, env or inspect dump."""
import json
import re
import subprocess
import sys

SERVICES = ("immich-server", "database", "redis")
STATES = {"created","running","paused","restarting","removing","exited","dead"}
HEALTH = {"starting","healthy","unhealthy","none"}
FORMAT = '{"project":{{json (index .Config.Labels "com.docker.compose.project")}},"service":{{json (index .Config.Labels "com.docker.compose.service")}},"status":{{json .State.Status}},"oom":{{json .State.OOMKilled}},"exit":{{json .State.ExitCode}},"health":{{if .State.Health}}{{json .State.Health.Status}}{{else}}"none"{{end}}}'


def command(*args):
    result = subprocess.run(["docker",*args],capture_output=True,timeout=4,check=True)
    if len(result.stdout)>4096:
        raise ValueError("state output limit")
    return result.stdout.decode("utf-8").strip()


def snapshot(project):
    if not re.fullmatch(r"immich-contract-[0-9]+-[0-9]+",project):
        raise ValueError("invalid project")
    lines=[]
    for service in SERVICES:
        try:
            ids=command("ps","-aq","--filter","label=com.docker.compose.project="+project,
                        "--filter","label=com.docker.compose.service="+service).splitlines()
            if not ids:
                lines.append(service+": absent")
                continue
            if len(ids)!=1 or not re.fullmatch(r"[a-f0-9]{12,64}",ids[0]):
                raise ValueError("unexpected inventory")
            row=json.loads(command("inspect","--format",FORMAT,ids[0]))
            if (row["project"]!=project or row["service"]!=service or
                row["status"] not in STATES or row["health"] not in HEALTH or
                type(row["oom"]) is not bool or type(row["exit"]) is not int or
                not 0<=row["exit"]<=255):
                raise ValueError("unexpected state")
            lines.append(f'{service}: state={row["status"]} health={row["health"]} oom={str(row["oom"]).lower()} exit={row["exit"]}')
        except Exception:
            lines.append(service+": state unavailable")
    return lines


if __name__=="__main__":
    try:
        for line in snapshot(sys.argv[1]):
            print(line)
    except Exception:
        sys.exit("Scoped diagnostics unavailable.")
