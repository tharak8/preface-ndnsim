# PreFACE (long version): every equation and theorem, explained simply

*A plain-language companion to `PreFACE.tex`. The numbers (Eq. 1, Theorem IV.1, …) are the
ones in the compiled PDF. Each item says what it says, why it matters, and a small example
where that helps. The nominal setting used in examples is $T_D = R_D = 40$ minislots.*

*Updated 2026-10-26: the drafts now carry three formal results. They are **Theorem IV.1** (optimal
probing rule; it absorbed the former threshold proposition), **Proposition V.1** (per-period
service and cost; it merged the former realized-statistics lemma and the hit-rate
proposition) and **Proposition V.2** (meeting the budget). The other former propositions
(degenerate interface, stopping index, truncation, certainty equivalence) are now plain text
with their equations kept. Headings below say which is which.*

*Updated 2026-10-27: everything assumes **one probe or fetch per minislot** (B=1, Assumption 2);
the earlier B=5 runs and every result drawn from them are gone from both drafts. Eq. 14 and
Proposition V.1(b) now sit in Section V with the rest of Proposition V.1, so they are explained
in Part 3 below; Section VIII keeps only the predicted metrics (Eqs. 26–28).*

*Updated 2026-10-27 (second pass): the stopping index (Eq. 19) is now one sentence with its
formula in the long draft and is cut from the short draft; its log-odds reading and the "better
link earns fewer probes" claim are out of both drafts (kept below as explanation only).
Proposition V.2 now states only that a budget-meeting price exists and is optimal; the
marginal-ratio equation moved into its appendix proof, where it is **Eq. 30**. Every equation
after Eq. 19 moved down by one: failures is now Eq. 20, caching Eqs. 21–23, learning Eqs. 24–25,
predicted metrics Eqs. 26–28, normalization Eq. 29.*

---

## 0. The setting in one paragraph

One battery-powered edge router sits between $C$ consumers and $N$ sleepy IoT producers.
Each producer $i$ holds exactly one item $c$ (written $i(c)$). Producers sleep and wake, and
the wireless link drops packets. Consumers ask for items; the router must decide, minislot by
minislot, **whether it is worth spending a probe (an Interest) on a producer that may be
asleep**, and which fetched items to keep in its cache. It has a limited energy budget, and
its single radio can send **one probe per minislot**.

**Two clocks** (Fig. 1, the timeline figure):

| Clock | Length | What happens in it |
|---|---|---|
| Minislot | 1 round-trip time | consumers may issue one request each; the router makes **at most one** probe/fetch to **one** producer |
| Macro slot (duty-cycle period) | $T_D$ minislots | each producer's on/off state is fixed for the whole period, then redrawn |

**Symbols you will meet everywhere**

| Symbol | Meaning |
|---|---|
| $d_i$ | probability producer $i$ is "on" in a period (its duty cycle) |
| $n_i$ | probability one probe gets through the link when the producer is on |
| $d_i^{(m)}$ | the router's **belief** that $i$ is on after $m$ unanswered probes this period |
| $\rho_c$ | demand rate: expected requests for item $c$ per minislot |
| $R_D$ | how long a fetched copy stays useful (freshness lifetime), $R_D \ge T_D$ |
| $t$ | minislots since the producer published the current item |
| $\epsilon$ | energy of one probe |
| $E^\star$ | energy target per minislot (nominal 0.4 probes' worth per minislot) |
| $\lambda$ | the **price** of energy (a Lagrange multiplier) |
| $\mathcal{H}$, $C_H$ | the set of cached items, and the cache capacity |

---

## 1. System model (Section III)

### Eq. 1 — Residual freshness
$$\mathrm{RToF} = R_D - (\tau - t_p)$$

An item published at minislot $t_p$ and served at minislot $\tau$ still has
$R_D - (\tau - t_p)$ minislots of usefulness left. **This is the "value" of serving a request.**
Serving early is worth more than serving late. Example: $R_D = 40$, served 10 minislots after
publication gives value 30. A cached copy loses value as it ages, exactly like a fresh one.

### Assumption 1 — Addressable access
The router chooses which producer to address in each transmission opportunity, and can try
the same producer again later. (This is what makes "persisting" with a producer possible.)

### Assumption 2 — One transmission per minislot *(new vs FRESH)*
A single radio: in each minislot the router sends **exactly one** probe or fetch, to **one**
producer. Consequences: pending items **compete** for minislots, and probe energy can never
exceed $\epsilon$ per minislot.

### Assumption 3 — Known reachability
The router knows which producer holds which item (from the FIB). So a probe fails only
because the producer is asleep or the packet was lost, never because it went to the wrong
place. Each retrieval is therefore a simple **"keep trying or give up"** decision.

### Assumption 4 and Eq. 2 — Duty cycling and the belief update
Producer $i$ is on with probability $d_i$; the state is drawn once per period and held. The
router cannot see it, so it keeps a belief, starting at $d_i$, and after each unanswered probe:
$$d_i^{(m+1)} = \frac{d_i^{(m)}(1-n_i)}{d_i^{(m)}(1-n_i) + 1 - d_i^{(m)}}$$

**In words:** silence is evidence that the producer is asleep. If it were awake, the probe
would have failed only with probability $1-n_i$; if asleep, it fails for sure. Bayes' rule
lowers the belief accordingly. Closed form:
$d_i^{(m)} = \dfrac{d_i(1-n_i)^m}{d_i(1-n_i)^m + 1 - d_i}$.

**Odds form (the easy way to think about it):** each silence multiplies the odds "awake :
asleep" by $(1-n_i)$. Example with $d_i = 0.5$, $n_i = 0.5$: odds start at 1:1, then 1:2,
1:4, 1:8, so the belief goes $0.5 \to 0.33 \to 0.20 \to 0.11$.

Note the twist: a **better** link makes silence **more** convincing, so the belief falls faster.

### Assumption 5 and Eq. 3 — Within-period certainty
$$\mathbb{E}[\text{probes to re-acquire } c \text{ within the period}] = \frac{1}{n_{i(c)}}$$

Once a producer has answered, it is known to be on for the rest of the period. Fetching
its item again (say after the cache evicted it) only fights link loss, so it takes $1/n_i$
probes on average (geometric). Example: $n_i = 0.5$ gives 2 probes. The duty cycle $d_i$
does not appear.

### Assumption 6 — Lossy link
Each probe to an awake producer succeeds independently with probability $n_i$.

### Assumption 7 — Two horizons *(new vs FRESH)*
Producers republish every $T_D$ minislots, but a delivered copy stays usable for $R_D \ge T_D$.
Setting $R_D = T_D$ gives back FRESH's single-horizon model.

### Eq. 4 — Zipf popularity *(demand model new vs FRESH)*
$$p_k = \frac{k^{-s}}{H_{N,s}}, \qquad H_{N,s} = \sum_{j=1}^{N} j^{-s}$$

Each consumer, in each minislot, issues a request with probability $\gamma$; the request is for
the rank-$k$ item with probability $p_k$. The exponent $s$ is the skew: $s = 0$ means all items
equally popular; larger $s$ means a few items get most requests. $H_{N,s}$ just makes the
probabilities add up to 1.

### Eq. 5 — Demand rate and batch size
$$\rho_c = C\gamma p_c, \qquad m_c = \frac{\rho_c}{1 - (1-\gamma p_c)^{C}}$$

- $\rho_c$: expected requests for $c$ per minislot ($C$ consumers × chance each asks × chance
  it is for $c$).
- $m_c$: **given** at least one request for $c$ arrives in a minislot, how many arrive on
  average. Popular items often get several at once (one PIT entry, several consumers). The
  head item has $m_c \approx 1.95$ in the paper's setting; tail items about 1.03.

### Eq. 6 — Outcome-dependent probe energy *(new vs FRESH)*
$$\bar e_i = d_i n_i\, e^{R}_i + (1 - d_i n_i)\, e^{N}_i$$

An answered probe costs $e^R$ (send + receive data); an unanswered probe costs $e^N$ (send +
keep receiver listening until timeout). A probe is answered with probability $d_i n_i$, so
this is just the expected cost. When $e^R = e^N = \epsilon$ we get FRESH's constant cost
(the "parity" case, used in the packet-level simulator).

### Eq. 7 — Joules per probe
$$e^{R} = P_T\tau_{tx} + P_R\tau_{rx}, \qquad e^{N} = P_T\tau_{tx} + P_I\tau_{w}$$

Power × time for each radio state, using measured OpenMote powers. It only anchors the
dimensionless $\epsilon$ to real millijoules and battery life (Table "battery").

---

## 2. Problem formulation (Section IV)

### Eq. 8 (8a, 8b) — The optimization problem
$$\max_{\pi} J(\pi) = \mathbb{E}_\pi\Big[\sum_r \mathbb{I}_s(r)\,\mathrm{RToF}(r)\Big]
\quad \text{s.t.} \quad
\mathcal{E}(\pi) = \mathbb{E}_\pi\big[\epsilon \cdot (\text{probes per slot})\big] \le E^\star$$

**In words:** choose the policy that delivers the most freshness, summed over all requests
$r$. $\mathbb{I}_s(r)$ is 1 if request $r$ is served within its lifetime, and
$\mathrm{RToF}(r)$ is the freshness it receives (Eq. 1). The constraint: the average energy
spent on probes per slot must stay below the target $E^\star$. Unserved requests count zero,
so $J$ is reported per **issued** request, not per served one.

Reward decays with **time** ($R_D - t$), not with the number of attempts. Unanswered attempts
are charged through the **energy** term: every probe costs $\epsilon$, answered or not. Each
failure also lowers the belief $d_i^{(m)}$, which is what eventually stops the probing.

The paper also discloses one deviation here: the packet-level forwarder counts $t$ from the
request that opens an episode, not from publication. That overstates the residual of an
episode opened late in a period.

### Eq. 9 — The Lagrangian
$$\mathcal{L}(\pi, \lambda) = J(\pi) - \lambda\big(\mathcal{E}(\pi) - E^\star\big)$$

Turn the hard budget into a **price**: instead of "never exceed $E^\star$", say "every unit
of energy costs $\lambda$ units of freshness". Spending too much → raise $\lambda$; spending too
little → lower it. The paper treats this relaxation as exact: at the
right price $\lambda^\star$ the priced problem gives the constrained optimum. (The CMDP
argument that would justify this formally is in the Section 8 discussion notes, not in the drafts.)

Only probing is priced: keeping a copy in the cache costs no energy. Caching still matters
because a cached copy saves a future probe.

### The two simplifications (before Theorem IV.1)
Items are tied together in two ways:
1. They share the **energy budget** → handled by the price $\lambda$.
2. They share the **one radio** (at most one probe per minislot) → following Whittle, relax
   it to "at most one probe per minislot **on average**".

That average needs **no price of its own**: a policy within the budget probes at most
$E^\star/\epsilon$ times per minislot on average, and $E^\star \le \epsilon$ in every setting evaluated
(nominal $0.4\epsilon$; the sweep goes up to $\epsilon$). So the energy price $\lambda$ covers both limits.
(Before 2026-10-27 the draft carried a second price $\mu$ and spent a theorem part proving
$\mu = 0$; that part is gone.)

Finally, credit a success on $c$ at minislot $t$ with a reward $w_c(t)$ that depends only on $c$
and never grows with $t$ (the paper uses $w_c(t) = \rho_c(R_D - t)$), and hold the cache fixed.

### Theorem IV.1 — Optimal probing rule (two parts)
With energy priced at $\lambda$, the radio limit averaged, rewards $w_c$ and the cache fixed:
1. **(i) The problem splits** into one small "probe or give up" problem per item, whose state is
   just $(m, t)$ and whose cost is $\lambda\epsilon$ per probe.
2. **(ii) Each small problem is solved by the threshold rule**: probe at $(m,t)$ if and only if
   $d_i^{(m)} n_i w_c(t) \ge \lambda\epsilon$, i.e. the probe's expected reward covers its price.

**Proof idea (Appendix):** with energy priced, the objective is a sum over items of "reward on
success minus price per probe". With the radio averaged, the router may probe any subset, so
decisions separate item by item; each item's success depends only on its own producer (one item
per producer), and periods are independent, so each item's problem is one period-long stopping
problem. For (ii): the gain of a probe only falls over time, so stop as soon as it is negative
(details in Part 3 below).

**What is exact and what is not (stated in the paper):**
- The threshold rule is **optimal for the relaxed problem**.
- The deployed router must still obey "one probe per minislot" exactly, so when several items
  pass the threshold in one minislot it probes the one with the largest
  $\rho_c d_i^{(m)} n_i (R_D - t)$ and defers the rest. That is a Whittle-style **index policy**;
  its optimality for the unrelaxed problem is **not** claimed.
- The reward $w_c(t) = \rho_c(R_D - t)$ is a **surrogate** (an approximation) for the true value
  of a fetch.
- The paper checks numerically that the item problem is indexable (21 parameter combinations,
  a 1201-point subsidy grid, no violation), so the Whittle index is well defined at the
  evaluated parameters. It does not claim the deployed index equals the Whittle index; the
  index is the one-step gain of the surrogate reward.

### Eq. 10 — Dual update (finding the price)
$$\lambda_{k+1} = \big[\lambda_k + \eta_k(\mathcal{E}(\lambda_k) - E^\star)\big]^+$$

A thermostat for the price: if the router overspent, raise $\lambda$; if it underspent, lower it
($[\cdot]^+$ keeps it non-negative). Step sizes $\eta_k$ shrink slowly enough to keep moving but
fast enough to settle. Because the dual function is convex and the overspend is its
subgradient (Danskin), $\lambda$ converges to $\lambda^\star$.

---

## 3. Forwarding: when to probe (Section V)

### Eq. 11 — The probing index
$$\Delta(c, t) = \rho_c\, d_i^{(m)}\, n_i\, (R_D - t) - \lambda\epsilon$$

**Expected gain of one more probe**, minus its price:
- $d_i^{(m)} n_i$ = chance the probe succeeds (producer awake × link works);
- $\rho_c (R_D - t)$ = what a success is worth: freshness left, times how much demand is behind
  the item (also = expected requests for $c$ arriving while the copy is still useful);
- $\lambda\epsilon$ = the energy price of the probe.

Probe if the gain is positive. Popular items (big $\rho_c$) get more persistence; items with
little freshness left or a producer that is probably asleep get dropped.

### Theorem IV.1(ii) and Eq. 12 — Threshold rule (part of the theorem)
For any success reward $w_c(t) \ge 0$ that does not increase with time, probing at $(m, t)$ is
optimal **if and only if** $d_i^{(m)} n_i w_c(t) \ge \lambda\epsilon$. For the reward above:
$$d_i^{(m)} \ge \frac{\lambda\epsilon}{\rho_c\, n_i\, (R_D - t)}$$

**In words:** keep probing while your belief that the producer is awake is above a bar. The
bar is **lower for popular items** (bigger $\rho_c$) and **rises as the item ages** (smaller
$R_D - t$). At the end of the period ($t = T_D$) the producer redraws its state and the attempt
ends.

**Proof (Appendix, now without Bellman notation).** Let $g(m,t) = d_i^{(m)} n_i w_c(t) - \lambda\epsilon$,
the expected gain of one probe now.
1. **The gain never goes up.** After a failure the belief falls (Eq. 2); after any minislot the
   reward falls. So $g$ only decreases.
2. **Payoff = sum of gains.** Any plan's expected payoff is the sum of $g$ over the probes it sends,
   each weighted by the chance the item is still unserved.
3. **If $g < 0$ now, stop:** every later probe also has $g < 0$, so any further probing loses.
4. **If $g \ge 0$ now, probe:** it earns $g \ge 0$ and keeps the option to continue; waiting first
   only lowers $g$.

So probe exactly while $g \ge 0$. This is the "monotone case" of optimal stopping
(Chow–Robbins–Siegmund).

**FRESH as a special case (Remark "Reductions"):** FRESH's rule is
$d_i^{(m)} \ge \lambda\epsilon / (n_i (R_D - t))$, i.e. no $\rho_c$. It is recovered exactly when all
items are equally popular ($s = 0$). And $C_H = 0$ removes caching. So PreFACE strictly extends
FRESH.

### Probe allowance $M_c$ (now a sentence, no longer a definition)
$M_c$ = how many probes the threshold allows for item $c$ in one period. Because the belief and
probe count carry over between requests for the same item within the period, $M_c$ belongs to
the **period**, not to an individual request.

(Paper also notes: crediting the freshness of *every* request the copy could serve,
$w_c(t) = \rho_c (R_D - t)(R_D - t + 1)/2$, gives a threshold of the same shape, just steeper.)

### Eq. 13 — Threshold with outcome-dependent energy
$$d_i^{(m)} n_i \big[\rho_c (R_D - t) - \lambda(e^R - e^N)\big] \ge \lambda e^N$$

Same rule, but using Eq. 6's costs. A costly unanswered probe ($e^N$ large) raises the bar.
With $e^R = e^N = \epsilon$ it is exactly Eq. 12.

### No routing decision is left (now a paragraph, no longer a proposition)
Because the FIB tells the router the one producer that can answer $c$, the "which next hop?"
choice has only one option. So any policy, learned or hand-made, can only differ in the
**probe or stop** decision. This is why PreFACE competes on *persistence*, not routing, and why
interface-ranking methods have nothing to rank here. (Proof: one option means one choice.)

### Remark "The index is myopic"
The index under-credits a probe twice: it uses one minislot's demand rather than the whole
batch a success serves, and gives no value to the cache entry it creates. So the learned
price is conservative.

### Eq. 14 — Request groups per period
$$b_c = \frac{\rho_c T_D}{m_c}$$

Total requests per period divided by requests per busy minislot = how many separate occasions
in a period the router must have the item ready.

### Proposition V.1(a), Eqs. 15–16 — What actually happens in one period
With allowance $M_c$, if all $M_c$ probes fit inside the period:
$$P_s(c) = d_i\big(1 - (1-n_i)^{M_c}\big)$$
$$\mathbb{E}[X_c] = d_i\,\frac{1 - (1-n_i)^{M_c}}{n_i} + (1 - d_i) M_c$$

- **Eq. 15 (success probability):** the producer must be on ($d_i$), and at least one of the
  $M_c$ probes must get through ($1 - (1-n_i)^{M_c}$).
- **Eq. 16 (expected probes spent):** if on, you stop at the first success (truncated geometric
  mean $\frac{1-(1-n_i)^{M_c}}{n_i}$); if off, you waste all $M_c$.

Example: $d = 0.5$, $n = 0.5$, $M = 4$: $P_s = 0.5 \times (1 - 1/16) = 0.47$;
$\mathbb{E}[X] = 0.5 \times 1.875 + 0.5 \times 4 = 2.94$ probes.

Important distinction: the *belief* decides when to stop, but outcomes are evaluated under the
*true* hidden state (fixed for the period).

**With one radio:** an item can lose minislots to items with a bigger index and so issue fewer
probes. Then Eqs. 15–16 are **upper bounds**.

### Proposition V.1(b), Eqs. 17–18 — Service and cache-hit probability
Part (b) of the same proposition as Eqs. 15–16 above. Assume $R_D = T_D$, fixed cache set, ignore the minislots before the first success, and that
re-fetching finishes within the period. Then the first group opens an attempt that succeeds
with $P_s(c)$; if it succeeds every later group is served (from cache if cached, else by
cheap re-fetch); if it fails none is:
$$s_c = P_s(c), \qquad h_c = P_s(c)\Big(1 - \frac{1}{b_c}\Big)^+ \ (c \in \mathcal{H}), \quad h_c = 0 \ (c \notin \mathcal{H})$$

The $1/b_c$ removes the first group, served by the fetch itself rather than the cache.
Overall rates: $\mathrm{SAT} = \sum_c \rho_c s_c / \sum_c \rho_c$, $\mathrm{HR} = \sum_c \rho_c h_c / \sum_c \rho_c$.

**Proof idea:** each period is an independent "renewal cycle" (belief, probe count and cached
copy all reset), so long-run per-request rates = expected per-cycle counts ÷ expected requests
per cycle (renewal–reward). No Poisson assumption (PASTA) needed.

**Key message:** the cache raises the hit rate *toward* the ceiling $P_s(c) \le d_i$, never above
it. A cache can make service cheaper, not more available than the producer is.

Keeping $m_c$ matters: setting $m_c = 1$ understates consumers served per head-item fetch by 95%.

### Eq. 19 — The stopping index (how many probes, in closed form; one sentence in the long draft, cut from the short)
Let $\theta_c = \lambda\epsilon / (\rho_c n_i R_D)$ (the bar at the period's first probe). Then
$$M_c^{0} = \left\lfloor \frac{\ln\frac{d_i}{1-d_i} + \ln\frac{1-\theta_c}{\theta_c}}{\ln\frac{1}{1-n_i}} \right\rfloor + 1$$
capped at $T_D$, and zero if $\theta_c \ge 1$.

**In words:** numerator = how much "log-odds budget" you have (prior confidence the producer is
on, plus how cheap probing is); denominator = how much log-odds each silence costs. Divide to
get the number of silences you can afford. Freshness decay and losing minislots to other items
can only lower this count.

Example: $d = 0.5$, $n = 0.5$, $\theta = 0.1$: numerator $= 0 + \ln 9 = 2.20$, denominator
$= \ln 2 = 0.69$, ratio $3.17$, so $M^0 = 3 + 1 = 4$ probes. (Check: beliefs 0.5, 0.33, 0.20,
0.11 are all $\ge 0.1$; the fifth would be 0.059.)

**Not needed for correctness.** Eq. 19 only solves Theorem IV.1(ii)'s inequality for $m$, so it is
a corollary, not a step in the proof chain. The short draft drops it and calls the count "the
allowance the threshold admits at full residual"; the long draft keeps the formula only.

**Removed from the drafts, kept here as explanation:** away from the "give up immediately" edge,
a **better link gets fewer probes**, because each silence from a good link is stronger evidence
of sleep. (Exact condition: the index falls with $n_i$ iff it exceeds $(1-n_i)/(n_i(1-\theta_c))$.)
The cut text is in `PreFACE-short-CUTS.md` #33–#34.

### Proposition V.2 — Meeting the budget (water-filling; the ratio is now Eq. 30, in the proof)
**Statement (now one sentence).** Take the per-period probe budget
$\sum_c \mathbb{E}[X_c] \le T_D \min(E^\star/\epsilon, 1)$ (the energy target, or the radio's $T_D$
minislots, whichever is smaller). There is a price $\lambda^\star$, which the dual update (Eq. 10)
tracks, at which the threshold rule, with at most one item randomized, **spends the budget
exactly**, and **no allocation within the budget delivers more** freshness $\sum_c G_c$.

**Why it is needed (the objective does not give it).** Theorem IV.1 solves the problem at a
*given* price. The objective (8) asks for the most freshness *within* $E^\star$. Two facts link them:
1. *A price that spends exactly $E^\star$ exists.* Probes are whole numbers, so spending jumps as
   $\lambda$ moves. Our own runs show it: at $E^\star = 0.1$ FRESH spends 0.112 just below
   $\lambda = 25.5$ and 0.092 at it, with nothing in between. Randomizing one item at the jump
   fills the gap.
2. *Meeting the budget at that price is optimal* (Everett 1963): if the priced rule spends exactly
   $E^\star$, no rule within the budget does better.

**Proof machinery (appendix).** Let $G_c(M)$ be the expected freshness with allowance $M$. The
extra freshness per extra probe is
$$\frac{G_c(M+1) - G_c(M)}{\mathbb{E}[X_c](M+1) - \mathbb{E}[X_c](M)} = \rho_c\, n_i\, (R_D - M)\, d_i^{(M)} \qquad \text{(Eq. 30)}$$
which **falls** as $M$ grows (diminishing returns). So for one item, stopping at the threshold
maximizes "freshness minus priced energy"; across items, handing out probes in order of best
freshness per probe (**water-filling**) is the threshold rule at $\lambda^\star$; Everett then
gives optimality within the budget.

**Closed-form price for identical producers** (paragraph after Proposition V.2): with $k = E^\star T_D/(N\epsilon)$
probes per item, the allowance $M_k$ and price $\lambda^\star$ come out via the Lambert $W$
function. It shows the price can be computed, not only searched for.

### Eq. 20 — Failures before a success
$$F(M) = \frac{q}{n_i}\cdot\frac{1 - Mq^{M-1} + (M-1)q^{M}}{1 - q^{M}}, \qquad q = 1 - n_i$$

Given that a success happens within $M$ probes, the expected number of failures before it.
It rises toward $(1-n_i)/n_i$. Each failure costs one minislot of freshness, so a lossy link
mainly hurts the **chance** of success ($P_s$), not how fresh the delivered copy is.

**Why the cycle is the period, not the request:** if each request got a fresh set of chances,
popular items would approach 100% service. They cannot: if the producer sleeps all period, no
request in that period is served. So **service per request is capped at $d_i$**, and the
simulations show this ceiling.

---

## 4. Caching (Section VI)

### Eq. 21 — Remaining life of a cached copy
$$R_c(\tau) = \big[R_D - (\tau - t_f)\big]^+$$

A copy fetched at $t_f$ is useful until $t_f + R_D$; $[\cdot]^+$ means "not below zero".

### Eq. 22 — Retention utility
$$U_c(\tau) = \frac{\rho_c R_c}{n_{i(c)}^{\alpha}}, \qquad \alpha \in \{0, 1\}$$

How valuable a copy is to keep: demand × remaining life, optionally divided by link quality.
Evict the lowest $U_c$; admit a new item only if it beats that minimum.
- $\alpha = 0$ (**LU**, used throughout): popularity × freshness.
- $\alpha = 1$ (**CALU**): also favours items behind bad links (expensive to fetch again).

### Eq. 23 — Forwarding removes what CALU would exploit (now a paragraph)
Let $\mathcal{A}(\lambda)$ be the items the threshold ever allows a probe for.
- (a) Only items that were fetched can be cached, so the cache only sees items in $\mathcal{A}(\lambda)$.
- (b) Getting into $\mathcal{A}(\lambda)$ needs a good enough link: $n_{i(c)} \ge \lambda\epsilon/(\rho_c d_i R_D)$.
  Bad links are cut off from below.
- (c) That cut-off rises when energy is tight (bigger $\lambda$) and falls with longer $R_D$.

**In words:** CALU helps only if cached items have very different link qualities. But forwarding
already drops the bad-link items, so by the time caching runs there is little link spread left,
especially when energy is tight. That is why $\alpha = 1$ buys almost nothing, and why the paper
uses $\alpha = 0$. (Proof: (a) by definition; (b), (c) because the admission test increases in $n_i$.)

---

## 5. Learning the parameters (Section VII)

All three unknowns are estimated from traffic the router already sees. Common pattern: average
some observed 0/1 or count sequence, then invert a known formula. The law of large numbers
gives convergence; the delta method gives the error size.

### Eq. 24 — Estimating link quality $n_i$
$$\hat n_i = \frac{1}{m}\sum_{k \le m} X_k \to n_i, \qquad \sqrt{m}(\hat n_i - n_i) \Rightarrow \mathcal{N}(0, n_i(1-n_i))$$

After the first success in a period, the producer is known awake (Assumption 5), so every
further probe that period is a clean link-only coin flip. Count the fraction answered.
Error shrinks like $1/\sqrt{m}$.

### Eq. 25 — Estimating availability $d_i$
$$\hat d_i = \frac{\frac{1}{R}\sum_{r \le R} Z_i^{(r)}}{1 - (1 - \hat n_i)^{M}}, \qquad
\sqrt{R}(\hat d_i - d_i) \Rightarrow \mathcal{N}\Big(0, \frac{d_i q (1 - d_i q)}{q^2}\Big)$$

$Z_i^{(r)} = 1$ if any of the $M$ probes in period $r$ was answered. Its average estimates
$P_s = d_i(1-(1-n_i)^M)$ (Eq. 15); divide out the link part to get $d_i$. Here
$q = 1 - (1-n_i)^M$. The $1/q^2$ means the estimate is **poor when links are bad and $M$ is small**,
and $M$ is chosen by the policy itself.

**Remark (identifiability):** one probe per period only tells you $d_i n_i$ (the product), not
$d_i$ and $n_i$ separately. You need periods with $M \ge 2$. So the policy can starve its own
learning; hence exploration.

### Popularity estimate (unnumbered)
Counting PIT **entries** measures "at least one request in a minislot" ($1 - (1-\gamma p_c)^C$),
which underestimates $\rho_c$ by the factor $m_c$ (49% low for the head item). Count **every
Interest** instead, including aggregated ones: $\hat\rho_c = \frac{1}{T}\sum_t A_c(t) \to \rho_c$.

### Certainty equivalence (now a paragraph)
If the true parameters never put the threshold exactly on the boundary, then with enough data
the allowance computed from the estimates equals the true one, $\widehat{M}_c = M_c$.
**Why:** $M_c$ comes from finitely many "is $\Delta \ge 0$?" checks, each strictly true or false,
and continuous in the parameters; estimates close enough to the truth give the same answers.

**Remark (feedback loop):** an early under-estimate of $d_i$ lowers $M$, which makes the next
estimate worse. Fixes: floor the belief, random exploration, or force a second probe. The
paper evaluates all three.

---

## 6. Analytical characterization (Section VIII)

Combines Proposition V.1 (Part 3) into the three headline metrics, under the same hypotheses
($R_D = T_D$, a cache set fixed over a period). It explains *what drives what*; it is not
accurate enough to size a deployment by (Section X-H measures its error).

### Eqs. 26–28 — The three headline metrics, predicted
$$\mathrm{SAT} = \frac{\sum_c \rho_c s_c}{\sum_c \rho_c}$$
$$J = \frac{\sum_c \rho_c\big[h_c\frac{R_D}{2} + (s_c - h_c) R_D\big]}{\sum_c \rho_c}$$
$$\mathcal{E} = \frac{\epsilon}{T_D}\sum_c\Big[\mathbb{E}[X_c] + \mathbb{I}\{c \notin \mathcal{H}\}\frac{P_s(c)[b_c - 1]^+}{n_{i(c)}}\Big]$$

- **SAT (Eq. 26):** fraction of issued requests served.
- **J (Eq. 27):** freshness per issued request; a fresh fetch is credited about $R_D$, a cache hit
  about $R_D/2$ (on average the copy is half-aged).
- **Energy (Eq. 28):** per minislot, the identification probes $\mathbb{E}[X_c]$ paid once per
  period, plus, for non-cached items, $1/n_i$ probes to re-fetch for each of the other $b_c - 1$
  groups. The second term is exactly what caching saves.

**The tension:** caching saves energy but serves older data ($R_D/2$ vs $R_D$), so it raises HR
while lowering average freshness. $\lambda$ arbitrates. That is why all three metrics are reported.

### Eq. 29 — Normalization identity (evaluation section)
$$J = \mathrm{SAT} \cdot \mathrm{RToF}$$

Freshness per **issued** request = (fraction served) × (freshness per **served** request).
The paper optimizes $J$ (per issued), because per-served would reward giving up on hard
requests.

---

## 7. How it all fits together (one-line chain)

1. Maximize freshness under an energy target (Eq. 8).
2. Price energy with $\lambda$ (Eq. 9); the dual update finds the price (Eq. 10).
3. Relax the one-radio rule to an average (no extra price needed, since $E^\star \le \epsilon$) →
   **Theorem IV.1(i)**: the problem splits per item.
4. Each item's problem → **Theorem IV.1(ii)**: probe while belief ≥ bar (Eq. 12).
5. With the hard one-radio rule → probe the largest index first (Eq. 11); Proposition V.1 gives what
   happens (upper bounds under contention).
6. Closed forms: how many probes (stopping index, Eq. 19, a corollary of IV.1(ii)), and why the threshold at the right
   price meets the budget optimally (**Proposition V.2**, water-filling plus Everett); the dual
   update finds that price (Eq. 10).
7. Caching: LU retention; link-aware CALU is starved by forwarding (truncation, Eq. 23).
8. Learning $n_i, d_i, \rho_c$ online works asymptotically (Eqs. 24–25, certainty equivalence),
   with exploration.
9. Analytics predict service capped by $d_i$ and the hit-rate/freshness trade-off (Proposition V.1(b), Eqs. 26–28).

**What is proved vs. approximated:** exact — the decomposition of the relaxed
problem, the threshold rule for each item, per-period water-filling optimality. Approximate —
the reward surrogate $w_c$, the index policy for the hard one-probe-per-minislot rule, and the
analytical hit-rate model (fixed cache, $R_D = T_D$).

---

## 8. Discussion notes (NOT in the drafts): a full-state CMDP and liminf / limsup

*Both drafts were reverted to the old notation on 2026-10-26. This section records the
proposal that was withdrawn, for discussion before anything is added back.*

### 8.1 The rule a state must obey

A state is "Markov" if, knowing only the current state and the action, you can predict the
future (next state and reward) as well as you could knowing the whole history. Each part of
$S_k$ is there because removing it breaks that rule. The test: **find two situations that look
the same without the component but need different decisions.**

### 8.2 $\tau_i$, where producer $i$ is inside its period

It does two jobs.

1. **It tells the router when the evidence expires.** At $\tau_i = 0$ producer $i$ redraws
   on/off, so everything learned in the old period (the failures, the success) becomes
   worthless and the belief resets to $d_i$. Without $\tau_i$ the router could not tell
   whether the next minislot is still in the same period or starts a new one.
2. **It gives the value of a success.** The producer publishes at the start of its period, so
   $t = \tau_i$ and a success now is worth $R_D - \tau_i$ (Eq. 1). Without $\tau_i$ the router
   cannot price a probe.

There is one $\tau_i$ per producer because periods are **staggered** (each producer has its
own phase $\phi_i$; $\tau_i(k) = (k - \phi_i) \bmod T_D$). Fig. 1 aligns them only for clarity.

$\tau_i$ advances by one every minislot whether or not the router probes; probing changes
$m_i$ and $\sigma_i$, never $\tau_i$. So **if all producers shared one clock** ($\phi_i$ equal),
every $\tau_i$ would be the same number and the per-producer copies would add nothing: the
state would need only **one** shared clock $\tau = k \bmod T_D$, and two producers with the
same $m$ would have the same worth at every instant. That single clock is still needed,
because the decision depends on $R_D - t$ and on when the next redraw comes, and without it
a stationary policy could not tell minislot 2 from minislot 39.

The per-producer $\tau_i$ is needed **only because the phases differ**: the evaluation draws
$\phi_i$ uniformly (staggered periods), and the paper's state follows that.

*Example (staggered, $R_D = T_D = 40$):* A's period starts at global minislot 0 and B's at
minislot 37 ($\phi_B = 37$). At global minislot 39 both have 2 failed probes this period, but
$\tau_A = 39$ and $\tau_B = 2$. A success from A is worth $R_D - 39 = 1$ and A redraws next
minislot; a success from B is worth 38. Same $m$, same global time, opposite decisions. With
aligned phases this case cannot arise.

### 8.2b Isn't $\tau$ just the number of attempts?

Only in one special case: a **single** item whose request is pending **from the start of the
period**, probed **every** minislot until the router stops. Then $m = \tau$ until stopping,
and after stopping nothing changes until the reset. In every other case the time elapsed
($\tau$), the evidence gathered ($m$) and whether the producer answered ($\sigma$) separate.

| Situation ($R_D = T_D = 40$) | $\tau$ | $m$ | $\sigma$ | Belief | Worth of a success | If $m$ were used as the clock |
|---|---|---|---|---|---|---|
| A and B both pending from minislot 0; the one radio alternates A, B, A, B (both fail) | 4 | 2 | 0 | $d^{(2)}$ | 36 | worth 38: too high |
| Request for C first arrives at minislot 20, no probe yet | 20 | 0 | 0 | $d$ | 20 | worth 40: double |
| B answered at minislot 5, copy later evicted, new request at 30 | 30 | 2 | 1 | 1 | 10 | belief $d^{(2)}$: wrong |

1. **The radio is shared.** An item can go unprobed in a minislot because another item had the
   larger index, not because it is unworthy. Time passes, but its evidence does not grow.
2. **Requests arrive during the period.** Until a request is pending nothing is probed, but the
   published reading is still ageing. The second row is exactly the forwarder-clock deviation
   the paper discloses: the packet-level forwarder counts $t$ from the episode's first request,
   which overstates the worth of an episode opened late.
3. **Stopping is per item, not per macro slot.** When item C's index falls below the bar, the
   router stops probing **C** for the rest of C's period. That is permanent, because both belief and
   residual only fall. Other items keep being probed, and new requests keep arriving. To
   restart C, the router must know **when C's period ends**, which is a clock, not a count.
4. **Success ends the counting, not the period.** After $\sigma = 1$, $m$ is frozen, but the
   copy keeps ageing and the period keeps running.

So the three answer three different questions: **how old is the reading** ($\tau$, which sets the
worth and the reset), **how much silence have we heard** ($m$, which sets the belief), and **has
it answered** ($\sigma$, which sets belief = 1 and the $1/n$ re-fetch cost).

**What *is* redundant.** $\tau_i = (k - \phi_i) \bmod T_D$ is a deterministic function of the
global clock and the known phases. It carries no information of its own. The state could
equally be written with one clock $k \bmod T_D$ (and the constants $\phi_i$) instead of a
separate $\tau_i$ per producer; with aligned phases, $\tau_i = \tau$ for every $i$.

### 8.3 $m_i$, failed probes this period

The on/off state is **hidden**. The best the router can do is a belief, and by Eq. 2 the belief
depends on the failure history only through **how many** failures there were:
$d_i^{(m)} = \dfrac{d_i(1-n_i)^m}{d_i(1-n_i)^m + 1 - d_i}$.
The order and timing of the failures carry no extra information, so the single integer $m_i$
is a **sufficient statistic**: it replaces the whole history.

*Why store $m_i$ and not the belief itself?* They are equivalent (one is a function of the
other), but $m_i$ is an integer between 0 and $T_D$, so the state space stays **finite**. The
CMDP theorems used later (no duality gap; an optimal stationary policy exists) need that.

*Example* ($d = 0.5$, $n = 0.5$): with $m = 0$ the belief is 0.50 and with $m = 3$ it is 0.11.
These give different threshold decisions, so the state must hold $m$.

### 8.4 $\sigma_i$, whether $i$ has already answered this period

After a success the producer is **known** to be on (Assumption 5), so the belief is 1, not
$d_i^{(m)}$. And after that, a failure means only that the link dropped the packet: it says
nothing about sleep, so the belief stays at 1.

Without $\sigma_i$ two situations look identical:

| History this period | $m_i$ | True belief | Next probe succeeds w.p. |
|---|---|---|---|
| fail, fail | 2 | 0.20 | $0.20 \times n_i = 0.10$ |
| fail, fail, **success** | 2 | **1** | $n_i = 0.5$ |

"Reset $m$ to 0 on success" does not fix it either, because that gives belief $d_i = 0.5$,
not 1. One extra bit is needed. The bit also decides:
- **What a re-fetch costs.** With $\sigma_i = 1$ it is $1/n_i$ probes (Eq. 3); with $\sigma_i = 0$
  it is the full identification cost (Eq. 16).
- **Which probes count for learning.** Only probes with $\sigma_i = 1$ are clean link-only
  samples for $\hat n_i$ (Eq. 24).

### 8.5 Why the PIT $\mathcal{P}_k$ and the cache $\mathcal{H}_k$ are also in the state

- **PIT:** which items have waiting requests, and since when. That says which probes are
  worth anything, and when a request expires and is dropped.
- **Cache:** which items are resident and how much life each copy has left. That decides
  which requests are hits (free), and what a hit delivers.

### 8.6 Why this turns a hidden-state problem into an ordinary MDP

The true physical state also contains each producer's on/off bit $x_i$, which the router never
sees. That makes the problem **partially observed** (a POMDP). The standard fix is to act on the
belief. Usually a belief is a real-valued probability distribution, which is hard to work with.
Here it is fully determined by $(m_i, \sigma_i)$:
belief $= d_i^{(m_i)}$ if $\sigma_i = 0$, and $= 1$ if $\sigma_i = 1$.
So the "belief MDP" lives on the finite state $S_k$. It is an ordinary finite MDP, and all the
standard theory applies. That is why the paper can cite Altman for duality and Chow–Robbins–Siegmund for stopping.

### 8.7 Why liminf and limsup (Eq. 9)?

**The goal is a long-run average.** The router runs forever, so the natural score is reward per
minislot "in the long run": $\frac{1}{K}\mathbb{E}\big[\sum_{k<K} r_k\big]$ as $K \to \infty$. Here
$\mathbb{E}$ averages over the randomness (arrivals, sleep, loss), and $\frac1K$ makes it
per-minislot.

**Problem: the limit might not exist.** The problem is posed over **all** policies $\Pi$,
including strange, history-dependent ones, and for some of them the running average never
settles.

*Example.* A policy alternates "probe hard" and "stay silent" phases whose lengths double:
on for 1, off for 2, on for 4, off for 8, … Its running average energy keeps swinging: at the
end of each "on" phase it is about $2/3$ of the maximum, and at the end of each "off" phase
about $1/3$. It never converges, so "$\lim$" has no value.

**liminf and limsup always exist.**
- $\limsup_K a_K$ = the highest level the sequence keeps coming back to (here $2/3$).
- $\liminf_K a_K$ = the lowest level it keeps coming back to (here $1/3$).

Formally, $\liminf_K a_K = \lim_{K\to\infty} \inf_{j \ge K} a_j$: drop the first $K$ terms, take
the smallest value remaining, and let $K$ grow. (**inf**imum = greatest lower bound, roughly
the smallest value. **sup**remum = least upper bound, roughly the largest. "Roughly" because
the smallest or largest value need not actually be reached.) If the sequence does converge,
liminf = limsup = lim.

**Why liminf for reward and limsup for energy? Both are the cautious choice.**
- **Reward with liminf:** a policy is credited only with the freshness it is **guaranteed** to
  keep delivering, its worst long-run level. It cannot look good because of lucky stretches.
- **Energy with limsup:** the budget must hold even at the policy's **worst** long-run
  overspend. A policy that meets $E^\star$ only on some stretches is rejected.

With the oscillating policy above: its reward counts at the low level, its energy at the
high level, so it cannot game either one.

**In practice they vanish.** The state space is finite and the chain is unichain, so for
any **stationary** policy (decision depends only on the current state) the average converges,
and liminf = limsup = the ordinary average. Altman's result says an optimal policy can be
chosen stationary (randomizing in at most one state). So liminf/limsup are only there to make
the problem **well defined over all policies**; the solution itself is described by plain
long-run averages. This is the standard way to write an average-reward CMDP (Altman 1999).

---

## 9. Proof roadmap: which results make the solution correct, and how they connect to Eq. 8

*Numbers match the current long draft (old notation, after the 2026-10-26 revert).*

### 9.1 What "correct" has to mean

The problem is Eq. 8:

- **(8a)** maximize $J(\pi) = \mathbb{E}_\pi\big[\sum_r \mathbb{I}_s(r)\,\mathrm{RToF}(r)\big]$, the total freshness delivered;
- **(8b)** subject to $\mathcal{E}(\pi) = \mathbb{E}_\pi[\epsilon \cdot \text{probes per slot}] \le E^\star$.

The deployed rule is: in each minislot, among pending items with
$\rho_c d_i^{(m)} n_i (R_D - t) \ge \lambda\epsilon$, probe the one with the largest
$\rho_c d_i^{(m)} n_i (R_D - t)$, with $\lambda$ tuned by Eq. 10.

To call it "the solution" we must get from (8) to that rule. Every step is either **exact**
(a theorem) or an **approximation** (stated and measured). The chain:

```
 (8a)+(8b)  coupled problem: all items share the energy budget and the one radio
     │  Step 1: price the budget                     Eq. 9  + Lagrangian sufficiency
     ▼
 L(π,λ) = J − λ(E − E*)          items still coupled by the radio, the cache, the reward
     │  Step 2: relax radio to average, fix cache,   Theorem IV.1  (decomposition)
     │          credit success by w_c(t)              ← approximation A1 (surrogate reward)
     ▼
 Σ_c [ one stopping problem per item, state (m,t), cost λε per probe ]
     │  Step 3: solve each one exactly               Theorem IV.1(ii) (threshold, Eq. 12)
     ▼
 threshold rule at price λ
     │  Step 4: choose λ so (8b) holds exactly       Proposition V.2 (water-filling; Eq. 30 in proof)
     │                                               + Eq. 10 dual update finds λ*
     ▼
 threshold rule at λ*  =  optimal for the relaxed surrogate problem
     │  Step 5: restore "one probe per minislot"     index policy  ← approximation A2
     ▼
 DEPLOYED RULE
     │  Step 6: what does it actually achieve?       Proposition V.1, Eq. 19
     ▼
 predicted SAT, J, E  (Eqs. 26–28)  → compared with (8a), (8b) via Eq. 29: J = SAT·RToF
```

Supporting results that make the problem *this* small, now plain text: the degenerate interface (the only decision is
probe/stop), the truncation of Eq. 23 (why caching uses $\alpha = 0$), certainty equivalence (learned parameters give the
same decisions).

---

### 9.2 Step 1: pricing the budget (Eq. 9) — why a price can replace the constraint

**Statement used.** If $\pi_\lambda$ maximizes $\mathcal{L}(\pi, \lambda) = J(\pi) - \lambda(\mathcal{E}(\pi) - E^\star)$
and either (a) $\mathcal{E}(\pi_\lambda) = E^\star$, or (b) $\lambda = 0$ and $\mathcal{E}(\pi_\lambda) \le E^\star$,
then $\pi_\lambda$ solves (8).

**Proof (three lines, no CMDP needed).** Take any $\pi$ satisfying (8b). Because $\lambda \ge 0$
and $\mathcal{E}(\pi) - E^\star \le 0$:
$$J(\pi) \le J(\pi) - \lambda(\mathcal{E}(\pi) - E^\star) = \mathcal{L}(\pi, \lambda) \le \mathcal{L}(\pi_\lambda, \lambda) = J(\pi_\lambda).$$
The last equality uses (a) or (b), which make the penalty term zero. So no feasible policy beats
$\pi_\lambda$, and $\pi_\lambda$ is feasible. ∎

This is **Everett's Lagrangian sufficiency theorem** (1963). It needs only old notation.

**The catch.** Such a $\lambda$ must **exist**: as $\lambda$ rises, the energy of $\pi_\lambda$ falls
in **jumps** (an item gains or loses a whole probe), so it may skip past $E^\star$. The fix is to
**randomize** at the jump: use the larger allowance for one item with some probability. Step 4
(Proposition V.2) proves that this works. The draft had this justified by Altman's CMDP theorem,
which was removed with the CMDP notation. **Everett's theorem plus Proposition V.2 is a replacement
that needs no new notation.** It is now in both drafts, in the proof of Proposition V.2.

**Link to (8).** Step 1 turns "maximize (8a) subject to (8b)" into "maximize (8a) minus
$\lambda$ × energy", with no constraint left, provided we later pick $\lambda$ correctly (Step 4).

---

### 9.3 Step 2: Theorem IV.1 (Decomposition) — splitting into one problem per item

**Why needed.** Even with the budget priced, items are tied together in three ways:
1. **the radio**: at most one probe per minislot, so probing A means not probing B;
2. **the cache**: what is resident changes which requests are hits;
3. **the reward**: the true value of a fetch (all the requests it serves, now and from the
   cache later) depends on the future.

**What is done to each.**
1. Radio: relax "≤ 1 probe in **every** minislot" to "≤ 1 probe per minislot **on average**"
   (Whittle's relaxation). It needs no price: within the budget the router averages at most
   $E^\star/\epsilon \le 1$ probes per minislot, so the average limit already holds. **Exact relaxation,
   not exact for the original**: it allows bursts the real radio cannot do.
2. Cache: hold the resident set $\mathcal{H}$ fixed.
3. Reward: credit a success on $c$ at slot $t$ with $w_c(t) = \rho_c (R_D - t)$, a function of $c$
   and $t$ only, non-increasing in $t$. **This is approximation A1** (the surrogate).

**Statement.** Under these, (i) the priced objective is a **sum of independent per-item
problems**, each an optimal-stopping problem on $(m, t)$ with cost $\lambda\epsilon$ per probe; (ii) each
per-item problem is solved by the threshold rule (Step 3).

**Proof of (i), step by step.**
1. With energy priced, the objective is a constant ($\lambda E^\star$) plus
   $$\mathbb{E}\Big[\sum_c \big( w_c \cdot \mathbb{I}\{\text{success on } c\} - \lambda\epsilon \cdot \mathbb{I}\{\text{probe of } c\}\big)\Big],$$
   a **sum over items** of "reward when it succeeds minus price each time it is probed".
2. With the radio averaged, the router may probe **any subset** of pending items in a minislot,
   so "which item?" becomes a separate yes/no for each item.
3. A probe of $c$ succeeds with probability $d_i^{(m)} n_{i(c)}$. Its $m$ is changed **only by probes
   of $c$**, because each producer holds one item. And $w_c$ depends on $c$ alone. So item $c$'s
   term depends only on decisions about $c$.
4. A sum of terms, each depending on its own decisions, is maximized by maximizing each term
   separately.
5. Producer states are redrawn independently each period (Assumption 4), so each item's
   term is a sum over periods of independent copies of the same one-period problem: probe or
   stop on $(m, t)$, reward $w_c(t)$ on success (which ends the problem), cost $\lambda\epsilon$ per probe. ∎

**Link to (8).** After Step 2, maximizing (the priced, relaxed) (8a) means solving one small
problem per item. The objective is now **$\sum_c$ (per-item surrogate value)**, not (8a) exactly;
that is where A1 enters.

---

### 9.4 Step 3: Theorem IV.1(ii) (threshold rule) — solving each item exactly

**Statement.** For a success reward $w_c(t) \ge 0$ non-increasing in $t$ and cost $\lambda\epsilon$ per
probe, probing at $(m, t)$ with $t < T_D$ is optimal **iff** $d_i^{(m)} n_i w_c(t) \ge \lambda\epsilon$.
For $w_c(t) = \rho_c(R_D - t)$ this is Eq. 12.

**Set-up.** $g(m,t) = d_i^{(m)} n_i w_c(t) - \lambda\epsilon$ is the expected gain of one probe at $(m,t)$.
A failed probe moves $(m, t) \to (m+1, t+1)$; a skipped minislot moves $(m,t) \to (m, t+1)$;
success ends the problem.

**Step 1: the gain never goes up.** $d_i^{(m+1)} \le d_i^{(m)}$ (Eq. 2) and $w_c(t+1) \le w_c(t)$, so
$g$ can only fall along either move.

**Step 2: payoff = weighted sum of gains.** Because $d_i^{(m)}$ is the chance the producer is on
given the failures so far, a probe at $(m,t)$ is worth $g(m,t)$ in expectation. Any plan's payoff
is the sum of $g$ at the probes it sends, each weighted by the chance the item is still unserved.

**Step 3: negative now → stop.** Every probe still possible has $g < 0$ (Step 1), so every plan
that keeps probing earns less than 0, the value of stopping.

**Step 4: non-negative now → probe.** Probing now earns $g \ge 0$ and keeps the option to go on
(worth $\ge 0$, since stopping is always allowed). Waiting first only lowers $g$.

So: probe exactly while $g(m,t) \ge 0$, i.e. $d_i^{(m)} n_i w_c(t) \ge \lambda\epsilon$. ∎ This is the
"monotone case" of optimal stopping (Chow–Robbins–Siegmund): when the one-step gain can only
fall, the greedy one-step look-ahead rule is optimal. (Before 2026-10-27 the draft argued this
with a Bellman equation, a value function $V$, a closed set $\mathcal{B}$ and backward induction;
the four steps above say the same thing directly.)

**Link to (8).** Steps 1–3 give: *for every fixed $\lambda$, the threshold rule maximizes the
priced, relaxed surrogate of (8a)*. What remains is to choose $\lambda$ so that (8b) holds.

---

### 9.5 Step 4: Proposition V.2 (Meeting the budget) — choosing λ so the budget is met

**Why needed.** Step 1 (Everett) needs a $\lambda$ at which the threshold rule spends **exactly**
$E^\star$, and shows the rule is then optimal *with* the constraint, not just with the price.

**Set-up.** For item $c$ with allowance $M$ in a period: delivered value
$G_c(M) = \rho_c d_i \sum_{m < M} (1-n_i)^m n_i (R_D - m)$, expected probes $\mathbb{E}[X_c](M)$ from Eq. 16.

**Key calculation (proof).** With $q = 1 - n_i$:
- one more allowed probe adds value $G_c(M+1) - G_c(M) = \rho_c d_i q^M n_i (R_D - M)$
  (it is used only if the producer is on, $d_i$, and all $M$ earlier probes failed, $q^M$);
- and adds expected probes $\mathbb{E}[X_c](M+1) - \mathbb{E}[X_c](M) = d_i q^M + (1 - d_i)$
  (it is spent if the producer is off, or on but all earlier probes failed).

Their ratio:
$$\frac{\rho_c d_i q^M n_i (R_D - M)}{d_i q^M + 1 - d_i} = \rho_c\, n_i\, (R_D - M) \cdot \underbrace{\frac{d_i q^M}{d_i q^M + 1 - d_i}}_{= d_i^{(M)}} \qquad \text{(Eq. 30, now in the appendix proof)}$$

**This is exactly the index of Eq. 11.** "Probe while index ≥ $\lambda\epsilon$" is the same as "keep
adding probes while the extra freshness per extra probe is worth the price".

**Then:**
1. Both factors fall with $M$, so the ratio falls: each item's value-vs-energy curve is
   **concave** (diminishing returns).
2. For one item, stopping at the first $M$ whose ratio drops below $\lambda\epsilon$ maximizes
   $G_c - \lambda\epsilon\, \mathbb{E}[X_c]$.
3. For all items sharing one per-period energy budget
   $\sum_c \mathbb{E}[X_c] \le T_D \min(E^\star/\epsilon, 1)$, maximizing $\sum_c G_c$ is a
   "fractional knapsack" over concave curves. The optimum hands out increments in decreasing
   ratio order until the budget runs out (**water-filling**), taking the last one fractionally,
   which means randomizing one item's allowance.
4. "Take every increment whose ratio ≥ some level" is the threshold rule at
   price = that level. So the optimum **is** the threshold rule at the $\lambda^\star$ where the budget
   just binds, with at most one item randomized. ∎

**Link to (8).** This closes Step 1's gap: $\lambda^\star$ exists, (8b) holds with equality, and
by Everett the threshold rule at $\lambda^\star$ solves the **budget-constrained surrogate** problem.
**Eq. 10** (dual update) is how the router finds $\lambda^\star$ online: overspend raises $\lambda$,
underspend lowers it, and since total energy falls monotonically in $\lambda$ there is one root to track.

**Hidden assumption to flag.** $G_c$ uses $R_D - m$, so it assumes the item's $m$-th probe goes out at
slot $t = m$: the item is pending from the start of its period and probed every minislot. That is
the single-item case you raised earlier. With radio contention or late requests, $t > m$, and Proposition V.2 holds
only with the decayed $(R_D - t)$; the draft says this only implicitly ("the decay of $R_D - t$ can
only lower it", Eq. 19). It is now stated as a hypothesis of Proposition V.2.

---

### 9.6 Step 5: restoring "one probe per minislot" — the index policy (approximation A2)

The surrogate's optimum (Steps 2–4) may want two probes in the same minislot. The real router
picks the passing item with the largest index $\rho_c d_i^{(m)} n_i (R_D - t)$ and defers the rest.
This is a **Whittle-type index policy**. Its optimality for the hard-constrained problem is **not
proved** (it rarely can be). The draft does two things instead:
- **Proposition V.1(a)** (below): deferral can only reduce an item's probes, so its formulas become upper bounds.
- **Numerics:** the per-item problem is checked to be indexable (21 parameter combinations,
  1201-point subsidy grid), so the Whittle index exists at the evaluated parameters; the deployed
  index is not claimed to equal it.

At the nominal $E^\star = 0.4\epsilon$, about 0.4 probes per minislot on average, so collisions are
infrequent and A2 is mild. It grows as $E^\star \to \epsilon$.

---

### 9.7 Step 6: what the deployed rule achieves — connecting back to (8a) and (8b)

These do not prove optimality. They **compute** $J$ and $\mathcal{E}$ for the rule, so the theory
can be checked against simulation.

**Proposition V.1(a) (Eqs. 15–16), proof.** Condition on the hidden state for the period.
- On (probability $d_i$): the $M_c$ probes are independent Bernoulli($n_i$) trials (Assumption 6).
  At least one succeeds with probability $1 - (1-n_i)^{M_c}$. The router stops at the first success,
  so the probe count is a geometric variable truncated at $M_c$, with mean $(1 - (1-n_i)^{M_c})/n_i$.
- Off (probability $1 - d_i$): nothing succeeds, all $M_c$ probes are spent.
- Weight the two cases: Eq. 15 $P_s = d_i(1 - (1-n_i)^{M_c})$ and Eq. 16 $\mathbb{E}[X_c]$. ∎

The $M_c$ probes belong to the **period**, shared by all requests for $c$ (the belief persists), and
the outcome is evaluated under the **true** state, not the belief. Under contention an item gets
fewer than $M_c$ probes, and both formulas increase with $M_c$, so they become **upper bounds**.

**Stopping index (Eq. 19), derivation.** Work in log-odds $\ell(x) = \ln\frac{x}{1-x}$. Each failure subtracts
$I = \ln\frac{1}{1-n_i}$, so $\ell(d_i^{(m)}) = \ell(d_i) - mI$. The bar at full residual is $\theta_c$.
Probe $m$ passes iff $\ell(d_i) - mI \ge \ell(\theta_c)$, i.e. $m \le (\ell(d_i) - \ell(\theta_c))/I$.
Counting $m = 0, 1, \dots$ gives $\lfloor\cdot\rfloor + 1$. A smaller residual raises the bar, so it can
only lower the count. ∎ (The "better link gets fewer probes" derivative is no longer in the drafts.)

**Proposition V.1(b) (Eqs. 17–18), proof (renewal–reward).**
1. Under $R_D = T_D$ the belief, the probe count and the cached copy all reset at the period
   boundary, so periods are independent, identical cycles.
2. Renewal–reward theorem: long-run rate = (expected count per cycle) / (expected requests per cycle).
3. Per cycle, item $c$ gets $\rho_c T_D$ requests in $b_c$ groups (Eq. 14). The first group triggers
   the attempt, which succeeds with $P_s(c)$ (part a).
4. If it succeeds, every later group is served: from cache if $c \in \mathcal{H}$, otherwise by
   re-fetch, which succeeds because the producer is known on (Assumption 5). If it fails, none is.
5. Service: $s_c = P_s(c)\,\rho_c T_D / (\rho_c T_D) = P_s(c)$. Hits: only the $b_c - 1$ later groups,
   and only if cached, so $h_c = P_s(c)(1 - 1/b_c)^+$. ∎

Hypotheses: $R_D = T_D$, fixed $\mathcal{H}$, minislots before the first success not deducted,
re-fetch finishes in the period.

**Closing the loop to (8).**
- **Eq. 27**, the predicted $J$, is (8a) per issued request: fresh fetches credited $R_D$, hits $R_D/2$,
  weighted by demand.
- **Eq. 28**, the predicted $\mathcal{E}$, is the left side of (8b): identification probes plus re-fetches
  for uncached items.
- **Eq. 29**, $J = \mathrm{SAT} \cdot \mathrm{RToF}$, ties the objective to the reported metrics.

So the analysis predicts the **value of (8a)** and **checks (8b)** for the deployed rule. The
evaluation compares the predictions with simulation (Section X-H).

---

### 9.8 Supporting results (why the problem reduces this way)

| Result | What it guarantees | Proof idea |
|---|---|---|
| **Degenerate interface** (text) | the FIB fixes the producer, so the only decision is probe/stop; no routing choice to optimize | a one-element choice set allows one choice |
| **Truncation, Eq. 23** (text) | items behind bad links are never fetched, so CALU ($\alpha = 1$) has little to exploit; justifies $\alpha = 0$ | only fetched items are cached; admission test increases in $n_i$ |
| **Certainty equivalence** (text) | with enough data the learned allowance equals the true one, so Steps 3–4 still hold with estimated $n_i, d_i, \rho_c$ | finitely many strict inequalities, continuous in parameters; estimates converge a.s. (Eqs. 24–25) |
| **Eqs. 24–25** (estimators) | consistency and error size of $\hat n_i$, $\hat d_i$ | law of large numbers plus delta method on an invertible mean |

---

### 9.9 Summary: what is proved, what is assumed, what is missing

| Step | Result | Status |
|---|---|---|
| Price the budget | Everett sufficiency | **exact**; standard 3-line theorem, now in the proof of Proposition V.2 |
| Split per item | Theorem IV.1 | **exact for the relaxed problem**: radio averaged, $\mathcal{H}$ fixed, reward $w_c$ |
| Solve each item | Theorem IV.1(ii) | **exact** (monotone stopping: the gain only falls) |
| Meet the budget | Prop V.2 + Eq. 10 | **exact** for the surrogate, under the stated $t = m$ hypothesis |
| Surrogate reward $w_c$ | A1 | **approximation**; omits the batch and the cache continuation; gap measured |
| One probe per minislot | A2 (index policy) | **approximation**; not proved; Proposition V.1(a) bounds; indexability checked numerically |
| Predict $J$, $\mathcal{E}$ | Proposition V.1 | **exact under stated hypotheses**; accuracy measured |

**Added to both drafts on 2026-10-26** (formerly listed here as candidates):
1. Everett's sufficiency argument, in the proof of Proposition V.2, with water-filling supplying
   the existence of $\lambda^\star$.
2. The redundant-constraint argument (now a sentence before Theorem IV.1, so no second price $\mu$).
3. The hypothesis "the item's probes occupy consecutive minislots from the start of its period
   ($t = m$)" in Proposition V.2.
