# PreFACE — System Model and Analytical Backing

*Companion note to `PreFACE-short.tex` (§III–§V).
Sections 1–3 summarise what the draft already states; Section 4 is new analysis that is **not yet in the draft**.*

---

## 1. System model

**Setting.** One battery-powered NDNoT edge router serves $N$ duty-cycling IoT producers over lossy point-to-point links, on behalf of $C$ consumers. Each producer sources one transient item, so content $c$ maps to a known producer $i(c)$ (the FIB gives reachability, Assumption 1).

**Two timescales.**

| Scale | Symbol | Meaning |
|---|---|---|
| Minislot | 1 slot = 1 RTT | one probe (Interest) and its reply window |
| Duty-cycle period | $T_D$ slots | producer redraws on/off and republishes |
| Freshness lifetime | $R_D \ge T_D$ | a copy is servable for $R_D$ slots after publication |

A copy served $t$ slots after publication carries residual freshness $\mathrm{RToF} = R_D - t$.

**Uncertainty.**
- *Availability:* producer $i$ is on with probability $d_i$, drawn once per period and hidden (Assumption 2).
- *Loss:* each probe succeeds independently with probability $n_i$ (Assumption 3). Once one probe succeeds, the producer is known to be on for the rest of that period.
- *Belief:* after $m$ failed probes the router updates its belief that the producer is on:
  $b_{m+1} = \dfrac{b_m(1-n_i)}{b_m(1-n_i) + 1 - b_m}$, with $b_0 = d_i$.

**Demand.** Requests follow a Zipf distribution with rate $\rho_c = C\gamma p_c$. The PIT aggregates requests that arrive during a fetch, so one success serves a batch of $m_c$ requests.

**Energy.** Each probe costs $e_p$. Answered and unanswered probes may cost different amounts ($e^R$, $e^N$), giving an expected cost per probe of $\bar e_i = d_i n_i e^R + (1-d_i n_i)e^N$. A cache hit costs nothing.

## 2. Problem and relaxation

$$
\max_\pi \; J(\pi) = \mathbb{E}_\pi\Big[\sum_r \mathbb{I}_s(r)\,\mathrm{RToF}(r)\Big]
\quad\text{s.t.}\quad \mathcal{E}(\pi) \le E^\star
$$

This maximises delivered freshness subject to an *average* energy target. Relaxing the constraint with a single price $\lambda$ gives

$$
\mathcal{L} = J - \lambda(\mathcal{E} - E^\star),
\qquad
\lambda_{k+1} = [\lambda_k + \eta_k(\mathcal{E} - E^\star)]^+ .
$$

Here $\lambda$ is the value of one unit of energy, measured in units of freshness. Because of this one price, the coupled scheduling problem splits into a separate gain-versus-price comparison for each item.

## 3. The two PreFACE rules (already in the draft)

**Forwarding (Prop. IV.1).** Keep probing item $c$ while

$$
b_m \;\ge\; \frac{\lambda e_p}{\rho_c\, n_i\,(R_D - t)} .
$$

**Retention.** Evict the cached copy with the smallest $U_c = \dfrac{\rho_c R_c}{n_{i(c)}^{\alpha}}$, where $R_c$ is its remaining freshness. $\alpha=0$ gives LU and $\alpha=1$ gives CALU.

**Per-period service (Lemma V.1).** With $M_c$ probes allowed in a period:

$$
P_s = d_i\big(1-(1-n_i)^{M_c}\big), \qquad
\mathbb{E}[X_c] = d_i\frac{1-(1-n_i)^{M_c}}{n_i} + (1-d_i)M_c .
$$

These give the *service ceiling* $s_c \le d_i$: no amount of demand or cache buys more service than the producer's availability allows.

## 4. New analytical backing: optimal probing and RToF

Notation for this section: $q = 1-n_i$, and $\theta_0 = \lambda e_p / (\rho_c n_i R_D)$ is the threshold at $t=0$.

### 4.1 Closed-form belief
In odds-against form, $u_m = (1-b_m)/b_m$, the update is just $u_{m+1} = u_m / q$. So

$$
\boxed{\,b_m = \frac{d_i q^m}{d_i q^m + 1 - d_i}\,}
$$

This is the exact Bayes posterior after $m$ failures. The draft currently gives only the recursion.

### 4.2 The threshold is the exact optimum of the per-period subproblem
Over one period, let $G(M)$ be the expected freshness delivered with $M$ probes and $\mathbb{E}[X](M)$ the expected probes spent:

$$
G(M) = d_i\sum_{m<M} q^m n_i (R_D - m), \qquad \mathbb{E}[X](M) \text{ as in Lemma V.1.}
$$

Adding one more probe changes them by $\Delta G = d_i q^M n_i (R_D - M)$ and $\Delta\mathbb{E}[X] = d_i q^M + 1 - d_i$. Their ratio is exactly

$$
\frac{\Delta G}{\Delta \mathbb{E}[X]} = n_i\,(R_D - M)\, b_M .
$$

So "probe while $\rho_c\,\Delta G/\Delta\mathbb{E}[X] \ge \lambda e_p$" **is** the threshold of Prop. IV.1. Both factors fall with $M$, so the ratio is strictly decreasing and greedy stopping is optimal (the monotone case of optimal stopping).

*Effect on the draft:* §IV-A says "a priced $O(1)$ threshold rule, not an optimality result". That is right for the full problem, which also has PIT batching and the value of a cached copy. For the per-item, per-period forwarding subproblem, however, the rule is the exact Lagrangian optimum, not a myopic surrogate.

### 4.3 Optimal number of probes per period
Fixing the threshold at $\theta_0$:

$$
\boxed{\,M^\star = \left\lfloor
\frac{\ln\frac{d_i}{1-d_i} + \ln\frac{1-\theta_0}{\theta_0}}{\ln\frac{1}{1-n_i}}
\right\rfloor + 1,
\qquad M_c = \min(M^\star, T_D)\,}
$$

**Reading.** The numerator is a log-odds budget: the prior odds that the producer is awake plus the price odds. The denominator is the information one failed probe carries about "asleep". The router keeps probing until the evidence from failures uses up that budget.

**Two-timescale boundary.** The price is what stops probing when $M^\star < T_D$. The end of the period stops it only when $M^\star \ge T_D$, i.e. under very high demand or very poor links.

**Prediction: better links get fewer probes.** On a good link, a failure is strong evidence that the producer is asleep, so the router gives up early. On a bad link, failures say little, so it persists.

| $n_i$ | $M^\star$ (exact) | $M^\star$ (closed form) | $P_s$ | $\mathbb{E}[\mathrm{RToF}\mid\text{served}]$ |
|---|---|---|---|---|
| 0.30 | 6 | 6 | 0.529 | 38.47 |
| 0.55 | 4 | 4 | 0.575 | 39.35 |
| 0.75 | 3 | 3 | 0.591 | 39.71 |
| 0.92 | 2 | 2 | 0.596 | 39.93 |

*Example parameters: $R_D=40$, $d_i=0.6$, $\rho_c=0.8$, $\lambda e_p=1.593$. "Exact" iterates the full threshold including the $(R_D-t)$ decay. A wider check matched in 26 of 27 cases.*

### 4.4 Optimal RToF per fetch

$$
\boxed{\,\mathbb{E}[\mathrm{RToF}\mid\text{served}] = R_D - \frac{q}{n_i}\cdot
\frac{1 - Mq^{M-1} + (M-1)q^M}{1-q^M}
\;\xrightarrow{M\to\infty}\; R_D - \frac{1-n_i}{n_i}\,}
$$

**Reading.** The freshness a lossy link costs equals the expected number of failed attempts before the success.

Stopping at $M^\star$ slightly *raises* freshness per fetch above this limit, because it discards exactly the late successes that would have arrived nearly stale. Within a period, then, the budget is paid for in service ($P_s$ falls), not in freshness per fetch.

## 5. What is verified and what is not

| Claim | Status |
|---|---|
| 4.1 closed-form belief | exact; checked against the recursion |
| 4.2 marginal-ratio identity | exact; checked to 5 d.p. |
| 4.3 $M^\star$ closed form | approximate (frozen $\theta$); 26/27 exact matches |
| 4.4 RToF formula | exact; checked by brute force |
| "Better links get fewer probes" in the simulator | **verified** (holds away from abandonment; exact condition in the draft's Prop. V.2): head item 10 → 2 probes as $n$ goes 0.3 → 0.9 |
| "Budget costs service, not freshness" at system level | **does not hold**: across the λ sweep, freshness per served request falls (34.3 → 21.2 as λ goes 0.25 → 4.0), because a higher price means more requests are served from older cached copies. State it per fetch only. |

The forwarding-only model reproduces the simulator only roughly (SAT 0.450 vs 0.517) because it omits the cache, PIT batching and repeat fetches within a period. This is consistent with the draft's existing 20.1% mean error for the closed forms. These results describe the structure of the stopping problem; they are not a throughput predictor.

**Cost to add to the draft:** about half a page, covering a lemma (4.1), a strengthened remark under Prop. IV.1 (4.2), and one proposition (4.3 and 4.4). The review build is already at the 30-page limit.
