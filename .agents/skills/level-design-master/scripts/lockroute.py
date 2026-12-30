"""Mesurer la sortie la plus rapide d’une grille avec prises facultatives et verrous permanents."""

from collections import defaultdict, deque
from heapq import heappop, heappush

from audit import check, fields, named
from design_cli import finish, integer, run


def prepare(plan):
    fields(plan, "name grid start exit keys locks required step_ms min_ms", "max_states", "Trajet")
    check(named(plan["name"]), "Nom de parcours requis")
    grid = plan["grid"]
    check(isinstance(grid, list) and grid and isinstance(grid[0], str) and grid[0], "Grille vide")
    width, height = len(grid[0]), len(grid)
    check(width*height <= 262144 and all(isinstance(row, str) and len(row) == width
          and set(row) <= set("#F.=D") for row in grid), "Grille non rectangulaire, trop grande ou case inconnue")
    integer(plan["step_ms"], "step_ms", 1)
    integer(plan["min_ms"], "min_ms")
    integer(plan.get("max_states", 1000000), "max_states", 1, 1000000)
    stride = width + 2

    def point(at, key):
        check(isinstance(at, list) and len(at) == 2 and all(type(n) is int for n in at),
              f"Coordonnées entières [x, y] attendues • {key}")
        x, y = at
        check(0 <= x < width and 0 <= y < height and grid[y][x] not in "#F",
              f"Emplacement hors grille ou obstrué • {key}")
        return (y+1)*stride+x+1

    start, end = point(plan["start"], "start"), point(plan["exit"], "exit")
    keys = plan["keys"]
    check(isinstance(keys, dict) and len(keys) <= 16 and all(map(named, keys)), "Jusqu’à 16 objectifs nommés")
    bits = {key: 1 << i for i, key in enumerate(sorted(keys))}

    def mask(items):
        check(isinstance(items, list) and all(named(k) and k in bits for k in items)
              and len(items) == len(set(items)), "Liste d’objectifs inconnus ou répétés")
        return sum(bits[k] for k in items)

    pickups = defaultdict(list)
    for key in bits:
        item = keys[key]
        fields(item, "at use_ms", "", key)
        pos = point(item["at"], key)
        check(pos != end, "Une sortie immédiate ne peut pas servir de point de collecte")
        pickups[pos].append((key, bits[key], integer(item["use_ms"], key)))
    locks = plan["locks"]
    check(isinstance(locks, list) and len(locks) <= 1024, "Liste de verrous invalide")
    guards = {}
    for lock in locks:
        fields(lock, "at needs", "", "Verrou")
        pos = point(lock["at"], "Verrou")
        guards[pos] = guards.get(pos, 0) | mask(lock["needs"])
    check(not guards.get(start), "Départ placé sur une case verrouillée")
    check(len({start, end} | pickups.keys() | guards.keys()) <= 64, "Découper la grille en secteurs de 64 repères")
    return stride, start, end, pickups, guards, bits, mask(plan["required"])


def network(grid, stride, markers):
    """Chaque arc s’arrête au premier repère. Aucun verrou ni sortie ne peut être enjambé."""
    border = "#" * stride
    board = border + "".join("#"+row+"#" for row in grid) + border
    offsets = (1, stride, -1, -stride)
    cache = {}

    def links(origin):
        if origin not in cache:
            parent = bytearray(len(board))
            parent[origin] = 255
            queue, edges, steps = deque([origin]), [], 0
            while queue:
                steps += 1
                for _ in range(len(queue)):
                    here = queue.popleft()
                    for code, delta in enumerate(offsets, 1):
                        nxt = here+delta
                        if parent[nxt] or board[nxt] in "#F":
                            continue
                        parent[nxt] = code
                        if nxt in markers:
                            edges.append((nxt, steps))
                        else:
                            queue.append(nxt)
            cache[origin] = edges, parent
        return cache[origin][0]

    def segment(origin, dest):
        parent = cache[origin][1]
        result = []
        while dest != origin:
            result.append(dest)
            dest -= offsets[parent[dest]-1]
        return reversed(result)

    return links, segment


def audit(plan):
    stride, start, end, pickups, guards, bits, required = prepare(plan)
    links, segment = network(plan["grid"], stride, {start, end} | pickups.keys() | guards.keys())
    step = plan["step_ms"]
    cap = plan.get("max_states", 1000000)
    initial = (start, 0)
    best, previous = {initial: 0}, {initial: None}
    pending = [(0, initial)]
    first = good = bypass = None
    available, work = 0, 0
    complete, issues = True, []

    def move(state, cost, key=None):
        nonlocal work
        work += 1
        if work > 8000000 or (state not in best and len(best) >= cap):
            return False
        if state not in best or cost < best[state]:
            best[state] = cost
            previous[state] = current, key
            heappush(pending, (cost, state))
        return True

    while pending:
        elapsed, current = heappop(pending)
        if elapsed != best[current]:
            continue
        here, held = current
        available |= held
        if here == end:
            first = first or current
            if held & required == required:
                good = good or current
            else:
                bypass = bypass or current
            if good and (bypass or not required):
                break
            continue
        for key, bit, delay in pickups.get(here, ()):
            if not held & bit and not move((here, held | bit), elapsed+delay, key):
                complete = False
                break
        if not complete:
            break
        for pos, distance in links(here):
            need = guards.get(pos, 0)
            if need & held == need and not move((pos, held), elapsed+distance*step):
                complete = False
                break
        if not complete:
            break

    def xy(pos):
        return [pos % stride - 1, pos // stride - 1]

    def missing(held):
        return [key for key, bit in bits.items() if required & bit and not held & bit]

    def trace(goal):
        if goal is None:
            return None
        chain, node = [], goal
        while previous[node]:
            prev, key = previous[node]
            chain.append((prev, node, key))
            node = prev
        path, actions = [xy(start)], []
        for prev, node, key in reversed(chain):
            if key is None:
                path.extend(xy(p) for p in segment(prev[0], node[0]))
            else:
                actions.append(dict(id=key, step=len(path)-1, at=xy(node[0]),
                                    begin_ms=best[prev], end_ms=best[node]))
        movement = (len(path)-1)*step
        return dict(path=path, steps=len(path)-1, time_ms=best[goal], move_ms=movement,
                    use_ms=best[goal]-movement, actions=actions, order=[a["id"] for a in actions],
                    missing=missing(goal[1]))

    blocked, inaccessible = [], None
    if not complete:
        issues.append(dict(code="SEARCH_LIMIT", detail=f"Recherche incomplète après {len(best)} états "
                           f"et {work} transitions examinées"))
    elif not good:
        inaccessible = missing(available)
        for pos, needs in sorted(guards.items()):
            if needs & ~available:
                blocked.append(dict(at=xy(pos), missing=[k for k, b in bits.items() if b & needs & ~available]))
        label = "Sortie inaccessible" if not first else "Aucune sortie avec tous les objectifs requis"
        if inaccessible:
            label += " • hors d’atteinte avant la sortie • " + ", ".join(inaccessible)
        issues.append(dict(code="EXIT_BLOCKED" if not first else "REQUIRED_BLOCKED", detail=label))
    if bypass:
        issues.append(dict(code="BYPASS", detail=f"Sortie en {best[bypass]} ms sans "
                           + ", ".join(missing(bypass[1]))))
    if first and best[first] < plan["min_ms"]:
        issues.append(dict(code="ROUTE_SHORT", detail=f"Sortie en {best[first]} ms pour "
                           f"{plan['min_ms']} ms visées"))
    compliant, alternate = trace(good), trace(bypass)
    return finish(plan["name"], issues, complete=complete, states=len(best),
                  fastest=compliant if first == good else alternate, compliant=compliant,
                  bypass=alternate, inaccessible_required=inaccessible, blocked_locks=blocked)


def render(report):
    rows = [f"États distincts • {report['states']}"]
    for key, title in (("fastest", "Meilleur temps"), ("compliant", "Objectifs accomplis"),
                       ("bypass", "Contournement")):
        result = report[key]
        if result:
            actions = " → ".join(result["order"]) or "aucune prise"
            rows.append(f"{title} • {result['time_ms']} ms • {result['steps']} pas • {actions}")
    for lock in report["blocked_locks"]:
        rows.append(f"Verrou en {lock['at']} • manque " + ", ".join(lock["missing"]))
    return "\n".join(rows)


if __name__ == "__main__":
    raise SystemExit(run(audit, render, __doc__))
