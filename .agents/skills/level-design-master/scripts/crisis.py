"""Rejouer les décisions d’une crise chronométrée et reprendre sans doubler une récompense."""

from collections import defaultdict, deque
from dataclasses import dataclass
from hashlib import sha256
import json
from time import monotonic_ns

from audit import check, fields, named, unique
from design_cli import finish, integer, run


def label(value):
    return named(value) and len(value) <= 120


def names(items, title):
    check(isinstance(items, list) and len(items) <= 64 and all(map(label, items))
          and len(set(items)) == len(items), f"Liste de noms distincts requise • {title}")
    return frozenset(items)


def check_table(table, low, high, title):
    check(isinstance(table, dict) and low <= len(table) <= high and all(map(label, table)),
          f"De {low} à {high} entrées nommées • {title}")


def validate(spec):
    fields(spec, "name build start locations initial required deadline_ms reaction_ms rewards events actions outcomes",
           "permanent max_states", "Crise")
    check(label(spec["name"]) and label(spec["build"]), "Nom et version requis")
    loc, actions = spec["locations"], spec["actions"]
    check_table(loc, 2, 64, "Lieux")
    check(all(map(label, loc.values())) and label(spec["start"]) and spec["start"] in loc, "Lieu invalide")
    integer(spec["deadline_ms"], "deadline_ms", 1)
    integer(spec["reaction_ms"], "reaction_ms")
    integer(spec.get("max_states", 2500), "max_states", 1, 5000)
    check_table(actions, 1, 96, "Actions")
    check_table(spec["outcomes"], 1, 16, "Issues")
    check_table(spec["rewards"], 0, 64, "Récompenses")
    for key, pts in spec["rewards"].items():
        integer(pts, key, 1)
    created = set(names(spec["initial"], "Situation de départ"))
    permanent = names(spec.get("permanent", []), "Changements irréversibles")
    used = set(names(spec["required"], "Obligations") | permanent)

    def flags(item, key):
        a,b,c,d = (names(item.get(k, []), key) for k in ("needs","without","grant","remove"))
        check(not a & b and not c & d, "Conditions ou effets contradictoires • "+key)
        check(not d & permanent, "Effacement d’un changement irréversible • "+key)
        used.update(a,b,d)
        created.update(c)
        if "reward" in item:
            check(label(item["reward"]) and item["reward"] in spec["rewards"], "Récompense inconnue • "+key)

    ends = set()
    for key, o in spec["outcomes"].items():
        fields(o, "at label", "needs without", key)
        at = o["at"]
        check(label(at) and at in loc and at != spec["start"] and at not in ends and label(o["label"]),
              "Chaque fin demande un lieu distinct et un libellé • "+key)
        ends.add(at)
        flags(o, key)
    events = spec["events"]
    check(isinstance(events, list) and len(events) <= 64, "Jusqu’à 64 incidents")
    seen, previous = set(), 0
    effects = " needs without grant remove reward"
    for event in events:
        fields(event, "id label at_ms", effects, "Incident")
        key = event["id"]
        check(label(key) and key not in seen and label(event["label"]), "Incident sans nom ou répété")
        seen.add(key)
        previous = integer(event["at_ms"], key, max(1,previous))
        flags(event, key)
    for key, action in actions.items():
        fields(action, "label from to ms", "signal repeatable"+effects, key)
        check(label(action["label"]) and all(label(action[k]) and action[k] in loc for k in ("from","to"))
              and action["from"] not in ends, "Lieu ou libellé de commande invalide • "+key)
        integer(action["ms"], key, 1)
        check(type(action.get("repeatable", False)) is bool, "repeatable doit être booléen")
        if "signal" in action:
            signal = action["signal"]
            fields(signal, "label at_ms until_ms", "", key)
            check(label(signal["label"]), "Signal sans description • "+key)
            start = integer(signal["at_ms"], key)
            integer(signal["until_ms"], key, start)
        flags(action, key)
    check(used <= created, "Conditions inconnues • "+", ".join(sorted(used-created)))
    check(len(created) <= 64, "Séparer les séquences de plus de 64 états binaires")


@dataclass(frozen=True)
class State:
    location: str
    time: int
    entered: int
    flags: frozenset
    claimed: frozenset
    done: frozenset


def _initial(s):
    return State(s["start"], 0, 0, frozenset(s["initial"]), frozenset(), frozenset())


def _holds(rule, flags):
    return all(k in flags for k in rule.get("needs", ())) and flags.isdisjoint(rule.get("without", ()))


def _effect(rule, flags, claimed):
    flags = flags.difference(rule.get("remove", ())).union(rule.get("grant", ()))
    if "reward" in rule:
        claimed = claimed | {rule["reward"]}
    return flags, claimed


def _ending(s, state):
    for key, rule in s["outcomes"].items():
        if rule["at"] == state.location:
            return key, (_holds(rule, state.flags) and set(s["required"]) <= state.flags)
    return None, False


def _snapshot(s, state):
    ending, ok = _ending(s, state)
    return dict(location=state.location, at_ms=state.time, remaining_ms=s["deadline_ms"]-state.time,
                flags=sorted(state.flags), rewards=sorted(state.claimed), done=sorted(state.done),
                points=sum(s["rewards"][k] for k in state.claimed), outcome=ending, success=ok,
                expired=not ending and state.time == s["deadline_ms"])


def _transition(s, state, key, delay):
    """Les événements à l’instant exact d’une arrivée s’appliquent avant la commande."""
    if _ending(s,state)[0] or state.time >= s["deadline_ms"]:
        return None, "finished"
    end_limit = s["deadline_ms"]
    depart = state.time + delay
    action = None if key is None else s["actions"][key]
    cue = None
    if action:
        if action["from"] != state.location or key in state.done:
            return None, "unavailable"
        cue = action.get("signal")
        if cue:
            end_limit = min(end_limit, cue["until_ms"])
            depart = max(depart, max(state.entered, cue["at_ms"])+s["reaction_ms"])
    end = depart + (action["ms"] if action else 0)
    if end > end_limit:
        return None, "window" if cue and end_limit == cue["until_ms"] else "deadline"
    flags, claimed = state.flags, state.claimed
    fired = []

    def advance(lo, hi, check_during):
        nonlocal flags, claimed
        for e in s["events"]:
            if lo < e["at_ms"] <= hi and _holds(e,flags):
                flags, claimed = _effect(e, flags, claimed)
                fired.append(e["id"])
                if check_during and not _holds(action, flags):
                    return False
        return True

    advance(state.time, depart, False)
    done, place, entered = state.done, state.location, state.entered
    closing_event = None
    if action:
        if not _holds(action,flags):
            return None, "conditions"
        if not advance(depart, end, True):
            return None, "interrupted"
        # Si la commande était décalée, le premier incident supprimant un prérequis
        # fermerait le passage dès sa propre milliseconde. Seul l'intervalle continu
        # de départs admissibles à partir du départ courant est mesuré.
        future = flags
        for event in s["events"]:
            cur = event["at_ms"]
            if end < cur <= end_limit and _holds(event,future):
                future, _ = _effect(event,future,claimed)
                if not _holds(action,future):
                    end_limit, closing_event = cur-1, event["id"]
                    break
        flags, claimed = _effect(action, flags, claimed)
        if not action.get("repeatable"):
            done = done | {key}
        place, entered = action["to"], end
    next_state = State(place,end,entered,flags,claimed,done)
    return next_state, dict(action=key, depart_ms=depart, end_ms=end, wait_ms=depart-state.time,
                            active_ms=end-depart, margin_ms=end_limit-end, events=fired, closing_event=closing_event,
                            grant=sorted(flags-state.flags), remove=sorted(state.flags-flags),
                            gain=sum(s["rewards"][k] for k in claimed-state.claimed))

def _encode(data):
    return json.dumps(data, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",",":"))


def _save(s, state, commands):
    return dict(schema=1, build=s["build"], spec_id=sha256(_encode(s).encode("ascii")).hexdigest(),
                revision=len(commands), commands=commands, state=_snapshot(s,state))


def start(spec):
    """Créer une sauvegarde JSON prête à sérialiser."""
    validate(spec)
    return _save(spec, _initial(spec), [])


def _command(s, key, delay):
    integer(delay, "delay_ms")
    check((key is None and delay > 0) or (label(key) and key in s["actions"]), "Commande invalide")
    return dict(action=key,delay_ms=delay)


def _restore(s, saved):
    validate(s)
    fields(saved, "schema build spec_id revision commands state", "", "Sauvegarde")
    history = saved["commands"]
    check(isinstance(history,list) and len(history) <= 5000 and len(history) == saved["revision"],
          "Journal de commandes invalide")
    state = _initial(s)
    for row in history:
        fields(row, "action delay_ms", "", "Commande")
        _command(s,row["action"],row["delay_ms"])
        state, reason = _transition(s,state,row["action"],row["delay_ms"])
        check(state is not None, f"Commande impossible à la reprise • {reason}")
    check(_encode(saved) == _encode(_save(s,state,history)), "Version, scénario ou état de sauvegarde incohérent")
    return state


def dump(spec, saved):
    _restore(spec, saved)
    return _encode(saved)


def load(spec, text):
    check(isinstance(text,str) and len(text) <= 8_000_000, "Sauvegarde absente ou trop volumineuse")
    saved = json.loads(text, object_pairs_hook=unique)
    _restore(spec,saved)
    return saved


def step(spec, saved, action, *, revision=None, delay_ms=0):
    """Appliquer une commande à la révision lue. Rejouer le même envoi est sans effet."""
    state = _restore(spec,saved)
    cmd = _command(spec,action,delay_ms)
    if revision is not None:
        integer(revision, "revision", 0, saved["revision"])
        if revision < saved["revision"]:
            check(saved["commands"][revision] == cmd, "Conflit de révision")
            return saved
    check(saved["revision"] < 5000, "Découper le journal par séquence")
    result, info = _transition(spec,state,action,delay_ms)
    check(result is not None, f"Commande refusée • {info}")
    return _save(spec,result,saved["commands"]+[cmd])


def options(spec, saved):
    """Sélection des commandes à leur départ le plus tôt possible."""
    state = _restore(spec,saved)
    result = []
    for key in sorted(spec["actions"]):
        after, info = _transition(spec,state,key,0)
        if after is not None:
            result.append(dict(info, state=_snapshot(spec,after)))
    return result


class Live:
    """L’horloge monotone facture la réflexion en plus de la durée simulée des actions."""

    def __init__(self, spec, saved=None, clock=monotonic_ns):
        self.spec = spec
        self.saved = start(spec) if saved is None else load(spec,dump(spec,saved))
        self.clock = clock
        self.origin = clock()

    def _elapsed(self):
        diff = self.clock()-self.origin
        check(type(diff) is int and diff >= 0, "Horloge invalide")
        return diff//1_000_000

    def snapshot(self):
        s = self.saved
        if s["state"]["outcome"]:
            return s
        delay = min(s["state"]["remaining_ms"], self._elapsed())
        return step(self.spec,s,None,delay_ms=delay) if delay else s

    def act(self, action):
        self.saved = step(self.spec,self.saved,action,delay_ms=self._elapsed())
        self.origin = self.clock()
        return self.saved


def audit(spec):
    validate(spec)
    cap = spec.get("max_states",2500)
    root = _initial(spec)
    states, ids, graph = [root], {root:0}, []
    parent, back = [(None,None)], defaultdict(set)
    wins, misses, hazards = {}, {}, {}
    actions_seen, good = set(), set()
    complete, edge_count = True, 0
    by_site = defaultdict(list)
    for key in sorted(spec["actions"]):
        by_site[spec["actions"][key]["from"]].append(key)

    def witness(index):
        seq, path = [], []
        while index is not None:
            path.append(index)
            index, edge = parent[index]
            if edge:
                seq.append(edge)
        entry = graph[path[0]]
        return dict(path=path[::-1], order=[e["action"] for e in reversed(seq)], at_ms=entry["at_ms"],
                    points=entry["points"], rewards=entry["rewards"],
                    active_ms=sum(e["active_ms"] for e in seq), wait_ms=sum(e["wait_ms"] for e in seq),
                    events=[event for e in reversed(seq) for event in e["events"]])

    # Toute commande prend du temps. Le graphe peut revisiter un lieu, jamais le même état temporel.
    for index,state in enumerate(states):
        row = dict(_snapshot(spec,state),id=index,choices=[],blocked={})
        graph.append(row)
        if row["outcome"]:
            dest = wins if row["success"] else misses
            tag = row["outcome"]
            if tag not in dest or row["at_ms"] < graph[dest[tag]]["at_ms"]:
                dest[tag] = index
            if row["success"]:
                good.add(index)
            continue
        if not complete:
            continue
        for key in by_site[state.location]:
            after, info = _transition(spec,state,key,0)
            if after is None:
                if info != "unavailable":
                    row["blocked"][key] = info
                    if info in ("deadline","window","interrupted"):
                        hazards.setdefault(key,(index,info))
                continue
            if edge_count >= 12000 or (after not in ids and len(states) >= cap):
                complete = False
                break
            if after not in ids:
                ids[after] = len(states)
                states.append(after)
                parent.append((index,info))
            nxt = ids[after]
            back[nxt].add(index)
            row["choices"].append(dict(info,target=nxt))
            actions_seen.add(key)
            edge_count += 1
    pending = deque(good)
    while pending:
        for index in back[pending.popleft()]:
            if index not in good:
                good.add(index)
                pending.append(index)

    for node in graph:
        node["can_finish"] = True if node["id"] in good else False if complete else None
    issues = []

    def issue(code,detail):
        issues.append(dict(code=code,detail=detail))

    dead, trap = [], None
    if not complete:
        issue("CRISIS_LIMIT", f"Exploration suspendue après {len(graph)} états et {edge_count} transitions")
    else:
        for ending in sorted(spec["outcomes"].keys()-wins.keys()):
            issue("CRISIS_ENDING", "Aucun trajet conforme à départs immédiats • "+ending)
        dead = [n["id"] for n in graph if not n["choices"] and not n["outcome"]]
        if dead:
            trap = witness(dead[0])
            node = graph[dead[0]]
            issue("CRISIS_DEAD", f"{len(dead)} impasses • dont {node['location']} à {node['at_ms']} ms")
        for key in sorted(spec["actions"].keys()-actions_seen):
            if key in hazards:
                index, reason = hazards[key]
                what = {"deadline":"délai global","window":"fenêtre du signal","interrupted":"passage interrompu"}
                issue("CRISIS_TIMING", f"{key} • {what[reason]} depuis {graph[index]['at_ms']} ms")
            else:
                issue("CRISIS_UNUSED", f"Commande jamais activable • {key}")
    for key, index in misses.items():
        issue("CRISIS_BYPASS", f"Sortie {key} sans respecter les obligations à {graph[index]['at_ms']} ms")
    best = min(wins.values(),key=lambda i: graph[i]["at_ms"]) if wins else None
    rewarded = min((n for n in graph if n["success"]), key=lambda n: (-n["points"], n["at_ms"]), default=None)
    return finish(spec["name"], issues, complete=complete, states=len(graph), transitions=edge_count,
                  policy="earliest", best_score=witness(rewarded["id"]) if rewarded else None,
                  locations=spec["locations"], actions=spec["actions"], events=spec["events"],
                  endings=spec["outcomes"], deadline_ms=spec["deadline_ms"], reaction_ms=spec["reaction_ms"],
                  possible=True if wins else (False if complete else None), graph=graph,
                  outcomes={k:witness(i) for k,i in wins.items()}, bypasses={k:witness(i) for k,i in misses.items()},
                  fastest=witness(best) if best is not None else None, dead_ends=dead if complete else None, trap=trap)


def render(result):
    lines = [f"{result['states']} états • {result['transitions']} transitions"]
    for key,w in result["outcomes"].items():
        lines.append(f"{key} • {w['at_ms']/1000:g} s dont {w['wait_ms']/1000:g} s d’attente et réaction "
                     f"• {w['points']} points • "+" → ".join(w["order"]))
    if result["trap"]:
        lines.append("Impasse • "+" → ".join(result["trap"]["order"]))
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(run(audit,render,__doc__))
