# Problem Proposal: Energy-Priced Probing and Caching for Duty-Cycled NDNoT Producers

*A plain-language companion to `PreFACE-short.tex`. It walks through every numbered equation in the short draft, (1)–(21), in the draft's own numbering, plus the few unnumbered ones that matter (the Bellman equation in the proofs, the truncation bound, the learning bonus and the fairness floor). Each equation gets three things: what it says, why it holds, and what it is used for. Numbers quoted from the simulator are the draft's macro values.*

---

## 0. The story in one paragraph

A battery-powered NDN edge router fetches short-lived sensor readings from IoT producers that sleep most of the time and sit behind lossy radio links. Every fetch attempt (a *probe*, one Interest) costs energy. The router cannot see whether a producer is awake, so a silence could mean "asleep" or "packet lost". The paper gives the router **one number, a price λ for energy**. With that price, it answers two questions:

1. **Forwarding:** should I spend one more probe on this item now?
2. **Caching:** which stored copy should I throw away when the cache is full?

Both answers are one-line comparisons of the form "what I gain" against "what it costs at price λ".

---

## 1. Time, freshness and demand

**Two clocks.**

| Clock | Symbol | Meaning |
|---|---|---|
| Minislot | 1 slot = 1 round trip | one probe and its reply window |
| Duty-cycle period (macro slot) | $T_D$ slots | the producer wakes or sleeps for the whole period and publishes one new reading |
| Freshness lifetime | $R_D \ge T_D$ slots | how long a reading stays useful after it is published |

**Eq. (1) — residual freshness.**

$$
\mathrm{RToF} = R_D - (\tau - t_p)
$$

- *What it says:* a reading published at slot $t_p$ and delivered at slot $\tau$ has $R_D-(\tau-t_p)$ slots of usefulness left.
- *In words:* a reading is like milk with a best-before date. Every slot you wait costs one slot of shelf life.
- *Used for:* writing $t=\tau-t_p$, a success at slot $t$ of the period is worth $R_D-t$. This is the "gain" side of the forwarding rule.

**Demand (no number in the draft).** Item $c$ is requested at rate $\rho_c = C\gamma p_c$: $C$ consumers, each requesting with probability $\gamma$ per slot, and Zipf popularity $p_c$. Popular items have large $\rho_c$. Requests that arrive while a fetch is already in flight wait in the PIT and are served together, $m_c$ of them on average.

---

## 2. What the router does not know

**Assumption 1 (reachability).** The FIB tells the router which producer $i(c)$ holds item $c$, so there is no "which interface?" question. A probe fails only because the producer is asleep or the packet was lost.

**Notation note.** $d_i$ is the *duty-cycle* (awake) probability, not a success probability. Success has its own symbols: $n_i$ for one probe getting through, $P_s(c)$ for a period's fetch succeeding, and $s_c$ for the fraction of requests served. (The plain letter $s$ is the Zipf exponent.)

**Assumption 2 (duty cycling).** At the start of each period, producer $i$ is awake with probability $d_i$ and stays that way for the whole period. The router cannot observe this. It keeps a **belief** $b_m$, the probability that the producer is awake after $m$ unanswered probes.

**Eq. (2) — belief update after a silence.**

$$
b_{m+1} = \frac{b_m(1-n_i)}{b_m(1-n_i) + 1 - b_m}, \qquad b_0 = d_i
$$

- *What it says:* this is Bayes' rule. A silence happens with probability $(1-n_i)$ if the producer is awake (the packet was lost) and with probability 1 if it is asleep.
- *In words:* each silence makes "asleep" more believable, and the belief only goes down until a reply arrives.
- *Closed form:*
  $$
  b_m = \frac{d_i(1-n_i)^m}{d_i(1-n_i)^m + 1 - d_i},
  \qquad
  \ln\frac{b_m}{1-b_m} = \ln\frac{d_i}{1-d_i} - m\ln\frac{1}{1-n_i}.
  $$
  The log-odds of "awake" fall by the same amount, $I_i = \ln\frac{1}{1-n_i}$, for every silence. $I_i$ is the *evidence of sleep in one silence*. On a good link ($n_i$ near 1), a silence is strong evidence, because packets rarely get lost there.

**Assumption 3 (lossy link).** Each probe to an awake producer gets through with probability $n_i$, independently. Once one probe succeeds, the router *knows* the producer is awake for the rest of the period, so later fetches of the same item cost only $1/n_i$ probes on average, the expected number of tries until a success.

---

## 3. Energy

**Eq. (3) — expected cost of one probe.**

$$
\bar e_i = d_i n_i\, e^{R} + (1 - d_i n_i)\, e^{N}
$$

- *What it says:* a probe gets a reply with probability $d_i n_i$ (awake *and* not lost). An answered probe costs $e^R$ (transmit plus receive). An unanswered one costs $e^N$ (transmit, then keep the receiver listening for the whole reply window).
- *In words:* on low-power radios, listening costs about as much as talking, so silence is not free.
- *Used for:* the simulator runs the simple case $e^R = e^N = e_p$, one fixed cost per probe (0.51 mJ for the OpenMote-CC2538 radio). Eq. (9) shows the rule keeps its form when the two costs differ.

---

## 4. The optimization problem

**Eq. (4) — the problem.**

$$
\text{(4a)}\quad \max_\pi\; J(\pi) = \mathbb{E}_\pi\Big[\sum_r \mathbb{I}_s(r)\,\mathrm{RToF}(r)\Big]
\qquad
\text{(4b)}\quad \text{s.t. } \mathcal{E}(\pi) = \mathbb{E}_\pi[e_p\cdot\text{probes per slot}] \le E^\star
$$

- *What it says:* choose a policy $\pi$ (when to probe, what to cache) that delivers the most freshness in total. A request $r$ scores its residual freshness if it is served ($\mathbb{I}_s(r)=1$) and zero otherwise. Average energy per slot must stay below the target $E^\star$.
- *In words:* serve as many requests as possible, as fresh as possible, without draining the battery faster than planned.
- *Note:* $J$ is reported per *issued* request, not per served request. Otherwise a policy could look good by giving up on hard items. The satisfaction ratio $\mathrm{SAT}$ = served / issued is reported alongside.
- *Why it is hard:* every item competes for one shared energy budget, and the cache couples the items too.

**Eq. (5) — the Lagrangian (put a price on energy).**

$$
\mathcal{L}(\pi,\lambda) = J(\pi) - \lambda\big(\mathcal{E}(\pi) - E^\star\big)
$$

- *What it says:* instead of a hard budget, charge λ units of freshness for each unit of energy.
- *In words:* once energy has a price, every item can decide for itself. "Is this probe worth λ·eₚ?" No item needs to know what the others are doing. This is what splits one big coupled problem into many tiny independent ones.
- *Note:* only probing costs energy. Keeping a copy in the cache is free, so the cache is coupled to forwarding only through what forwarding manages to fetch.

**Eq. (6) — how the router finds the right price.**

$$
\lambda_{k+1} = \big[\lambda_k + \eta_k(\mathcal{E}(\lambda_k) - E^\star)\big]^+
$$

- *What it says:* if the router spent more than the target, raise the price. If it spent less, lower it, but never below zero. The step sizes $\eta_k$ shrink over time ($\sum\eta_k=\infty$, $\sum\eta_k^2<\infty$).
- *In words:* a thermostat for energy.
- *Guarantee:* for a policy that maximizes (5) exactly, this converges to the right price λ*. Prop. V.3 (Eq. 15) shows the forwarding rule is exactly such a maximizer for the per-period problem, so (6) is tracking the root of one monotone equation.

---

## 5. Rule 1 — forwarding (per minislot)

**Eq. (7) — the value of one more probe.**

$$
\Delta(c,t) = \rho_c\, b_m\, n_i\, (R_D - t) - \lambda e_p
$$

Read it left to right:

| Factor | Meaning |
|---|---|
| $\rho_c$ | how many people want this item |
| $b_m$ | chance the producer is awake |
| $n_i$ | chance the packet gets through |
| $R_D - t$ | freshness the reading still has |
| $\lambda e_p$ | the price of the probe's energy |

$b_m n_i$ is the probability that this probe succeeds. Multiplied by demand and freshness, it gives the expected gain. The price is subtracted.

**Eq. (8) — Prop. IV.1, the threshold rule.** Keep probing while $\Delta \ge 0$, i.e.

$$
b_m \;\ge\; \frac{\lambda e_p}{\rho_c\, n_i\, (R_D - t)}
$$

- *In words:* keep trying while you still believe enough that the producer is awake. Popular items have a lower bar, so the router tries harder for them. As time passes the bar rises, because the reading is getting stale, while the belief falls with every silence. Eventually the two cross and the router gives up.
- *Why it is optimal (appendix, Bellman equation):*
  $$
  J^\star(m,t) = \max\big\{0,\; \Delta(c,t) + (1 - b_m n_i)\, J^\star(m{+}1, t{+}1)\big\}, \qquad J^\star(\cdot, T_D) = 0.
  $$
  The router can stop (value 0) or probe: it collects Δ now and, if the probe fails, faces the same choice one step later. Both $b_m$ and $R_D - t$ only go down. So once Δ turns negative, it stays negative. In that "monotone" case, stopping theory says the one-step look-ahead rule is optimal.
- *Cost:* one comparison per item per slot, $O(1)$.
- *$M_c$:* the number of probes the rule allows in one period. The belief and the count carry over between requests within a period, so $M_c$ belongs to the period, not to a request.

**Eq. (9) — when answered and unanswered probes cost differently.**

$$
b_m\, n_i\big[\rho_c(R_D - t) - \lambda(e^R - e^N)\big] \;\ge\; \lambda e^N
$$

- *In words:* the rule is still "belief above a bar". Only the height of the bar changes. Pricing the outcome changes the numbers, not the shape of the rule.

**Reduction to the earlier work (Remark, unnumbered).** The FRESH rule is $b_m \ge \lambda e_p/(n_i(R_D-t))$, with no demand weight. Eq. (8) becomes FRESH when every item is equally popular (Zipf skew $s=0$). So $s=0$ is a built-in control experiment in which PreFACE's extra ingredient is switched off.

**Interface choice is trivial (Remark).** Each item has exactly one producer, so the only real decision is probe or stop. Every policy, learned or not, picks the same next hop.

---

## 6. Rule 2 — caching

**Eq. (10) — retention utility.**

$$
U_c = \frac{\rho_c\, R_c}{n_{i(c)}^{\alpha}}, \qquad \alpha \in \{0, 1\}
$$

- *What it says:* a cached copy is worth (demand) × (freshness it still has), divided by link quality if α = 1. $R_c = [R_D - (\tau - t_f)]^+$ is the copy's remaining life.
- *Rule:* when the cache is full, throw out the copy with the smallest $U_c$. Admit a new copy only if it beats that minimum.
- *α = 0 (LU):* keep what is popular and fresh.
- *α = 1 (CALU):* also prefer copies from bad links, because re-fetching them is expensive ($1/n_i$ probes each).

**Truncation bound (Prop. IV.2, unnumbered).** An item can only be cached if it was fetched, and it is fetched only if the very first probe passes Eq. (8) at $m=0$, $t=0$:

$$
n_{i(c)} \;\ge\; \frac{\lambda e_p}{\rho_c\, d_i\, R_D}.
$$

- *In words:* forwarding never fetches items behind the worst links, so they never reach the cache. The tighter the budget (larger λ), the more of the bad links are cut off. CALU's α = 1 exists to favour bad-link items, but those are exactly the ones forwarding has already filtered out. That is why α = 0 is the default.

---

## 7. Learning the inputs (no new numbered equations)

The rules need $n_i$, $d_i$ and $\rho_c$. The router estimates them from traffic it already handles:

- **$n_i$:** from probes sent after the period's first success. These are clean coin flips with probability $n_i$ (Assumption 3).
- **$d_i$:** from the fraction of periods in which the producer answered at least once.
- **$\rho_c$:** from a moving count of Interests per name, which the PIT already sees.

**Prop. IV.3 (certainty equivalence).** If the estimates converge to the truth, the rule using them eventually makes the same decision as the rule using the true values, except exactly on the threshold.

**Exploration bonus (Remark).** Adding $w\lambda e_p/(1+\kappa_i)$ to the index for a producer seen in only $\kappa_i$ periods keeps the router from never revisiting a producer it underestimated early.

**Fairness floor (Section VI).** Weighting by $\max(\rho_c, f\bar\rho)$ instead of $\rho_c$ stops unpopular items from being starved, at a small cost in total freshness.

---

## 8. What one period looks like (macro slot)

**Eq. (11) — number of request groups per period.**

$$
b_c = \frac{\rho_c T_D}{m_c}
$$

- *In words:* $\rho_c T_D$ requests arrive in a period, bundled $m_c$ at a time by the PIT. So the router has to have the item on hand $b_c$ separate times.

**Eqs. (12)–(13) — Lemma V.1, service and cost per period.** With an allowance of $M_c$ probes:

$$
\text{(12)}\quad P_s(c) = d_i\big(1 - (1-n_i)^{M_c}\big)
\qquad
\text{(13)}\quad \mathbb{E}[X_c] = d_i\,\frac{1 - (1-n_i)^{M_c}}{n_i} + (1-d_i)\, M_c
$$

- *(12) in words:* to succeed, the producer must be awake (probability $d_i$), and at least one of the $M_c$ probes must get through.
- *(13) in words:* if it is awake (probability $d_i$), the router stops at the first success, so it uses about $1/n_i$ probes, capped at $M_c$. If it is asleep (probability $1-d_i$), every one of the $M_c$ probes is wasted.
- *The key consequence, the service ceiling:* $P_s(c) \le d_i$ no matter how large $M_c$ is. No amount of demand, energy or cache can serve a producer more often than it is awake.

**Eq. (14) — Prop. V.2, the stopping index (closed form for $M_c$).** Let $\theta_c = \lambda e_p / (\rho_c n_i R_D)$ be the bar of Eq. (8) at the first probe of the period. Then

$$
\boxed{\;M_c^0 = \left\lfloor \frac{\ln\dfrac{d_i}{1-d_i} + \ln\dfrac{1-\theta_c}{\theta_c}}{\ln\dfrac{1}{1-n_i}} \right\rfloor + 1\;}
$$

capped at $T_D$, and $0$ if $\theta_c \ge 1$.

- *Why:* the belief's log-odds fall in equal steps (Eq. 2), so "belief ≥ bar" becomes "number of silences ≤ some number".
- *In words:*
  - **Numerator = a log-odds budget.** It is how confident the router starts that the producer is awake (prior), plus how cheap energy is relative to this item's value (price).
  - **Denominator = what one silence costs that budget.**
  - The router keeps probing until silences have used up the budget.
- *Surprising consequence:* on a *better* link, the router gives up *sooner*. A silence there is strong evidence of sleep. Precisely, the real-valued index falls with $n_i$ iff it exceeds $(1-n_i)/(n_i(1-\theta_c))$. That holds for most items, but not for items right at the edge of being worth probing. For those, a better link is what makes them worth probing at all.
- *Example* ($d=0.6$, $\rho=0.8$, $\lambda e_p = 1.593$, $R_D = 40$):

  | $n_i$ | 0.30 | 0.55 | 0.75 | 0.92 |
  |---|---|---|---|---|
  | $M_c^0$ | 6 | 4 | 3 | 2 |

- *Time decay:* the formula holds $R_D - t$ at $R_D$. The real bar rises with $t$, so the true allowance can only be equal or smaller.

**Eq. (15) — Prop. V.3, the threshold is the optimum of the period's problem.** Let $G_c(M) = \rho_c d_i \sum_{m<M}(1-n_i)^m n_i(R_D - m)$ be the expected freshness an allowance of $M$ probes delivers. Then

$$
\frac{G_c(M{+}1) - G_c(M)}{\mathbb{E}[X_c](M{+}1) - \mathbb{E}[X_c](M)} = \rho_c\, n_i\, (R_D - M)\, b_M
$$

- *What it says:* the freshness bought by the $(M{+}1)$-th probe, divided by the energy it costs on average, is exactly the left side of Eq. (8).
- *In words:* every additional probe buys less than the one before. Its ratio only goes down, because both $b_M$ and $R_D - M$ fall.
- *Consequences:*
  1. For one item, "probe while the ratio ≥ λeₚ", which is Eq. (8), maximizes freshness minus priced energy. It is optimal, not a heuristic.
  2. For all items under one shared budget, the optimum is **water-filling**. Line up every possible "next probe" of every item, best ratio first, and accept them until the energy budget runs out. At most one item gets a randomized last probe, which is allowed because the budget is an average. That is exactly Eq. (8) at the price λ* where the budget is just used up, and Eq. (6) is the procedure that finds λ*.
- *Scope:* this is optimal for the per-period forwarding problem. It does not cover the full problem (4), which also includes PIT batching and the future value of a cached copy.

**Eq. (16) — freshness per fetch.** Given that a fetch succeeds, the expected number of silences before it is

$$
F(M) = \frac{q}{n_i}\cdot\frac{1 - Mq^{M-1} + (M-1)q^M}{1 - q^M}, \qquad q = 1 - n_i,
$$

which rises toward $(1-n_i)/n_i$ as $M$ grows.

- *In words:* each silence costs one slot of freshness, so a fetch arrives with about $R_D - (1-n_i)/n_i$ left. A tighter budget makes the router *succeed less often* ($P_s$ falls). It does not make successful fetches staler.
- *Caveat:* per **served request**, freshness does fall as the price rises, from 33.8 at λ = 0.05 to 21.2 at λ = 4.0. With fewer fetches, more requests are served from older cached copies.

**Eqs. (17)–(18) — Prop. V.4, service and hit probability per request.**

$$
\text{(17)}\quad s_c = P_s(c)
\qquad
\text{(18)}\quad h_c = P_s(c)\Big(1 - \frac{1}{b_c}\Big)^+ \text{ if } c \text{ is cached}, \quad h_c = 0 \text{ otherwise}
$$

- *(17) in words:* the first request group of the period triggers a fetch. If it succeeds, every later request in that period is served too (the producer is known to be awake). If it fails, none is. So the fraction of requests served equals the chance the period's fetch succeeds.
- *(18) in words:* if the item is in the cache, every group except the first (which the fetch itself served) is a cache hit. That is a fraction $1 - 1/b_c$ of the groups.
- *Consequence:* the cache does not raise service above the ceiling $d_i$. It turns requests that would be served anyway into ones that **cost no energy**.

**Eqs. (19)–(21) — the network-level metrics.**

$$
\text{(19)}\quad \mathrm{SAT} = \frac{\sum_c \rho_c\, s_c}{\sum_c \rho_c}
$$

$$
\text{(20)}\quad J = \frac{\sum_c \rho_c\big[h_c\,\tfrac{R_D}{2} + (s_c - h_c)\, R_D\big]}{\sum_c \rho_c}
$$

$$
\text{(21)}\quad \mathcal{E} = \frac{e_p}{T_D}\sum_c\Big[\mathbb{E}[X_c] + \mathbb{I}\{c \notin \mathcal{H}\}\,\frac{P_s(c)\,[b_c - 1]^+}{n_{i(c)}}\Big]
$$

- *(19):* the demand-weighted fraction of requests served.
- *(20):* the demand-weighted freshness. A cache hit is credited half a lifetime ($R_D/2$, an average-age copy) and a fresh fetch a full lifetime ($R_D$).
- *(21):* energy per slot. It has two parts. The first, $\mathbb{E}[X_c]$, is paid once per period to find out whether the producer is awake. The second applies only to items **not** in the cache: every later request group triggers a re-fetch at $1/n_i$ probes. **That second term is exactly what the cache saves.**
- *Accuracy:* across 178 simulated-versus-analytical pairs, these closed forms are within 20.1% of the simulator on average. They are best on SAT and J and worst on hit rate, because a small cache turns over faster than the model assumes. They are a structural explanation, not a precise predictor.

---

## 9. Closed-form optimum: what exists and what does not

| Quantity | Closed form? |
|---|---|
| Probes per period $M_c$ for a given λ | **Yes**: Eq. (14) |
| $P_s$, $\mathbb{E}[X]$, $G$, freshness per fetch for a given $M$ | **Yes**: Eqs. (12), (13), (16) |
| The optimal policy for the per-period problem | **Yes, in structure**: Eq. (8) at λ* (Eq. 15, water-filling) |
| λ* with different items | **No**: the root of one monotone equation, found by bisection or by Eq. (6) |
| λ* when all items are identical | **Yes**: Lambert W, below |
| How many items are probed under Zipf demand | **Yes**: $N_{\text{act}} = \min\big(N, (\rho_1 d n R_D/\lambda e_p)^{1/s}\big)$ |

**Identical items (Lambert W; in the long draft only).** With a per-item budget of $k$ probes per period, let $A = 1-d$, $B = d/n$ and $I = \ln\frac{1}{1-n}$. Then

$$
M_k = \frac{k - B}{A} + \frac{1}{I}\,W_0\!\left(\frac{IB}{A}\,e^{-I(k-B)/A}\right),
\qquad
\lambda^\star e_p = \rho\, n\, (R_D - M_k)\, b_{M_k}.
$$

*Example:* $d = 0.6$, $n = 0.55$, $k = 3$ gives $M_k = 4.83$, so the optimum mixes 4 and 5 probes per period.

---

## 10. What the simulator confirms

| Prediction | Simulator (70 runs, every probe logged) |
|---|---|
| Probes spent in a period with no reply = $M_c^0$ (Eq. 14) | 99.3% of 2,070 producer–seed pairs exactly; the rest take the smaller, time-decayed count, as Prop. V.2 allows |
| Service per period, Eq. (12) | within 3.7% |
| Probes per period, Eq. (13) | within 0.8% |
| Silences before a success, Eq. (16) | 0.180 measured, 0.180 predicted |
| Better link → fewer probes (popular item, n = 0.3, 0.5, 0.7, 0.9) | 10, 6, 4, 2 probes, as predicted, in every seed |
| Eqs. (19)–(21) against the full system | 20.1% mean error; structural, not predictive |

---

## 11. Open problems

1. **PIT batching and cache value inside the forwarding rule.** A success also serves the $m_c$ waiting requests and creates a cache entry that is worth something later. Adding these to Eq. (7) couples the items again, so the clean per-item split is lost.
2. **Refresh or reuse when $R_D > T_D$.** A copy outlives its period, so each period poses a choice: re-fetch, or keep serving the ageing copy. This is a restless-bandit problem.
3. **Shared radio channel.** With contention, $n_i$ depends on how much the router itself transmits.
4. **Hard per-slot cap.** A cap $B$ on each slot, not just on average, adds a small knapsack problem per slot. The ranking by Eq. (15) still applies, but Eq. (14) no longer gives $M_c$ exactly.
