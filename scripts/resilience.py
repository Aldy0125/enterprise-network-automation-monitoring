"""Offline link-state and hop-count planning for undirected lab networks."""
import argparse
import heapq
from ipaddress import IPv4Network, IPv4Address
from itertools import combinations
import json
from pathlib import Path
import re

DEFAULT = Path(__file__).resolve().parents[1] / "netauto/lab/ring.json"


def load(path=DEFAULT):
    def unique(entries):
        value = dict(entries)
        if len(entries) != len(value):
            raise ValueError("duplicate plan key")
        return value

    if Path(path).stat().st_size > 65536:
        raise ValueError("routing plan exceeds 64 KiB")
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def validate(data):
    if not isinstance(data, dict) or set(data) != {"routers", "links"}:
        raise ValueError("expected routers and links")
    routers, links = data["routers"], data["links"]
    if not isinstance(routers, dict) or not 2 <= len(routers) <= 32:
        raise ValueError("expected 2–32 routers")
    if not isinstance(links, list) or len(links) > 64:
        raise ValueError("expected at most 64 links")
    networks = []
    for name, prefix in routers.items():
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,30}", name):
            raise ValueError("invalid router name")
        if not isinstance(prefix, str) or "/" not in prefix:
            raise ValueError("expected an IPv4 LAN")
        net = IPv4Network(prefix)
        private = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        if net.prefixlen > 30 or not any(net.subnet_of(IPv4Network(p)) for p in private):
            raise ValueError("expected a private LAN with usable hosts")
        if any(net.overlaps(existing) for existing in networks):
            raise ValueError("overlapping LANs")
        networks.append(net)
    seen = set()
    for link in links:
        if not isinstance(link, list) or len(link) != 3:
            raise ValueError("expected [source, destination, cost]")
        a, b, cost = link
        if not all(isinstance(n, str) and n in routers for n in (a, b)) or a == b:
            raise ValueError("invalid link endpoints")
        if type(cost) is not int or not 1 <= cost <= 65535:
            raise ValueError("invalid link cost")
        key = tuple(sorted((a, b)))
        if key in seen:
            raise ValueError("duplicate undirected link")
        seen.add(key)
    return data


def graph(data):
    validate(data)
    result = {n: {} for n in sorted(data["routers"])}
    for a, b, cost in data["links"]:
        result[a][b] = result[b][a] = cost
    return result


def remove(network, links=(), routers=()):
    result = {a: row.copy() for a, row in network.items()}
    for a, b in links:
        if b not in result.get(a, {}):
            raise ValueError(f"missing link {a}-{b}")
        del result[a][b], result[b][a]
    for node in routers:
        if node not in result:
            raise ValueError(f"missing node {node}")
        for peer in result.pop(node):
            del result[peer][node]
    return result


def owner(data, address):
    ip = IPv4Address(address)
    for name, prefix in validate(data)["routers"].items():
        lan = IPv4Network(prefix)
        if lan.network_address < ip < lan.broadcast_address:
            return name
    raise ValueError("no LAN owns this host")


def paths(network, source, metric="cost"):
    if source not in network:
        raise ValueError("unknown source")
    if metric not in ("cost", "hops"):
        raise ValueError("metric must be cost or hops")
    best = {}
    queue = [(0, (source,))]
    while queue:
        distance, path = heapq.heappop(queue)
        node = path[-1]
        if node in best:
            continue
        best[node] = (distance, path)
        for peer, cost in network[node].items():
            if peer not in best:
                heapq.heappush(queue, (distance + (1 if metric == "hops" else cost), path + (peer,)))
    return best


def route(network, source, target, metric="cost"):
    if target not in network:
        raise ValueError("unknown target")
    result = paths(network, source, metric).get(target)
    if result is None:
        return {"reachable": False, "path": [], "distance": None}
    distance, nodes = result
    return {"reachable": True, "path": list(nodes), "distance": distance}


def table(network, source, metric="cost"):
    best = paths(network, source, metric)
    result = []
    for target in sorted(network):
        distance, nodes = best.get(target, (None, ()))
        result.append({"target": target, "distance": distance,
                       "next_hop": nodes[1] if len(nodes) > 1 else None,
                       "state": "local" if source == target else "active" if nodes else "unreachable"})
    return result


def alternatives(network, source, target, metric="cost"):
    best = paths(network, target, metric)
    if source not in network:
        raise ValueError("unknown source")
    if source not in best:
        return []
    return sorted(peer for peer, weight in network[source].items()
                  if best[peer][0] + (weight if metric == "cost" else 1) == best[source][0])


def pairs(network, metric="cost"):
    result = {}
    for node in sorted(network):
        best = paths(network, node, metric)
        for peer in sorted(network):
            if node < peer:
                result[node, peer] = best.get(peer)
    return result


def components(network):
    todo = set(network)
    groups = []
    while todo:
        reached = set(paths(network, min(todo)))
        groups.append(sorted(reached))
        todo -= reached
    return groups


def overview(network, metric="cost"):
    distances = [v[0] for v in pairs(network, metric).values() if v]
    total = len(network) * (len(network) - 1) // 2
    return {"nodes": len(network), "pairs": total, "reachable": len(distances),
            "disconnected": total - len(distances), "components": components(network),
            "diameter": max(distances, default=0) if len(distances) == total else None,
            "mean_reachable": round(sum(distances) / len(distances), 3) if distances else None}


def impact(before, after, metric="cost"):
    old, new = pairs(before, metric), pairs(after, metric)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if a == b:
            continue
        kind = "lost" if not b else "restored" if not a else "rerouted" if a[1] != b[1] else "cost"
        changes.append({"pair": list(key), "kind": kind,
                        "before": list(a[1]) if a else [], "after": list(b[1]) if b else [],
                        "delta": b[0] - a[0] if a and b else None})
    return changes


def failures(network, metric="cost"):
    result = []
    for a in network:
        for b in network[a]:
            if a >= b:
                continue
            changes = impact(network, remove(network, [(a, b)]), metric)
            result.append({"link": [a, b], "lost": sum(c["kind"] == "lost" for c in changes),
                           "rerouted": sum(c["kind"] == "rerouted" for c in changes),
                           "max_delta": max((c["delta"] or 0 for c in changes), default=0)})
    return sorted(result, key=lambda x: (-x["lost"], -x["max_delta"], x["link"]))


def node_failures(network, metric="cost"):
    rows = []
    for node in sorted(network):
        changes = impact(network, remove(network, routers=[node]), metric)
        lost = [c["pair"] for c in changes if c["kind"] == "lost"]
        rows.append({"router": node, "direct_loss": sum(node in pair for pair in lost),
                     "transit_loss": sum(node not in pair for pair in lost),
                     "rerouted": sum(c["kind"] == "rerouted" for c in changes)})
    return rows


def bridges(network):
    return [record["link"] for record in failures(network) if record["lost"]]


def articulation(network):
    return [r["router"] for r in node_failures(network) if r["transit_loss"]]


def load_counts(network, metric="cost"):
    counts = {(a, b): 0 for a in network for b in network[a] if a < b}
    for choice in pairs(network, metric).values():
        if choice:
            nodes = choice[1]
            for a, b in zip(nodes, nodes[1:]):
                counts[tuple(sorted((a, b)))] += 1
    return [{"link": list(k), "pairs": v} for k, v in sorted(counts.items())]


def contrast(network):
    rows = []
    shortest = pairs(network, "hops")
    for key, choice in pairs(network).items():
        if not choice or shortest[key][1] == choice[1]:
            continue
        path = shortest[key][1]
        rows.append({"pair": list(key), "min_cost": choice[0], "cost_path": list(choice[1]),
                     "hop_path": list(path), "hop_path_cost": sum(network[a][b] for a, b in zip(path, path[1:]))})
    return rows


def rip_rounds(network):
    """Cold-start distance vector simplified to synchronous unit edges."""
    current = {n: {d: 0 if d == n else 16 for d in network} for n in network}
    history = [current]
    for _ in range(15):
        new = {node: row.copy() for node, row in current.items()}
        for node, peers in network.items():
            for peer in peers:
                for dst, distance in current[peer].items():
                    new[node][dst] = min(new[node][dst], 1 + distance)
        if new == current:
            break
        history.append(new)
        current = new
    return history


def convergence(network):
    history = rip_rounds(network)
    final = history[-1]
    exceeded = [list(k) for k, path in pairs(network, "hops").items()
                if path and final[k[0]][k[1]] == 16]
    return {"rounds": len(history) - 1, "distances": final, "over_limit": exceeded,
            "partitioned": overview(network)["disconnected"]}


def reweight(network, a, b, cost):
    if b not in network.get(a, {}) or type(cost) is not int or not 1 <= cost <= 65535:
        raise ValueError("invalid link or cost")
    changed = remove(network)
    changed[a][b] = changed[b][a] = cost
    return changed


def backup(network, source, target, metric="cost"):
    primary = route(network, source, target, metric)
    nodes = primary["path"]
    residual = remove(network, zip(nodes, nodes[1:]))
    return {"primary": primary, "backup": route(residual, source, target, metric)}


def uncovered(network, metric="cost"):
    return [list(pair) for pair, selected in pairs(network, metric).items()
            if selected and not backup(network, *pair, metric)["backup"]["reachable"]]


def maintenance(network, links, routers=(), metric="cost"):
    updated = remove(network, links, routers)
    changes = impact(network, updated, metric)
    return {"status": overview(updated, metric), "changes": changes,
            "lost": [item["pair"] for item in changes if item["kind"] == "lost"],
            "remaining_bridges": bridges(updated)}


def double_failures(network, metric="cost"):
    edges = [(a, b) for a in network for b in network[a] if a < b]
    if len(edges) > 24:
        raise ValueError("pair analysis supports at most 24 links")
    initial = overview(network, metric)["reachable"]
    rows = []
    for a, b in combinations(sorted(edges), 2):
        summary = overview(remove(network, [a, b]), metric)
        rows.append({"links": [list(a), list(b)], "lost": initial - summary["reachable"]})
    return sorted(rows, key=lambda row: -row["lost"])


def markdown(data, network, source, metric="cost"):
    lines = [f"### {source} ({metric})", "", "| LAN | Via | Distance | State |", "|---|---|---:|---|"]
    for row in table(network, source, metric):
        lan = data["routers"][row["target"]]
        distance = row["distance"] if row["distance"] is not None else "-"
        lines.append(f"| {lan} | {row['next_hop'] or '-'} | {distance} | {row['state']} |")
    return "\n".join(lines)


def dot(network):
    lines = ["graph campus {"]
    for node, peers in sorted(network.items()):
        lines.append(f'  "{node}";')
        for peer, weight in sorted(peers.items()):
            if node < peer:
                lines.append(f'  "{node}" -- "{peer}" [label="{weight}"];')
    return "\n".join([*lines, "}"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT)
    parser.add_argument("--metric", choices=["cost", "hops"], default="cost")
    views = {"overview": overview, "links": failures, "routers": node_failures,
             "loads": load_counts, "double": double_failures, "uncovered": uncovered}
    parser.add_argument("view", choices=[*views, "route", "tables", "dot", "compare", "rip", "changes"],
                        nargs="?", default="overview")
    parser.add_argument("--cut", nargs=2, action="append", default=[], metavar=("A", "B"))
    parser.add_argument("--down", action="append", default=[], metavar="ROUTER")
    parser.add_argument("--weight", nargs=3, action="append", default=[], metavar=("A", "B", "COST"))
    parser.add_argument("--pair", nargs=2, metavar=("SOURCE", "TARGET"))
    args = parser.parse_args(argv)
    if bool(args.pair) != (args.view == "route"):
        parser.error("use --pair with the route view")
    try:
        data = load(args.plan)
        network = graph(data)
        original = network
        for a, b, raw in args.weight:
            network = reweight(network, a, b, int(raw))
        network = remove(network, args.cut, args.down)
        if args.view == "changes":
            changes = impact(original, network, args.metric)
            print(json.dumps(changes, indent=2))
            return int(any(c["kind"] == "lost" for c in changes))
        if args.view == "rip":
            print(json.dumps(convergence(network), indent=2))
            return 0
        if args.view == "compare":
            print(json.dumps(contrast(network), indent=2))
            return 0
        if args.view == "dot":
            print(dot(network))
            return 0
        if args.view == "tables":
            for node in network:
                print(markdown(data, network, node, args.metric), end="\n\n")
            return 0
        if args.view == "route":
            a, b = [value if value in network else owner(data, value) for value in args.pair]
            if a == b:
                raise ValueError("choose two different routers")
            result = backup(network, a, b, args.metric)
            result["equal_cost_next_hops"] = alternatives(network, a, b, args.metric)
            print(json.dumps(result, indent=2))
            return int(not result["primary"]["reachable"])
        result = views[args.view](network, args.metric)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
