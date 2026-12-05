"""Reject unexpected rendered Compose services, mounts or exposure."""
import json
import sys
from pathlib import Path

IMAGES = {
    "immich-server": "ghcr.io/immich-app/immich-server:v3.4.2@sha256:fc880c1bf665b4aab1e74c15e56ab871225989cd546536e6b77e771869af06bd",
    "redis": "docker.io/valkey/valkey:9@sha256:418652cfb58ef879d4978c33553735d7147016032d5aefaa14c828e611eb9dfd",
    "database": "ghcr.io/immich-app/postgres:14-vectorchord0.4.3-pgvectors0.2.0@sha256:bcf63357191b76a916ae5eb93464d65c07511da41e3bf7a8416db519b40b1c23",
}
def validate(config, project, scratch):
    assert config["name"] == project
    assert set(config["services"]) == set(IMAGES)
    assert set(config.get("networks", {})) == {"default"}
    assert config["networks"]["default"]["name"] == project + "_default"
    assert not config["networks"]["default"].get("external")
    assert set(config["volumes"]) == {"fixture-library", "fixture-postgres"}
    for name, volume in config["volumes"].items():
        assert volume["name"] == project + "_" + name
        assert not volume.get("external") and not volume.get("driver_opts")
    assert not config.get("secrets") and not config.get("configs")
    for name, service in config["services"].items():
        assert service["image"] == IMAGES[name] and service["platform"] == "linux/amd64"
        assert service["restart"] == "no"
        assert int(service["mem_limit"]) == (268435456 if name == "redis" else 2147483648)
        assert service["memswap_limit"] == service["mem_limit"]
        assert float(service["cpus"]) == {"immich-server":2.0,"redis":0.5,"database":1.5}[name]
        for field in ("privileged","network_mode","pid","ipc","devices","cap_add","container_name","build","volumes_from","extra_hosts","security_opt","deploy","post_start","pre_stop","configs","secrets"):
            assert not service.get(field)
        assert set(service.get("networks", {})) == {"default"}
        dependencies = service.get("depends_on", {})
        if name == "immich-server":
            assert set(dependencies) == {"redis", "database"}
            for dependency in dependencies.values():
                assert dependency["condition"] == "service_healthy"
                assert dependency.get("required", True) is True
                assert dependency.get("restart", False) is False
        else:
            assert not dependencies
        ports = service.get("ports", [])
        if name == "immich-server":
            assert len(ports) == 1
            assert ports[0]["host_ip"] == "127.0.0.1"
            assert str(ports[0]["published"]) == "18283" and ports[0]["target"] == 2283
            assert ports[0]["protocol"] == "tcp"
            assert service["environment"]["IMMICH_CONFIG_FILE"] == "/config/immich.json"
        else:
            assert not ports
        actual = {(m["type"], m["source"], m["target"], m.get("read_only", False)) for m in service.get("volumes", [])}
        expected = {
            "immich-server": {("volume","fixture-library","/data",False),
                              ("bind",str(Path(scratch)/"immich.json"),"/config/immich.json",True)},
            "database": {("volume","fixture-postgres","/var/lib/postgresql/data",False)},
            "redis": set(),
        }[name]
        assert actual == expected and len(actual) == len(service.get("volumes", []))
    env = dict(line.split("=",1) for line in (Path(scratch)/".env").read_text().splitlines())
    server_env = config["services"]["immich-server"]["environment"]
    db_env = config["services"]["database"]["environment"]
    assert server_env["DB_PASSWORD"] == db_env["POSTGRES_PASSWORD"] == env["DB_PASSWORD"]
    assert server_env["DB_USERNAME"] == db_env["POSTGRES_USER"] == "fixture"
    assert server_env["DB_DATABASE_NAME"] == db_env["POSTGRES_DB"] == "fixture"
    assert server_env["DB_HOSTNAME"] == "database" and server_env["REDIS_HOSTNAME"] == "redis"
    assert server_env["IMMICH_VERSION"] == "v3.4.2"
    assert json.loads((Path(scratch)/"immich.json").read_text()) == {"machineLearning":{"enabled":False}}

if __name__ == "__main__":
    try:
        validate(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2], sys.argv[3])
    except Exception:
        sys.exit("Rejected unexpected Compose configuration (details withheld).")
    print("PASS isolated Compose configuration.")
