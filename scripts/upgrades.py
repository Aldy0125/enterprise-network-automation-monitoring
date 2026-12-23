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
