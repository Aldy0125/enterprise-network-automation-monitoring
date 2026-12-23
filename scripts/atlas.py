"""Offline catalog of small connected, undirected routing labs."""
import csv
from pathlib import Path

from scripts import resilience as lab

CATALOG = Path(__file__).resolve().parents[1] / "netauto/lab/atlas.csv"


def plan(size, links):
    routers = {f"R{i}": f"10.10.{i}.0/24" for i in range(1, size + 1)}
    edges = [[f"R{a}", f"R{b}", 1] for a, b in links.split()]
    return lab.validate({"routers": routers, "links": edges})


def catalog(path=CATALOG):
    result = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for key, size, links in csv.reader(line for line in stream if line.strip()):
            if key in result:
                raise ValueError("duplicate topology")
            result[key] = plan(int(size), links)
    return result


def signature(network):
    """Canonical adjacency string for the small lab catalog."""
    from itertools import permutations, combinations

    if len(network) > 6:
        raise ValueError("canonicalization limited to six routers")
    return min(tuple(b in network[a] for a, b in combinations(order, 2))
               for order in permutations(network))


def describe(plan):
    network = lab.graph(plan)
    failures = lab.failures(network)
    return {"routers": len(network), "links": len(plan["links"]),
            "diameter": lab.overview(network)["diameter"],
            "bridges": sum(bool(row["lost"]) for row in failures),
            "worst_lost_pairs": max(row["lost"] for row in failures)}


def select(size=None, resilient=False):
    for key, item in catalog().items():
        if size is not None and len(item["routers"]) != size:
            continue
        stats = describe(item)
        if not resilient or not stats["bridges"]:
            yield {"id": key, **stats}


def main(argv=None):
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=range(2, 7))
    parser.add_argument("--resilient", action="store_true")
    parser.add_argument("--plan", help="export one topology by ID")
    args = parser.parse_args(argv)
    if args.plan is not None:
        if args.size or args.resilient:
            parser.error("use --plan alone")
        plans = catalog()
        if args.plan not in plans:
            parser.error("unknown plan")
        result = plans[args.plan]
    else:
        result = list(select(args.size, args.resilient))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
