# PreFACE under random arrivals: the analysis explained simply

*A plain-language companion to `PreFACE-analysis-random-arrivals.pdf` (28 October 2026). That
note rebuilds the analysis from the system model alone, with requests arriving at random. It is
not yet in `PreFACE.tex` or `PreFACE-short.tex`. The numbers (Theorem 3, Proposition 8, …) are
the ones in that PDF. Each part says what the result says, why it holds, and a small example.*

---

## 0. The question the analysis answers

An edge router sits between consumers and sleepy IoT producers. Requests for an item arrive at
random. The router has one radio, so it can send **one probe per minislot**, and it has a limited
energy budget. Every minislot it must decide:

> **Is it worth spending a probe on this producer now, given that it may be asleep?**

The analysis answers four things:
1. **What is the best possible decision rule?** (Sections 2–3)
2. **How do we make it respect the energy budget?** (Section 4)
3. **How well does a given rule perform?** Exact formulas for satisfaction, hit rate,
   freshness and energy. (Section 5)
4. **How far is PreFACE from the best possible?** (Section 7)

Section 6 runs all of it on a four-slot toy example you can check by hand.

**What changed from the earlier analysis.** It assumed a fixed number of requests waiting at
the start of each period. Here requests trickle in at random, so three things matter that the
old analysis ignored:
- the router can only start probing **once the first request arrives**, at a random slot;
- while probes fail, **requests pile up** in the PIT (Pending Interest Table);
- so what a success is worth depends on **when** it happens and **how many** are waiting.

Under the same settings, the old formula overstated satisfaction by 9–21%.

---

## 1. The setting (M1–M7) in plain words

Time is counted in **minislots** (one round trip each). Producer $i$ has **periods** of $T = T_D$
minislots (40 in the nominal setting). Inside a period, $t = 0, 1, \dots, T-1$ counts the minislots
since the period started.

| Rule | What it says | Why it matters |
|---|---|---|
| **M1 Producer** | The producer is awake for the **whole** period with probability $d_i$, or asleep for the whole period. If awake, a probe gets through with probability $n_i$. | A failed probe means either "asleep" or "unlucky link", so failures are evidence the producer is asleep. |
| **M2 Arrivals** | Each of $C$ consumers asks in each minislot with probability $\gamma$, for item $c$ with Zipf probability $p_c$. So $A_t$, the number of requests for $c$ in slot $t$, is Binomial$(C, \gamma p_c)$, with mean $\rho_c = C\gamma p_c$. | **This is the random-arrival part.** $A_t$ is random, not a fixed number. |
| **M3 Slot order** | Requests arrive at the start of a slot, then the router sends its one probe. | A request that arrives in slot $t$ can be served by slot $t$'s probe. |
| **M4 Freshness** | The producer publishes when its period starts. Data served at slot $t$ has residual freshness $r_t = R_D - t$ (here $R_D = T$). | Serving later is worth less. |
| **M5 PIT** | Requests wait in the PIT; one successful fetch serves **all** of them. $Q_t$ is how many are waiting at slot $t$. Requests still waiting at the period's end are dropped. | One probe can serve many requests. |
| **M6 Cache** | The cached set $\mathcal H$ is fixed. A cached item, once fetched, serves every later request as a hit. An uncached item needs a re-fetch for later requests, but the producer is now known to be awake. | Cached and uncached items behave differently (Section 3). |
| **M7 Energy** | Each probe costs $\epsilon$. Average energy must stay $\le E^\star$ per minislot. At most one probe per minislot. | The two limits the router must respect. |

**The goal (objective 8):** deliver as much freshness as possible per issued request, while
keeping energy within budget.

### The belief: what failures tell the router

Before probing, the router believes the producer is awake with probability $d_i$. Each failure
lowers that belief:

$$d_i^{(m+1)} = \frac{d_i^{(m)}(1-n_i)}{d_i^{(m)}(1-n_i) + 1 - d_i^{(m)}}, \qquad d_i^{(0)} = d_i .$$

The chance that the **next** probe succeeds is $p_m = d_i^{(m)} n_i$.

**Example** ($d_i = 0.6$, $n_i = 0.8$):

| failures so far $m$ | belief awake $d_i^{(m)}$ | next probe succeeds $p_m$ |
|---|---|---|
| 0 | 0.600 | 0.480 |
| 1 | 0.231 | 0.185 |
| 2 | 0.057 | 0.045 |

After two failures the router is fairly sure the producer is asleep. The belief resets to $d_i$
when the next period starts.

---

## 2. Turning one big problem into many small ones (Theorem 1)

The real problem is hard: 50 items, one radio, one shared budget, and random arrivals for all of
them. Two simplifications make it tractable.

**(a) Put a price on energy.** Instead of a hard budget, every probe costs $\lambda\epsilon$
"points". The router maximises *freshness minus energy cost*. Section 4 shows how to pick
$\lambda$ so that the budget is met exactly.

**(b) Relax the one-probe radio to an average.** Allow several probes in one minislot, as long as
the long-run average is at most one probe per minislot. This needs no separate price: a budget
of $E^\star \le \epsilon$ already forces fewer than one probe per minislot on average.

**Theorem 1 (Decomposition).** With (a) and (b), the problem **splits into one small problem per
item**. Each small problem starts afresh at every period boundary.

*Why:* after (a) and (b), item $c$'s score depends only on $c$'s producer, $c$'s requests and
$c$'s probes. Nothing links the items any more. Other items' requests don't help predict $c$'s
future requests, because arrivals are independent from slot to slot. So the best overall policy
is just the best policy for each item. At a period boundary the producer redraws its state, the
belief resets, the PIT is cleared and the copy expires, so each period starts from scratch.

### The small problem for one item

What the router knows about item $c$ at slot $t$:
- **$t$**: how far into the period we are, which sets the freshness left, $r_t = T - t$;
- **$m$**: how many probes have failed this period, which sets the belief;
- **$Q$**: how many requests are waiting in the PIT.

It has two choices: **wait**, or **probe**. The best achievable score from this point, $W_c(t,m,Q)$,
satisfies the **Bellman equation** (for a cached item, with $Q \ge 1$):

$$W_c(t,m,Q) = \max\Big\{ \underbrace{\mathbb E\,W_c(t{+}1, m, Q{+}A)}_{\text{wait}},\;
\underbrace{-\lambda\epsilon + p_m\big[Q\,r_t + \rho_c h_t\big] + (1-p_m)\,\mathbb E\,W_c(t{+}1, m{+}1, Q{+}A)}_{\text{probe}} \Big\}$$

Reading it term by term:
- **wait**: nothing happens now; next slot, $A$ new requests join the PIT.
- **probe**:
  - pay $\lambda\epsilon$;
  - with probability $p_m$ it succeeds: the $Q$ waiting requests get freshness $r_t$ each, and
    every later request this period becomes a hit, worth $\rho_c h_t$ on average, where
    $h_t = r_t(r_t-1)/2$ is the total freshness of one request per remaining slot;
  - with probability $1 - p_m$ it fails: one more failure, new requests join, and we continue.

This is a small table the computer fills backwards from the end of the period: about
$40 \times 40 \times 220$ entries per item, which takes a fraction of a second.

**Uncached items** have a second phase, "confirmed". Once a fetch succeeds, the producer is known
to be awake, so every later probe succeeds with probability $n_i$. Its value $U_c(t,Q)$ follows the
same kind of equation. The difference is that after a success, later requests must be fetched
again; they aren't hits.

---

## 3. What the best policy looks like

### Lemma 2: an earlier success is always better (cached item)

If the first success comes at slot $\tau$, the freshness delivered this period is

$$V_c(\tau) = \sum_u A_u\,\big(T - \max(u, \tau)\big), \qquad V_c(\tau) - V_c(\tau+1) = Q_\tau .$$

In words: requests that arrived before the success are served at the success, with freshness
$T - \tau$. Requests that arrive after it are hits when they arrive. **Delaying the success by one
slot costs exactly one unit of freshness per waiting request.** This holds for every possible
sequence of arrivals, not just on average.

**Example** ($T = 10$; 2 requests at $t=0$, 1 at $t=1$, 1 at $t=3$):
- success at $\tau = 1$: $2\times9 + 1\times9 + 1\times7 = 34$;
- success at $\tau = 2$: $2\times8 + 1\times8 + 1\times7 = 31$;
- the difference is $3 = Q_1$, the three requests waiting at slot 1.

### Theorem 3: the searching phase, cached items

**(i) Monotonicity.** The best score:
- **rises with $Q$**: more waiting requests can only help, since the same actions earn more;
- **falls with $m$**: more failures mean the producer is more likely asleep;
- **falls with $t$**: later in the period, everything served is less fresh.

*Why, in words:* for $Q$, follow the same plan with one extra request; it can only add value. For
$m$, any plan earns more if the producer is awake than if it is asleep, so lower belief means a
lower score. For $t$, take the best plan from $t+1$ and start it one slot earlier: every request
served gets one more unit of freshness.

**(ii) A simple test that guarantees probing is right:**

$$p_m \, Q \, r_t \;\ge\; \lambda\epsilon \quad\Longrightarrow\quad \text{probe now.}$$

The left side is the expected freshness the probe delivers to the requests **already waiting**,
ignoring future hits. If that alone pays for the probe, probing now beats any plan that waits.

*Why:* take any plan that waits now and probes later. Change it to probe now instead, and skip
its later probe. If the plan would have probed later anyway, the change gets the success
earlier for the same energy, and by Lemma 2 earlier is better. If the plan would never have
probed, the change adds one probe whose expected value is at least $p_m Q r_t$, which pays for
itself under the test.

*Example* ($d=0.6$, $n=0.8$, $T=10$, $\lambda\epsilon = 5$): at $t=0$ with 2 requests waiting,
$0.48 \times 2 \times 10 = 9.6 \ge 5$, so probe. After one failure at $t=1$ with 3 waiting,
$0.185 \times 3 \times 9 = 4.98$. That is just short of 5, so the test doesn't decide. Then the
full equation decides, and the future hits, $\rho_c h_t$, usually tip it towards probing.

**(iii) Rules that ignore the PIT count (PreFACE is one).** Suppose a rule decides only from:
- the slot $t$;
- the slot $s$ of the period's first request;
- its own probe outcomes;

and not from how many requests are waiting. Then the best such rule:
- probes in **consecutive** slots from the first request, never pausing;
- sends the probe at slot $t$ (after $m = t - s$ failures) **if and only if**

$$p_m \, v_c(s,t) \;\ge\; \lambda\epsilon, \qquad v_c(s,t) = \big(m_c + \rho_c(t-s)\big)\,r_t + \rho_c\,h_t .$$

Here $v_c(s,t)$ is the **expected** value of a success at $t$. The first slot brings $m_c$
requests on average (it had at least one), each later slot brings $\rho_c$, and the remaining
slots bring hits.

*Why it is a clean threshold:* both $p_m$ and $v_c$ only go down as the run continues. So the gain
of each extra probe, $p_m v_c - \lambda\epsilon$, starts positive (or not) and then only falls.
The best rule keeps probing while it is positive and stops at the first negative one.

### Remark 4: with random arrivals, waiting can pay

For a rule that **does** watch the PIT count, waiting a slot can be strictly better. Example: one
request is waiting and the belief is low, so a probe isn't worth it for one request. But if a burst
of requests arrives next slot, it will be. Waiting costs only one unit of freshness per waiting
request, and it lets the router **see** whether the burst comes. At the nominal setting this option
adds 0.11% in total to the cached items' score, and 2.7% for the item where it helps most. Small,
but it means "never pause" is true only for rules that ignore the count.

*(This corrects the previous note, which claimed "never pause" for every policy.)*

### Theorem 5: re-fetching uncached items is a threshold on $Q$

Once the producer is known to be awake, the best rule re-fetches when **at least $\hat Q_c(t)$
requests are waiting**, and waits to collect more otherwise.

*Why:* one more waiting request adds at most $r_t$ of future value, because it can only be served
once, and no earlier than now. Probing now adds $n_i r_t$ for it, and waiting adds at most
$n_i r_{t+1}$, which is less. So the advantage of probing grows by at least $n_i$ with every extra
request, and it can change sign only once: below $\hat Q_c(t)$ wait, at or above it probe.

This is **PIT batching**: for an uncached item, holding requests a little longer lets one fetch
serve more of them.

### Observation 6: the searching phase is a threshold too (computed, not proved)

For every item and every price we tried, the best searching-phase rule is:

> **probe if and only if $Q_t \ge Q^*_c(t, m)$**,

and for cached items the threshold $Q^*_c$ **never decreases** as time passes or as failures pile
up. There were no exceptions across 50 items and three prices. We could not prove it in general,
so the note states it as an observation.

**Example** (rank-5 item, $d = 0.79$, $n = 0.65$, $\lambda = 40$), showing the required number of
waiting requests:

| failures $m$ | early in the period → late in the period |
|---|---|
| 0 | 1 1 1 1 1 1 1 2 3 4 |
| 1 | 1 1 1 1 1 2 2 4 5 7 |
| 2 | 1 1 2 3 4 5 7 9 12 16 |
| 3 | 6 7 9 11 14 17 20 26 33 44 |

Read it like this: with no failures, one waiting request is enough until late in the period.
After three failures, the router wants 6 or more requests waiting before it tries again, and far
more near the end of the period.

---

## 4. Meeting the energy budget (Corollary 7)

$\lambda$ is a **dial**. Turn it up and probes look more expensive, so the router probes less.

**Corollary 7.**
1. Energy use $\mathcal E(\lambda)$ **never increases** as $\lambda$ increases.
2. There is a price $\lambda^\star$ at which the budget is met exactly. If energy jumps past
   $E^\star$ at $\lambda^\star$, the router alternates between the two rules on either side of
   the jump, from period to period, in the right proportion.
3. No policy within the budget does better (on the relaxed problem).

*Why energy falls (two lines):* let rule 1 be best at price $\lambda_1$ and rule 2 best at a higher
price $\lambda_2$. Each rule beats the other at its own price:

$$J_1 - \lambda_1\mathcal E_1 \ge J_2 - \lambda_1\mathcal E_2, \qquad J_2 - \lambda_2\mathcal E_2 \ge J_1 - \lambda_2\mathcal E_1 .$$

Adding them gives $(\lambda_2 - \lambda_1)(\mathcal E_1 - \mathcal E_2) \ge 0$, so the higher
price uses no more energy.

*Why nothing within the budget does better (Everett):* for any policy $\pi$ that stays within the
budget, subtracting $\lambda^\star(\mathcal E(\pi) - E^\star) \le 0$ can only raise its score:

$$J(\pi) \le J(\pi) - \lambda^\star\big(\mathcal E(\pi) - E^\star\big) \le J(\pi^\star) - 0 .$$

The middle expression is the priced score, which $\pi^\star$ maximises. $\pi^\star$ spends exactly
$E^\star$, so its penalty term is zero.

In practice $\lambda^\star$ is found by bisection, or tracked online by nudging $\lambda$ up when
the router overspends and down when it underspends.

---

## 5. How well does a rule perform?

### Proposition 8: exact numbers for any rule (forward recursion)

Track the **probabilities** of every situation the item can be in, one slot at a time:
- producer awake or asleep;
- phase: searching, served-and-cached, or confirmed;
- $m$, the failures so far;
- $Q$, the number waiting.

Each slot, three steps:
1. **Arrivals**: spread $Q$ according to the distribution of $A_t$.
2. **Decision**: where the rule probes, move probability $n_i$ (if awake) to "success" and the rest
   to $m + 1$.
3. **Success**: add $Q$ to *served* and $Q \cdot r_t$ to *freshness*; reset $Q$ to 0 and switch
   phase.

In the served-and-cached phase, each slot adds $\rho_c$ requests served as hits, worth
$\rho_c r_t$ in freshness. Summing over the period gives the **exact** expected served requests,
hits, freshness and probes per period. Dividing by the requests issued per period, $T\rho_c$, gives
SAT, HR and $J$; dividing probes by $T$ gives energy. This is exact, not an approximation, because
the situation is a Markov chain: arrivals don't depend on anything else, and probe outcomes depend
only on the producer.

*Bonus:* putting the served count into the tracked situation gives its whole **distribution**
(for example, the chance a period serves fewer than 5 requests), not just its average.

### Proposition 9: closed forms for rules that ignore the count (cached items)

For PreFACE-type rules there are explicit formulas. Let:
- $\pi_s = q_c(1 - q_c)^s$ be the chance that the first request comes at slot $s$, where
  $q_c = P(A_t \ge 1)$;
- $M_c(s)$ be how many probes the rule allows when the first request is at $s$;
- $\sigma_j = d_i n_i (1 - n_i)^j$ be the chance that the first success is the $(j+1)$-th probe.

Then, per period:

| Quantity | Formula | In words |
|---|---|---|
| success probability | $P_s(c) = d_i \sum_s \pi_s \big(1 - (1-n_i)^{M_c(s)}\big)$ | average over when the first request comes, of "awake and one of the allowed probes gets through" |
| probes | $X_c = \sum_s \pi_s \big[d_i \frac{1-(1-n_i)^{M_c(s)}}{n_i} + (1-d_i) M_c(s)\big]$ | if awake, probe until success (at most $M_c(s)$); if asleep, all $M_c(s)$ are spent |
| served | $d_i \sum_s \pi_s \big(1-(1-n_i)^{M_c(s)}\big)\big(m_c + \rho_c(T-1-s)\big)$ | a success serves every request from the first one to the period's end |
| hits | $\sum_s \pi_s \sum_{j < M_c(s)} \sigma_j\,\rho_c\,(T - 1 - s - j)$ | requests arriving after the success |
| freshness | $\sum_s \pi_s \sum_{j < M_c(s)} \sigma_j\,v_c(s, s+j)$ | expected value of a success at each possible time |

**How this differs from the old formula.** The old formula used one $M_c$ per item, computed as
if probing always started at the period start. Here a late first request leaves fewer slots and
lower freshness, so it gets **fewer probes**: $M_c(s)$ shrinks as $s$ grows. Averaging over $s$ is
what fixes the 9–21% overstatement.

### Proposition 10: a ceiling for any real rule

A rule that obeys the real one-probe radio is also allowed in the relaxed problem. So **no rule can
beat the relaxed optimum**:

$$J \;\le\; \frac{\lambda^\star E^\star T + \sum_c \mathbb E\,W_c(0,0,A_0)}{T\sum_c\rho_c}.$$

For PreFACE-type rules on cached items there is a sharper statement: under the real radio, success
probability, served requests, freshness and probes are each **at most** the relaxed values. Losing
a slot to another item only delays the next probe, and a delayed probe is admitted less often.

---

## 6. A toy example worked end to end

Here is the whole analysis on a problem small enough to check by hand: one cached item, a period of
four minislots. Every number below was also produced by `preface/arrivals_mdp.py`, and the two agree.

### The toy setting

| Quantity | Value |
|---|---|
| period | $T = 4$ minislots, $t = 0,1,2,3$ |
| freshness left $r_t = 4 - t$ | 4, 3, 2, 1 |
| future-hit freshness $h_t = r_t(r_t-1)/2$ | 6, 3, 1, 0 |
| arrivals | 2 consumers, each asks with probability ½: $A_t = 0, 1, 2$ with probability ¼, ½, ¼, so $\rho = 1$ |
| producer | awake w.p. $d = 0.6$, link $n = 0.8$ |
| success chance after $m$ failures, $p_m$ | 0.48, 0.185, 0.045, 0.009 |
| price of a probe | $\lambda\epsilon = 3$ |

A probe is worth sending if what it is expected to earn beats 3 points. Theorem 1 says we may solve
this item alone. We fill the table $W(t,m,Q)$ **backwards**, from the last slot to the first.

### Step 1: the last slot, $t = 3$

There is one unit of freshness left and no future slots, so a success earns $Q \times 1$. Even with
no failures, a probe needs $0.48\,Q \ge 3$, that is $Q \ge 7$ waiting requests. So in practice the
router never probes in the last slot, and $W(3, m, Q) = 0$.

### Step 2: slot $t = 2$

A success earns $Q \times 2$ for the waiting requests plus $\rho h_2 = 1$ for the hits in slot 3.
If the probe fails, slot 3 is worth nothing (step 1). So, with no failures yet:

$$\text{probe} = -3 + 0.48\,(2Q + 1), \qquad \text{wait} = 0 .$$

| waiting $Q$ | probe | wait | decision |
|---|---|---|---|
| 2 | −0.60 | 0 | wait |
| 3 | **+0.36** | 0 | probe |
| 4 | +1.32 | 0 | probe |

So at $t=2$ the router needs 3 waiting requests. After one failure, $0.185\,(2Q+1) \ge 3$ needs
$Q \ge 8$, so it gives up.

### Step 3: slot $t = 1$ (where waiting pays)

A success earns $3Q + \rho h_1 = 3Q + 3$. With no failures and **one** request waiting:

- **probe**: $-3 + 0.48 \times 6 + 0.52 \times 0 = -0.12$ (after a failure, nothing later pays,
  by step 2);
- **wait**: next slot the PIT holds $1 + A_2$ requests, that is 1, 2 or 3 with probability ¼, ½, ¼.
  Only 3 makes a probe worthwhile (+0.36, step 2). So wait is worth $\tfrac14 \times 0.36 = 0.09$.

**Waiting wins, 0.09 against −0.12.** This is Remark 4 in miniature: with one request the probe
doesn't pay, but if two more arrive (a ¼ chance) it will. The router waits to see.

With **two** requests waiting the answer flips: probe $= -3 + 0.48 \times 9 = 1.32$, against a
wait value of $\tfrac14 \cdot 0 + \tfrac12 \cdot 0.36 + \tfrac14 \cdot 1.32 = 0.51$. So probe.

After one failure, $-3 + 0.185\,(3Q+3) \ge 0$ needs $Q \ge 5$.

### Step 4: the first slot, $t = 0$

A success earns $4Q + \rho h_0 = 4Q + 6$. With one request waiting:

- **probe**: $-3 + 0.48 \times 10 = 1.80$;
- **wait**: $\tfrac14 W(1,0,1) + \tfrac12 W(1,0,2) + \tfrac14 W(1,0,3) = \tfrac14(0.09) + \tfrac12(1.32) + \tfrac14(2.76) = 1.37$.

So probe. Note the simple test of Theorem 3(ii) does **not** decide this case:
$p_0 Q r_0 = 0.48 \times 1 \times 4 = 1.92 < 3$. What tips it is the future hits, $\rho h_0 = 6$.
The test is sufficient, not necessary.

### The resulting policy: how many must be waiting

| | $t=0$ | $t=1$ | $t=2$ | $t=3$ |
|---|---|---|---|---|
| no failures ($m=0$) | 1 | 2 | 3 | never (≥ 7) |
| one failure ($m=1$) | — | 5 | never (≥ 8) | never |

Exactly the shape of Observation 6: the required count **rises** later in the period and after
each failure.

### Two sample periods

**Period A**, arrivals $(1, 0, 2, 1)$. At $t=0$ one request is waiting, so the router probes.
- *Success* (chance 0.48): the waiting request gets freshness 4, then the hits are $2 \times 2$
  at $t=2$ and $1 \times 1$ at $t=3$, for a total of $4 + 4 + 1 = 9$.
- *Failure*: at $t=1$ there is still one request, below the 5 needed after a failure; at $t=2$ the
  router has given up. The period delivers nothing.

Lemma 2 check: had the success come one slot later, at $\tau = 1$, the total would be
$1 \times 3 + 2 \times 2 + 1 \times 1 = 8$. That is $9 - 8 = 1 = Q_1$, one unit per waiting request.

**Period B**, arrivals $(0, 1, 2, 0)$. At $t=0$ nothing is waiting. At $t=1$ one request is
waiting, and the router **waits** (step 3). At $t=2$ there are 3, so it probes; a success delivers
$3 \times 2 = 6$. Had only 0 or 1 request arrived at $t=2$, the router would not have probed, and
the waiting requests would have been dropped at the period's end.

### Performance, by the forward recursion (Proposition 8)

| per period | value | per request issued (4 per period) |
|---|---|---|
| requests served | 1.74 | SAT = 0.435 |
| of which hits | 1.155 | HR = 0.289 |
| freshness delivered | 4.455 | $J$ = 1.114 |
| probes | 0.844 | energy 0.211 per minislot |

A direct simulation of the toy gives the same numbers within noise.

### And PreFACE? (Corollary 7 in miniature)

PreFACE credits $\rho\,r_t = r_t$ and ignores both the waiting count and the future hits. At price 3
it would never probe, since $0.48 \times 4 = 1.92 < 3$. So, as in practice, its price is tuned until
it spends the **same energy**, 0.844 probes per period:

| PreFACE price | rule | probes | freshness |
|---|---|---|---|
| 1.44 to 1.92 | probe only at $t=0$ | 0.750 | 4.08 |
| 0.96 to 1.44 | probe at $t=0$ and $t=1$ (no failures) | 0.938 | 4.71 |

Neither spends exactly 0.844, because energy **jumps** at price 1.44. Corollary 7 says to mix the
two rules half and half from period to period. That gives $0.844$ probes and freshness
$\tfrac12(4.08 + 4.71) = 4.395$, against the optimum's 4.455: **1.3% below**. The loss comes from
the count. PreFACE probes at $t=1$ even with a single request waiting, where the optimum waits, and
it never probes at $t=2$, even with 3 waiting, where the optimum does.

---

## 7. The numbers (nominal setting: 50 producers, 200 consumers, $\gamma = 0.05$, Zipf 0.8, $T_D = 40$, cache 10)

### Check: does the exact recursion match a direct simulation of the same model?

| item rank | cached | success prob. (exact / simulated) | served per period | probes per period |
|---|---|---|---|---|
| 1 | yes | 0.679 / 0.676 | 41.70 / 41.54 | 1.734 / 1.744 |
| 7 | yes | 0.601 / 0.601 | 7.816 / 7.806 | 1.529 / 1.533 |
| 13 | no | 0.257 / 0.257 | 1.522 / 1.525 | 0.652 / 0.653 |
| 46 | no | 0.1773 / 0.1773 | 0.5838 / 0.5835 | 0.2389 / 0.2392 |

They agree to within simulation noise. The formulas are right for the model.

### How close is PreFACE to the best possible? (same energy for all three, relaxed radio)

| $E^\star$ | optimal $J$ | one-step rule $J$ | PreFACE $J$ | PreFACE vs optimal |
|---|---|---|---|---|
| 0.1 | 3.36 | 3.36 | 3.23 | −4% |
| 0.2 | 4.73 | 4.72 | 4.68 | −1% |
| 0.4 | 6.36 | 6.34 | 5.80 | −9% |

- The **one-step rule** probes if $p_m \times$ (expected value of a success now) $\ge \lambda\epsilon$,
  using the actual waiting count and the future hits. It is within 0.3% of the optimum.
- **PreFACE** credits $\rho_c(R_D - t)$: the demand rate instead of the actual waiting count, and no
  future hits. That is where its 1–9% gap comes from.
- The optimal column is also the **ceiling** for any rule on the real radio (Proposition 10).

---

## 8. Proved, computed, and not claimed

| Status | Results |
|---|---|
| **Proved** | Theorem 1 (decomposition), Lemma 2 (earlier is better), Theorem 3 (monotonicity, the simple probing test, the threshold among rules that ignore the count), Theorem 5 (re-fetch threshold), Corollary 7 (budget), Propositions 8–10 (exact performance, closed forms, ceiling) |
| **Computed, not proved** | Observation 6: the searching-phase optimum is a threshold on $Q$ that rises over time and with failures |
| **Not claimed** | That any rule is optimal under the real one-probe radio. Proposition 10 gives the ceiling to measure against. |

## 9. Where the simulator differs from the model

A decision is needed on these before the analysis and the simulations can be compared directly.

| Topic | Model (M1–M7) | Simulator (Python engine and ndnSIM) |
|---|---|---|
| Freshness clock | counted from the producer's publication (period start) | counted from the request that opens an episode |
| Waiting requests | dropped at the period boundary | episode dropped $T_D$ slots after it opens |
| Cache | fixed set $\mathcal H$ (the 10 most requested items) | LRU, LU or CALU, so it changes over time |
| $R_D > T_D$ | not covered (copy would outlive the period) | used only in the caching suite |

---

## 10. Quick answers to likely questions

**"Why not just plug in the expected number of requests?"** Because what a success is worth
depends on how many requests are actually waiting, which depends on when the first one came and
how long probes kept failing. Plugging in averages too early is what made the old formula 9–21%
optimistic. Here the randomness is carried through the equations, and averages are taken only at
the end.

**"Is PreFACE optimal?"** No. Among rules that ignore the PIT count, the optimal one uses the
credit $v_c(s,t)$. PreFACE uses the simpler $\rho_c(R_D - t)$, and it lands 1–9% below the best
possible in the model.

**"Why does the old theorem still look similar?"** For rules that ignore the count, random
arrivals enter only through their averages (Theorem 3(iii)), so the shape "probe while
belief × success value ≥ price" survives. What changes is the success value, which now includes
the requests waiting and the future hits, and the fact that probing starts at a random slot.

**"Do we need new simulations?"** Not for the theory. The section on how accurately the analysis
predicts the simulations needs its numbers recomputed (a Python run, no new ndnSIM runs). And the
two clock and expiry differences in Section 9 need a decision: state them in the paper, or change
the simulator and re-run everything.

---

*Reproduce:* `preface/arrivals_mdp.py` (value functions, forward recursion, simulation)
and `analysis_random_arrivals/mdp_checks.py` (`mc`, `struct` and `agg` modes).
