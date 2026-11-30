#!/usr/bin/env python3
"""Exact Daevanion plans (needs highspy). stdin: {rid: {fp, model}} from `dvplan.js --models`;
argv[1] (file): {rid: {few: [[tile]*4], best: [[tile]*4], proven}}, tiles (row*100+col) to flip per board.
One model over all four boards: tiles open or closed, every board connected to Start (flow), shared points, and each
skill valued by its total level, so the solver chooses which board supplies a level and which routes carry it."""
import json, sys, highspy

LIMIT = 40      # seconds per plan
TIE = 0.04      # "best board": a click must be worth it, so tiny shuffles (MP for Crit Resist, Defense for HP) are left alone


def solve(m, pen):
    N, inf = m["nodes"], highspy.kHighsInf
    h = highspy.Highs(); h.setOptionValue("output_flag", False); h.setOptionValue("time_limit", float(LIMIT)); h.setOptionValue("mip_rel_gap", 1e-6)
    count = [0]
    def var(up, cost, integer):
        h.addVar(0, up); j = count[0]; count[0] += 1
        if cost: h.changeColCost(j, cost)
        if integer: h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
        return j
    def row(lo, up, terms): h.addRow(lo, up, len(terms), [a for a, _ in terms], [float(b) for _, b in terms])
    x = [None if n["st"] else var(1, -(n["sv"] + (pen if n["o"] else -pen)), True) for n in N]
    row(0, m["budget"], [(x[i], n["cost"]) for i, n in enumerate(N) if not n["st"]])
    for name, vals in m["V"].items():
        z = [var(1, -v, True) for v in vals]
        row(1, 1, [(j, 1) for j in z])
        row(0, 0, [(j, k) for k, j in enumerate(z) if k] + [(x[i], -1) for i, n in enumerate(N) if n["sk"] == name])
    size = {}
    for n in N: size[n["b"]] = size.get(n["b"], 0) + (0 if n["st"] else 1)
    inn, out, arc = [[] for _ in N], [[] for _ in N], {}
    for i, n in enumerate(N):
        for j in n["adj"]:
            if N[j]["st"]: continue
            y, f = var(1, 0, True), var(size[n["b"]], 0, False)
            arc[i, j] = y; inn[j].append((y, f)); out[i].append((y, f))
            row(-inf, 0, [(f, 1), (y, -size[n["b"]])])
            if not n["st"]: row(-inf, 0, [(y, 1), (x[i], -1)])
    for i, n in enumerate(N):
        if n["st"]: continue
        row(0, 0, [(y, 1) for y, _ in inn[i]] + [(x[i], -1)])
        row(0, 0, [(f, 1) for _, f in inn[i]] + [(f, -1) for _, f in out[i]] + [(x[i], -1)])
        for j in n["adj"]:
            if j > i and not N[j]["st"]: row(-inf, 0, [(arc[i, j], 1), (arc[j, i], 1), (x[i], -1)])
    h.run()
    if h.getInfo().primal_solution_status != 2: return None, False
    sol = h.getSolution().col_value
    op = [True if n["st"] else sol[x[i]] > 0.5 for i, n in enumerate(N)]
    # never trust the solver blindly: points and connection are checked again
    assert sum(n["cost"] for i, n in enumerate(N) if op[i]) <= m["budget"]
    for b in size:
        s = next(i for i, n in enumerate(N) if n["b"] == b and n["st"]); seen, q = {s}, [s]
        while q:
            for y in N[q.pop()]["adj"]:
                if op[y] and y not in seen: seen.add(y); q.append(y)
        assert all(i in seen for i, n in enumerate(N) if n["b"] == b and op[i])
    return op, h.getModelStatus() == highspy.HighsModelStatus.kOptimal


def flips(m, op):
    r = [[], [], [], []]
    for i, n in enumerate(m["nodes"]):
        if not n["st"] and bool(op[i]) != bool(n["o"]): r[n["b"]].append(n["key"])
    return r


res = {}
for rid, d in json.load(sys.stdin).items():
    try:
        m = d["model"]; a, pa = solve(m, m["change"]); b, pb = solve(m, TIE)
        if a and b: res[rid] = {"few": flips(m, a), "best": flips(m, b), "proven": bool(pa and pb)}
    except Exception as ex:
        print("%s: %s" % (rid, ex), file=sys.stderr)
json.dump(res, open(sys.argv[1], "w"))   # a file, because the solver prints a banner to stdout
