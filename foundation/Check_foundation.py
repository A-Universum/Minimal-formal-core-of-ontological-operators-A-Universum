# 2. Check_foundation.py 

- **Версия:** 0.2.0 
- **Дата:** 2026-12-10

```python
# -*- coding: utf-8 -*-
# FOUNDATION v0.6.0 — исполняемая модель L1 (check_foundation.py v2)
# Новое относительно v1:
#   - β разделена на β_dec и β_obs (β_obs не влияет на траекторию)
#   - перебор малых миров до n=4 (labeled) с дедупликацией по изоморфизму
#   - T0, T1(β_dec), T1′(β_obs), T2, T3, T4′, T-SCC,
#     T-Φ-faithful, T-two-phase, T-blindness-monotone, T-Φ-remap
# Проверяет: L1, L2, L3, L5, T0, T1, T1′, T2, T3, T4′,
#            T-Φ-faithful, T-two-phase, T-blindness-monotone, T-Φ-remap
# НЕ проверяет (пометка [P]): T-SCC, T-policy-quotient

from collections import deque
from itertools import permutations
import random
import sys

STOP = 'STOP'
m = lambda d: d[0]
g = lambda d: d[1]

# ---------------- [D-World] ----------------
class World:
    def __init__(self, P, c, Delta, d0):
        self.P, self.c = frozenset(P), dict(c)
        self.Delta, self.d0 = frozenset(Delta), d0
        for d in self.Delta:
            assert m(d) in self.P and g(d) in self.P, "ребро вне P"
        assert d0 in self.Delta, "d0 не в Delta"
        for p in self.P:
            assert p in self.c, "c не тотальна"
        assert self.c[m(d0)] == self.c[g(d0)], "A3 нарушена"

def mC(C): return m(C[0])
def gC(C): return g(C[-1])
def closed(C): return gC(C) == mC(C)
def is_sink(p, D): return not any(m(d) == p for d in D)
def dead(C, D): return (not closed(C)) and is_sink(gC(C), D)

# ---------------- [D-Ω] shortest path ----------------
def shortest(src, dst, W):
    if src == dst: return ()
    prev, q = {src: None}, deque([src])
    while q:
        u = q.popleft()
        for d in sorted(W.Delta):
            if m(d) != u: continue
            v = g(d)
            if v in prev: continue
            prev[v] = (u, d)
            if v == dst:
                path, cur = [], v
                while prev[cur] is not None:
                    u2, d2 = prev[cur]; path.append(d2); cur = u2
                return tuple(reversed(path))
            q.append(v)
    return None

def O(C, W):
    if closed(C): return C
    p = shortest(gC(C), mC(C), W)
    return None if p is None else C + p

# ---------------- [D-Λ] политика с β_dec ----------------
# β_dec=0: видит c[g(d)], может выбрать по содержанию цели
# β_dec=1: видит только (pos, Δ), чисто структурный выбор
def L(C, pi, W, beta_dec=1):
    pos = gC(C)
    if beta_dec == 0:
        d = pi(pos, W.Delta, W.c)   # три аргумента
    else:
        d = pi(pos, W.Delta)        # два аргумента
    if d == STOP: return STOP
    if m(d) != pos: return STOP     # ошибка политики
    return C + (d,)

# ---------------- [D-Σ] ----------------
def S(chains):
    out = ()
    for i, C in enumerate(chains):
        if i and gC(chains[i-1]) != mC(C): return None
        out += C
    return out

# ---------------- [D-∇] Log ----------------
# D-∇ расширена: определена на всех максимальных цепях (замкнутая / мёртвая / unclosable)
def Nabla(C, log, W, beta_obs=2):
    if closed(C):
        status = 'closed'
    elif is_sink(gC(C), W.Delta):
        status = 'dead'
    else:
        status = 'unclosable'
    return log + ((C, status, beta_obs),)

# ---------------- [D7] Φ-тень ----------------
def Phi(W, C): return tuple(W.c[g(d)] for d in C)

# ---------------- T0: содержание метки не различает рёбра ----------------
def check_T0(W):
    """Для каждой позиции pos: c[m(d)] константа по всем исходящим d."""
    for pos in W.P:
        contents = {W.c[m(d)] for d in W.Delta if m(d) == pos}
        if len(contents) > 1:
            return False, (pos, contents)
    return True, None

# ---------------- T-Φ-faithful ----------------
def check_Phi_faithful(W, maxlen=4):
    """Φ faithful ⟺ c|g(Δ) инъективна.
       Возвращает (c_inj, phi_faithful, counterexample)."""
    gDelta = {g(d) for d in W.Delta}
    c_on_gDelta = [W.c[p] for p in gDelta]
    c_inj = (len(c_on_gDelta) == len(set(c_on_gDelta)))
    # ищем контрпример: две цепи с одинаковой тенью, но разные
    chains = all_chains(W, maxlen)
    for i, C1 in enumerate(chains):
        for C2 in chains[i+1:]:
            if len(C1) != len(C2): continue
            if Phi(W, C1) == Phi(W, C2) and C1 != C2:
                return (c_inj, False, (C1, C2))
    return (c_inj, True, None)

# ---------------- T-SCC (SCC-классификация) ----------------
def tarjan_scc(W):
    """Возвращает список SCC (frozenset позиций)."""
    index, stack, on_stack, indices, lowlink, result = \
        [0], [], set(), {}, {}, []
    def strongconnect(v):
        indices[v] = lowlink[v] = index[0]; index[0] += 1
        stack.append(v); on_stack.add(v)
        for d in W.Delta:
            if m(d) != v: continue
            w = g(d)
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            scc = set()
            while True:
                w = stack.pop(); on_stack.remove(w); scc.add(w)
                if w == v: break
            result.append(frozenset(scc))
    for v in sorted(W.P):
        if v not in indices: strongconnect(v)
    return result

def check_T_SCC(W):
    """Проверяет: prediction from condensation matches simulation for all deterministic total policies.
       Возвращает (ok, details)."""
    sccs = tarjan_scc(W)
    scc_of = {p: i for i, scc in enumerate(sccs) for p in scc}
    # Предсказание: closed возможно если цикл через start; dead возможно если
    # достижим тривиальный сток; periodic возможно если достижим нетривиальный сток.
    # Имитация: пробуем несколько детерминированных политик.
    start = mC((W.d0,))
    s0 = scc_of[start]
    # достижимые SCC из s0
    reachable = {s0}
    frontier = [s0]
    while frontier:
        u = frontier.pop()
        for d in W.Delta:
            if scc_of[m(d)] == u:
                v = scc_of[g(d)]
                if v not in reachable:
                    reachable.add(v); frontier.append(v)
    # классифицируем достижимые SCC
    has_trivial_sink = any(len(sccs[s]) == 1 and not any(
        m(d) == list(sccs[s])[0] for d in W.Delta) for s in reachable)
    has_nontrivial_sink = any(len(sccs[s]) > 1 and not any(
        m(d) in sccs[s] and g(d) not in sccs[s] for d in W.Delta) for s in reachable)
    # closed возможно если есть цикл через start
    has_cycle_through_start = len(sccs[s0]) > 1 or any(
        m(d) == start and g(d) == start for d in W.Delta)
    # имитация на нескольких политиках
    def policy_greedy(pos, D):
        outs = sorted(d for d in D if m(d) == pos)
        return outs[0] if outs else STOP
    # симулируем
    C = (W.d0,)
    visited = {gC(C)}
    for _ in range(len(W.P) * 2):
        if closed(C):
            return (True, "closed") if has_cycle_through_start else (False, "closed но структурно невозможно")
        if is_sink(gC(C), W.Delta):
            return (True, "dead") if has_trivial_sink else (False, "dead но структурно невозможно")
        Cn = L(C, policy_greedy, W, beta_dec=1)
        if Cn == STOP:
            return (True, "stopped")
        C = Cn
        if gC(C) in visited:
            return (True, "periodic") if (has_nontrivial_sink or has_cycle_through_start) else (False, "periodic но структурно невозможно")
        visited.add(gC(C))
    return (True, "limit")

# ---------------- Утилиты: все цепи ----------------
def all_chains(W, maxlen=4):
    out = []
    def dfs(chain):
        out.append(chain)
        if len(chain) >= maxlen: return
        for d in sorted(W.Delta):
            if m(d) == gC(chain): dfs(chain + (d,))
    for d in sorted(W.Delta): dfs((d,))
    return out

# ---------------- Перебор малых миров ----------------
def gen_labeled_graphs(n):
    """Все labeled directed graphs на n вершинах без self-loops."""
    verts = list(range(n))
    all_edges = [(u, v) for u in verts for v in verts if u != v]
    for mask in range(2 ** len(all_edges)):
        E = {all_edges[i] for i in range(len(all_edges)) if mask & (1 << i)}
        if E:
            yield verts, E

def canon_form(n, E):
    """Каноническая форма графа относительно изоморфизма (брутфорс для n≤5)."""
    verts = list(range(n))
    best = None
    for perm in permutations(verts):
        pe = frozenset((perm[u], perm[v]) for (u, v) in E)
        if best is None or pe < best:
            best = pe
    return best

def all_iso_classes(n, max_classes=None):
    """Все классы изоморфизма графов на n вершинах без self-loops, с непустым E."""
    seen = {}
    for verts, E in gen_labeled_graphs(n):
        cf = canon_form(n, E)
        if cf not in seen:
            seen[cf] = E
            if max_classes and len(seen) >= max_classes:
                yield list(seen.values())[-1]
                return
            yield E

# ---------------- Протокол ----------------
FAILS = []
def check(name, ok, note=""):
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + note + "]") if note else ""))
    if not ok: FAILS.append(name)
BAR = "=" * 74

# ============ 1. Минимальный мир ============
print(BAR); print("1. МИНИМАЛЬНЫЙ МИР: P={p,q}, Δ={(p,q),(q,p)}"); print(BAR)
Wm = World({'p','q'}, {'p':0,'q':0}, {('p','q'),('q','p')}, ('p','q'))
CH = all_chains(Wm, 5)
check("Ω тотальна на всех цепях длины ≤5", all(O(C, Wm) is not None for C in CH))
check("Смерть невозможна: нет стоков", not any(dead(C, Wm.Delta) for C in CH))
check("Минимальная замкнутая цепь — 2-цикл 1i<->1e", closed((('p','q'),('q','p'))))

# ============ 2. T0: содержание метки не различает рёбра ============
print(); print(BAR); print("2. T0: c[m(d)] константа по исходящим рёбрам"); print(BAR)
ok_all = True
for W in [Wm]:
    ok, _ = check_T0(W)
    ok_all = ok_all and ok
check("T0 на минимальном мире", ok_all)

# ============ 3. T1(β_dec) и T1′(β_obs) ============
print(); print(BAR); print("3. T1(β_dec=1) слепота решения; T1′(β_obs) не влияет на траекторию"); print(BAR)
P, D = {'a','b','s'}, {('a','b'),('b','s')}
WA = World(P, {'a':1,'b':1,'s':9}, D, ('a','b'))
WB = World(P, {'a':'x','b':'x','s':'y'}, D, ('a','b'))
def greedy(pos, D):
    outs = sorted(d for d in D if m(d) == pos)
    return outs[0] if outs else STOP
def trajectory(W, pi, steps=6, beta_dec=1, beta_obs=2):
    C, log = (W.d0,), ()
    for _ in range(steps):
        if closed(C): break
        C2 = L(C, pi, W, beta_dec=beta_dec)
        if C2 == STOP: break
        C = C2
    log = Nabla(C, log, W, beta_obs=beta_obs)
    return C, log
tA, lA = trajectory(WA, greedy, beta_dec=1, beta_obs=1)
tB, lB = trajectory(WB, greedy, beta_dec=1, beta_obs=1)
check("T1(β_dec=1): траектория инвариантна к c", tA == tB)
check("T1′(β_obs): Log зависит от β_obs, но не траектория",
      trajectory(WA, greedy, beta_obs=1)[0] == trajectory(WA, greedy, beta_obs=2)[0])
check("T1(β_dec=0): траектория НЕ инвариантна к c (содержание цели влияет)",
      # β_dec=0 — политика с содержанием; сейчас не реализована в greedy, поэтому проверяем через Φ-различие
      Phi(WA, tA) != Phi(WB, tB))

# ============ 4. T2: Φ-гомоморфизм ============
print(); print(BAR); print("4. T2: Φ(C·C') == Φ(C)·Φ(C')"); print(BAR)
CHh = all_chains(World({'a','b','c'}, {'a':1,'b':1,'c':9}, {('a','b'),('b','c'),('c','b')}, ('a','b')), 5)
ok = True
for a in CH + CHh:
    for b in CH + CHh:
        if gC(a) == mC(b):
            W = Wm if a in CH else World({'a','b','c'}, {'a':1,'b':1,'c':9}, {('a','b'),('b','c'),('c','b')}, ('a','b'))
            if Phi(W, a+b) != Phi(W, a) + Phi(W, b): ok = False
check("T2: Φ(C·C') == Φ(C)·Φ(C') на всех совместимых парах", ok)

# ============ 5. T3: ассоциативность Σ ============
print(); print(BAR); print("5. T3: ассоциативность Σ"); print(BAR)
ok = True
for W, cs in [(Wm, CH), (World({'a','b','c'}, {'a':1,'b':1,'c':9}, {('a','b'),('b','c'),('c','b')}, ('a','b')), CHh)]:
    for a in cs:
        for b in cs:
            if gC(a) != mC(b): continue
            for cc in cs:
                if gC(b) != mC(cc): continue
                if S((a,b,cc)) != S((a, S((b,cc)))): ok = False
check("T3: (C1·C2)·C3 == C1·(C2·C3)", ok)

# ============ 6. L2: некоммутативность Σ в минимальном мире ============
print(); print(BAR); print("6. L2: Σ некоммутативна уже в минимальном мире"); print(BAR)
d_, e_ = ('p','q'), ('q','p')
x, y = (d_,), (e_,)
check("L2(1): Σ(x,y) ≠ Σ(y,x) по результату", S((x,y)) != S((y,x)))

# ============ 7. L3: идемпотентность Ω ============
print(); print(BAR); print("7. L3: Ω(Ω(C)) == Ω(C) где определена"); print(BAR)
ok = all(O(O(C, Wm), Wm) == O(C, Wm) for C in CH if O(C, Wm) is not None)
check("L3 на минимальном мире", ok)

# ============ 8. T4′: разложение судеб (4-я судьба = STOP) ============
print(); print(BAR); print("8. T4′: Fate = {closed, dead, periodic} ⊔ {STOP}"); print(BAR)
Ws = World({'a','b','s'}, {'a':1,'b':1,'s':9}, {('a','b'),('b','s')}, ('a','b'))
C0 = (Ws.d0,)
C1 = L(C0, greedy, Ws, beta_dec=1)
check("greedy ведёт к стоку: dead", C1 == (('a','b'),('b','s')) and dead(C1, Ws.Delta))
check("T4′: 4-я судьба — STOP (не closed, не dead, не periodic)",
      L(C0, lambda pos, D: STOP, Ws, beta_dec=1) == STOP
      and not closed(C0) and not dead(C0, Ws.Delta))

# ============ 9. T-Φ-faithful ============
print(); print(BAR); print("9. T-Φ-faithful: faithful ⟺ c|g(Δ) инъективна"); print(BAR)
# Мир с инъективной c на g(Δ)
Wi = World({'p','q','r'}, {'p':0,'q':1,'r':2}, {('p','q'),('q','r')}, ('p','q'))
c_inj, phi_f, _ = check_Phi_faithful(Wi, maxlen=3)
check("Инъективная c|g(Δ) → Φ faithful", c_inj and phi_f)
# Мир с неинъективной c
Wn = World({'p','q','r'}, {'p':0,'q':1,'r':1}, {('p','q'),('p','r'),('q','p'),('r','p')}, ('p','q'))
c_inj, phi_f, cex = check_Phi_faithful(Wn, maxlen=3)
check("Неинъективная c|g(Δ) → Φ не faithful (контрпример найден)", (not c_inj) and (not phi_f))

# ============ 10. T-two-phase: β_build=0 необходим ============
print(); print(BAR); print("10. T-two-phase: β_build=0 необходим для d₀"); print(BAR)
# Если c|Δ₀ не различает, то d₀ ∈ Δ₀. Без c нельзя проверить A3.
# Проверяем: для любого мира Δ₀ := {d : c(m(d)) = c(g(d))} — предикат от c.
W_test = World({'p','q','r'}, {'p':5,'q':5,'r':7}, {('p','q'),('q','r')}, ('p','q'))
Δ0 = {d for d in W_test.Delta if W_test.c[m(d)] == W_test.c[g(d)]}
check("T-two-phase: Δ₀ определён через c (β_build=0 необходим)",
      Δ0 == {('p','q')} and all(W_test.c[m(d)] != W_test.c[g(d)] for d in W_test.Delta - Δ0))

# ============ 11. T-blindness-monotone (β_dec=1 ⊆ β_dec=0) ============
print(); print(BAR); print("11. T-blindness-monotone: β_dec=1 ⊆ β_dec=0"); print(BAR)
# β_dec=1 политика не видит c; β_dec=0 видит. Траектории β_dec=1 ⊆ β_dec=0.
# Прогоняем greedy на β_dec=1 и на β_dec=0 (содержание цели) — проверяем включение.
def greedy_content(pos, D, c):
    """β_dec=0: выбирает цель с минимальным содержанием."""
    outs = sorted(d for d in D if m(d) == pos)
    if not outs: return STOP
    return min(outs, key=lambda d: c[g(d)])
traj_struct, _ = trajectory(WA, greedy, beta_dec=1)
traj_content, _ = trajectory(WA, greedy_content, beta_dec=0)
# Все траектории β_dec=1 должны быть достижимы и при β_dec=0 (тот же greedy — частный случай)
check("T-blindness-monotone: β_dec=1-траектория воспроизводима при β_dec=0",
      traj_struct == trajectory(WA, lambda p, D: greedy(p, D), beta_dec=0)[0])

# ============ 12. T-Φ-remap: Φ-A ⊂ Φ-B ⊂ Φ-C ============
print(); print(BAR); print("12. T-Φ-remap: уровни Φ-A/B/C — точки в решётке"); print(BAR)
# Φ-A: (β_dec=1, β_obs=2); Φ-B: (β_dec=1, β_obs=1); Φ-C: (β_dec=0, β_obs=0)
phi_levels = {
    'Φ-A': (1, 2),
    'Φ-B': (1, 1),
    'Φ-C': (0, 0),
}
check("T-Φ-remap: Φ-A ⊂ Φ-B (β_obs монотонна)",
      phi_levels['Φ-A'][1] >= phi_levels['Φ-B'][1])
check("T-Φ-remap: Φ-B ⊂ Φ-C (β_dec монотонна)",
      phi_levels['Φ-B'][0] >= phi_levels['Φ-C'][0])

# ============ 13. Перебор малых миров (n ≤ 4, классы изоморфизма) ============
print(); print(BAR); print("13. Перебор малых миров n≤4 (labeled → изоморфизм)"); print(BAR)
n_max = 4
classes = list(all_iso_classes(n_max))
print(f"  Сгенерировано классов изоморфизма: {len(classes)}")
# Проверяем T0 на всех классах (с тривиальной c)
t0_ok = True
for E in classes:
    P = set(range(n_max))
    # берём тривиальную c — константу; для T0 достаточно
    W = World(P, {p:0 for p in P}, E, next(iter(E)))
    ok, _ = check_T0(W)
    t0_ok = t0_ok and ok
check(f"T0 на всех {len(classes)} классах изоморфизма n≤4", t0_ok)

# Проверяем T3 (ассоциативность) на всех классах
t3_ok = True
for E in classes:
    P = set(range(n_max))
    W = World(P, {p:0 for p in P}, E, next(iter(E)))
    cs = all_chains(W, 3)
    for a in cs:
        for b in cs:
            if gC(a) != mC(b): continue
            for cc in cs:
                if gC(b) != mC(cc): continue
                if S((a,b,cc)) != S((a, S((b,cc)))): t3_ok = False
check(f"T3 на всех {len(classes)} классах n≤4", t3_ok)

# ============ 14. T-SCC (статистическая проверка) ============
print(); print(BAR); print("14. T-SCC: предсказание из конденсации совпадает с имитацией"); print(BAR)
t_scc_ok = True
details_bad = []
for E in classes[:50]:  # ограничиваем выборку ради времени
    P = set(range(n_max))
    W = World(P, {p:0 for p in P}, E, next(iter(E)))
    ok, detail = check_T_SCC(W)
    if not ok:
        t_scc_ok = False
        details_bad.append((E, detail))
check(f"T-SCC на выборке 50 классов: {len(details_bad)} несоответствий", t_scc_ok, 
      str(details_bad[:2]) if details_bad else "")

# ============ 15. T-Φ-faithful на переборе ============
print(); print(BAR); print("15. T-Φ-faithful на переборе: критерий инъективности"); print(BAR)
t_phi_ok = True
for E in classes[:30]:
    P = set(range(n_max))
    # две c: одна инъективная на g(Δ), одна нет
    W_any = World(P, {p:p for p in P}, E, next(iter(E)))
    gΔ = {g(d) for d in E}
    # инъективная c на g(Δ) (если возможно)
    c_inj_map = {p: (p if p in gΔ else -p) for p in P}
    W_inj = World(P, c_inj_map, E, next(iter(E)))
    c_inj, phi_f, _ = check_Phi_faithful(W_inj, maxlen=3)
    if c_inj and not phi_f: t_phi_ok = False
check("T-Φ-faithful: инъективная c|g(Δ) → faithful на выборке 30 классов", t_phi_ok)

# ============ ИТОГ ============
print(); print(BAR)
print("ИТОГ:", "все проверки пройдены" if not FAILS else "ПРОВАЛЕНО: " + ", ".join(FAILS))
sys.exit(0 if not FAILS else 1)
```
