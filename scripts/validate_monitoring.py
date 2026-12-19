#!/usr/bin/env python3
"""Validate the offline Prometheus, Blackbox Exporter, and Grafana configuration."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MONITORING = ROOT / "netauto" / "monitoring"


def validate_monitoring(root: Path = ROOT) -> list[str]:
    root = Path(root)
    base = root / "netauto" / "monitoring"
    errors: list[str] = []

    def load_yaml(path: Path, label: str):
        try:
            return yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            errors.append(f"{label}: {exc}")
            return {}

    compose = load_yaml(base / "docker-compose.yml", "docker-compose.yml")
    prometheus = load_yaml(base / "prometheus" / "prometheus.yml", "prometheus.yml")
    blackbox = load_yaml(base / "blackbox" / "config.yml", "blackbox config")
    alerts = load_yaml(base / "prometheus" / "alerts" / "network.yml", "network alerts")
    datasource = load_yaml(
        base / "grafana" / "provisioning" / "datasources" / "prometheus.yml",
        "Grafana datasource",
    )
    inventory = load_yaml(root / "inventory" / "lab_hosts.yml", "lab inventory")

    services = compose.get("services", {}) if isinstance(compose, dict) else {}
    expected_services = {"prometheus", "blackbox-exporter", "grafana"}
    if set(services) != expected_services:
        errors.append("Compose must define Prometheus, Blackbox Exporter, and Grafana only")

    for service_name, service in services.items():
        if not isinstance(service, dict):
            errors.append(f"{service_name}: service definition must be a mapping")
            continue
        image = str(service.get("image", ""))
        if ":" not in image or image.endswith(":latest"):
            errors.append(f"{service_name}: image must use an explicit pinned tag")
        if service.get("read_only") is not True:
            errors.append(f"{service_name}: container root filesystem must be read-only")
        if "ALL" not in service.get("cap_drop", []):
            errors.append(f"{service_name}: drop all Linux capabilities by default")
        if service.get("security_opt") != ["no-new-privileges:true"]:
            errors.append(f"{service_name}: no-new-privileges must be enabled")
        for volume in service.get("volumes", []):
            if "/var/run/docker.sock" in str(volume):
                errors.append(f"{service_name}: Docker socket access is not allowed")

    networks = compose.get("networks", {}) if isinstance(compose, dict) else {}
    mgmt_network = networks.get("enam-mgmt", {})
    if mgmt_network.get("external") is not True or mgmt_network.get("name") != "enam-mgmt":
        errors.append("monitoring services must join the existing external enam-mgmt network")

    for service_name, expected_port in (("prometheus", "127.0.0.1:9090:9090"), ("grafana", "127.0.0.1:3000:3000")):
        service = services.get(service_name, {})
        if expected_port not in service.get("ports", []):
            errors.append(f"{service_name}: UI/API port must bind to loopback only")

    blackbox_service = services.get("blackbox-exporter", {})
    if "NET_RAW" not in blackbox_service.get("cap_add", []):
        errors.append("blackbox-exporter requires NET_RAW for ICMP probes")
    if "NET_RAW" in blackbox_service.get("cap_drop", []):
        errors.append("blackbox-exporter cannot drop NET_RAW after requesting it")

    grafana_env = services.get("grafana", {}).get("environment", {})
    if "GRAFANA_ADMIN_PASSWORD" not in str(grafana_env.get("GF_SECURITY_ADMIN_PASSWORD", "")):
        errors.append("Grafana admin password must be supplied through environment interpolation")
    if grafana_env.get("GF_USERS_ALLOW_SIGN_UP") != "false":
        errors.append("Grafana self-service sign-up must be disabled")

    children = inventory.get("all", {}).get("children", {}) if isinstance(inventory, dict) else {}
    router_hosts = children.get("frr_routers", {}).get("hosts", {})
    expected_targets = {
        str(host_data.get("ansible_host"))
        for host_data in router_hosts.values()
        if isinstance(host_data, dict) and host_data.get("ansible_host")
    }

    scrape_configs = prometheus.get("scrape_configs", []) if isinstance(prometheus, dict) else []
    blackbox_jobs = [job for job in scrape_configs if job.get("job_name") == "blackbox-icmp"]
    if len(blackbox_jobs) != 1:
        errors.append("Prometheus must define exactly one blackbox-icmp scrape job")
        actual_targets = set()
    else:
        job = blackbox_jobs[0]
        actual_targets = {
            target
            for group in job.get("static_configs", [])
            for target in group.get("targets", [])
        }
        if actual_targets != expected_targets:
            errors.append("ICMP targets must exactly match router management IPs in lab_hosts.yml")
        modules = job.get("params", {}).get("module", [])
        if modules != ["icmp_ipv4"]:
            errors.append("blackbox-icmp job must use the icmp_ipv4 module")
        relabels = job.get("relabel_configs", [])
        if not any(
            item.get("source_labels") == ["__address__"]
            and item.get("target_label") == "__param_target"
            for item in relabels
        ):
            errors.append("blackbox job must pass each target through __param_target")
        if not any(
            item.get("target_label") == "__address__"
            and item.get("replacement") == "blackbox-exporter:9115"
            for item in relabels
        ):
            errors.append("blackbox job must scrape blackbox-exporter:9115")

    modules = blackbox.get("modules", {}) if isinstance(blackbox, dict) else {}
    icmp_module = modules.get("icmp_ipv4", {})
    if icmp_module.get("prober") != "icmp":
        errors.append("blackbox icmp_ipv4 module must use the ICMP prober")
    if icmp_module.get("icmp", {}).get("preferred_ip_protocol") != "ip4":
        errors.append("blackbox ICMP module must prefer IPv4")

    groups = alerts.get("groups", []) if isinstance(alerts, dict) else []
    rules = [rule for group in groups for rule in group.get("rules", [])]
    if not any(
        rule.get("alert") == "RouterManagementUnreachable"
        and 'probe_success{job="blackbox-icmp"} == 0' in rule.get("expr", "")
        for rule in rules
    ):
        errors.append("RouterManagementUnreachable alert rule is missing or has the wrong expression")

    data_sources = datasource.get("datasources", []) if isinstance(datasource, dict) else []
    if not any(
        item.get("uid") == "prometheus"
        and item.get("type") == "prometheus"
        and item.get("url") == "http://prometheus:9090"
        for item in data_sources
    ):
        errors.append("Grafana must provision the Prometheus datasource with uid prometheus")

    dashboard_path = base / "grafana" / "dashboards" / "network-availability.json"
    try:
        dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Grafana dashboard: {exc}")
        dashboard = {}

    expressions = {
        target.get("expr")
        for panel in dashboard.get("panels", [])
        for target in panel.get("targets", [])
    }
    required_expressions = {
        'probe_success{job="blackbox-icmp"}',
        'probe_duration_seconds{job="blackbox-icmp"}',
        'up{job="blackbox-icmp"}',
    }
    if not required_expressions.issubset(expressions):
        errors.append("Grafana dashboard must include reachability, latency, and scrape-status panels")

    if not actual_targets:
        errors.append("No router management targets were discovered for monitoring")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    errors = validate_monitoring()
    if errors:
        print("Monitoring configuration validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("Monitoring configuration validation passed.")
    print("Static validation only; no containers or network services were started.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
