"""Rank one extra link against every single router failure."""
from itertools import combinations

from scripts import atlas
from scripts import resilience as lab


def losses(network):
    """Count disconnected pairs among surviving routers only."""
    return {row["router"]: row["transit_loss"] for row in lab.node_failures(network)}


def options(network):
    if not 2 <= len(network) <= 6:
        raise ValueError("expected two to six routers")
    yield "none", losses(network)
    for a, b in combinations(sorted(network), 2):
        if b in network[a]:
            continue
        changed = {key: peers.copy() for key, peers in network.items()}
        changed[a][b] = changed[b][a] = 1
        yield f"{a}-{b}", losses(changed)


def rank(item):
    link, counts = item
    return max(counts.values()), sum(counts.values()), link != "none", link


def analyze(key, plan):
    choices = list(options(lab.graph(plan)))
    baseline = choices[0][1]
    link, best = min(choices, key=rank)
    for router in sorted(baseline):
        yield {"plan": key, "link": link, "failed": router,
               "before": baseline[router], "after": best[router]}


def main(argv=None):
    import argparse
    import csv
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", help="limit output to one atlas ID")
    args = parser.parse_args(argv)
    plans = atlas.catalog()
    if args.plan is not None and args.plan not in plans:
        parser.error("unknown plan ID")
    writer = csv.DictWriter(sys.stdout, fieldnames=["plan", "link", "failed", "before", "after"],
                            lineterminator="\n")
    writer.writeheader()
    for key, plan in plans.items():
        if key == args.plan or (args.plan is None and len(plan["routers"]) == 6):
            writer.writerows(analyze(key, plan))


if __name__ == "__main__":
    main()
