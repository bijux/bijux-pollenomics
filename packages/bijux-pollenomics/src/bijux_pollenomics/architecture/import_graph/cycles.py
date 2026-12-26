"""Iterative directed graph components and verifiable cycle witnesses."""


def _strongly_connected_components(
    dependencies: dict[str, frozenset[str]],
) -> tuple[frozenset[str], ...]:
    """Find components iteratively, including graphs deeper than Python's stack."""
    visited: set[str] = set()
    finished: list[str] = []
    for root in sorted(dependencies):
        if root in visited:
            continue
        visited.add(root)
        stack = [(root, iter(sorted(dependencies[root])))]
        while stack:
            node, neighbors = stack[-1]
            neighbor = next(neighbors, None)
            if neighbor is None:
                finished.append(node)
                stack.pop()
            elif neighbor not in visited:
                visited.add(neighbor)
                stack.append((neighbor, iter(sorted(dependencies[neighbor]))))
    reverse: dict[str, set[str]] = {node: set() for node in dependencies}
    for node, outgoing in dependencies.items():
        for neighbor in outgoing:
            reverse[neighbor].add(node)
    visited.clear()
    components: list[frozenset[str]] = []
    for root in reversed(finished):
        if root in visited:
            continue
        component: set[str] = set()
        pending = [root]
        visited.add(root)
        while pending:
            node = pending.pop()
            component.add(node)
            for neighbor in sorted(reverse[node]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
        components.append(frozenset(component))
    return tuple(components)


def _cycle_witness(
    component: frozenset[str], dependencies: dict[str, frozenset[str]]
) -> tuple[str, ...]:
    """Return a closed, directed cycle, not an alphabetical component listing."""
    root = min(component)
    visited = {root}
    path = [root]
    stack = [(root, iter(sorted(dependencies[root] & component)))]
    while stack:
        _, neighbors = stack[-1]
        neighbor = next(neighbors, None)
        if neighbor is None:
            stack.pop()
            path.pop()
        elif neighbor == root:
            return (*path, root)
        elif neighbor not in visited:
            visited.add(neighbor)
            path.append(neighbor)
            stack.append((neighbor, iter(sorted(dependencies[neighbor] & component))))
    raise ValueError("strongly connected component has no directed cycle")
