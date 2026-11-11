# Text cut from PreFACE-short.tex for the 30-page TGCN review limit

Removed on the instruction to cut all trimmable material. Each block is reproduced
verbatim and can be pasted back where its lead-in sentence indicates.

## 1. When the link-aware exponent pays. (107 words)

```latex
\par \textbf{When the link-aware exponent pays.} Where the budget binds it
is inert, as Proposition~\ref{prop:truncation} predicts: over
$\cH=1$--$20$ at $B=5$ the largest CALU--LU gap is 0.005, in LU's favour
at seven of ten capacities. What distinguishes the settings where it pays
is the reuse horizon. Sweeping $R_D/T_D$ at $\cH=6$ and matched energy,
the gain is indistinguishable from nothing at $R_D=T_D$, first clears five
standard errors at $R_D/T_D=3$ and holds above it from 5 upward, so
$\alpha=1$ earns its parameter for $R_D\gtrsim3T_D$ and $\alpha=0$ is the
default elsewhere. The freshness cost grows with the same ratio, which is
the other half of the trade.

```

## 2. Pricing coverage. (184 words)

```latex
\par \textbf{Pricing coverage.} A hard probe floor is unpriced, and the
baseline under the same floor overshoots its energy target by 15.6\%,
which makes the comparison uninterpretable. Coverage is therefore priced
into the index. A producer whose duty-cycle estimate rests on few observed
periods carries an information bonus $w\lambda\ep/(1+R_i)$. A
never-observed producer is admitted at exactly zero net gain, and takes a
slot only when nothing better wants one. At full weight this closes the
satisfaction deficit to parity, \prefaceNlearnFloorRel\% at
\prefaceNlearnFloorSigma{} errors, and resolves the hit-rate lead at
\prefaceNlearnFloorHRRel\%. It pays for that in delivered freshness:
satisfaction is at parity, so essentially all of the movement in $J$ sits
in freshness per served request, \prefaceNlearnFloorJRel\% behind. What
survives self-configuration is therefore an energy claim rather than a
service one. The coverage term does not cause this deficit. At the online
price $J$ already sits at \prefaceNlearnDualJRel\%. The deficit is a
property of estimating the parameters online, and of this regime rather
than of the mechanism. Where $\rho_c$ is supplied, the same index leads on
$J$ by \prefaceNpopNomLuJRel\% in all \prefaceNpopNomLuJAhead{}
populations.

```

## 3. The wake schedule. (132 words)

```latex
\par \textbf{The wake schedule.} Assumption~\ref{as:duty} draws the on
or off state once per period and holds it. A scheduled deployment violates
this. The producer is therefore given a wake \emph{window} inside every
period instead, either at a fixed position or at a position redrawn
uniformly each period, with long-run availability held at $d_i$ in all
three cases. The advantage survives all three. On $\SAT$ it reads
$+$\prefaceNwakeBernSATRel\% at \prefaceNwakeBernSATSigma{} combined
standard errors under the Bernoulli schedule,
$+$\prefaceNwakeDetSATRel\% at \prefaceNwakeDetSATSigma{} under the
deterministic one, and $+$\prefaceNwakeJitSATRel\% at
\prefaceNwakeJitSATSigma{} under jitter. The misspecification runs in the
direction that suits a concentrating rule: under a windowed schedule every
period contains a wake instant, so a producer probed repeatedly within one
is eventually caught, whereas~\eqref{eq:belief} assumes a period can be
wholly unavailable and abandons too early.

```

## 4. A correlated link. (154 words)

```latex
\par \textbf{A correlated link.} Assumption~\ref{as:link} makes each
probe an independent trial, which bursty loss denies. Replacing the
per-probe Bernoulli draw with a Gilbert chain of the same stationary
delivery probability and lag-1 autocorrelation $\zeta$ holds long-run loss
fixed and changes only its clustering. The advantage survives and narrows
monotonically, from $+$\prefaceNburstIidSATRel\% on $\SAT$ at $\zeta=0$
to $+$\prefaceNburstModSATRel\% at $\zeta=0.5$ and
$+$\prefaceNburstStrongSATRel\% at $\zeta=0.8$, resolved throughout. The
direction is the one the mechanism predicts and the opposite of the wake
result: a producer awake behind a bad channel returns the same failure run
as one asleep, so~\eqref{eq:belief} withdraws probes from exactly the
items the demand weight concentrated them on. That the advantage is still
resolved at $\zeta=0.8$, where the mean bad run exceeds half the
persistence budget, is the substantive finding. Both studies use oracle
parameters, so what is tested is the policy under a misspecified belief
and not the estimators.

```

## 5. An outcome-dependent probe cost. (119 words)

```latex
\par \textbf{An outcome-dependent probe cost.} The evaluation above
charges the parity cost $e^{\mathrm N}=e^{\mathrm R}$. Because the policy
persists through failure runs, a premium on unanswered probes falls on it
disproportionately. Running~\eqref{eq:thresholdpremium} at matched
realized energy, the advantage nonetheless \emph{grows}, the $\SAT$ gap
running from $+15.8\%$ at parity to $+32.4\%$ at
$e^{\mathrm N}/e^{\mathrm R}=4$, with both operating-region crossings
moving outward: a premium buys fewer probes and so acts as a tighter
budget, which is where demand weighting helps most. Pricing the premium
inside the rule costs 0.2--0.8\% of $\SAT$, inside the between-population
interval, and we keep it because a rule that does not price what it spends
is not the rule the model describes.

```


## 6. Section VI-E, Robustness to a Misspecified Model (whole subsection)

Restored once, then parked again: with it the review-format build is 31 pages, one over
the TGCN limit. It is intact in PreFACE.tex. Paste it back before \subsection{Operating
Region} if a page can be found elsewhere.

```latex
\subsection{Robustness to a Misspecified Model}\label{sec:res-robust}
Two assumptions are stated as scope conditions rather than as facts about
deployments, and each is evaluated. Both arms are recalibrated to the
common energy target at every setting.

\par \textbf{The wake schedule.} Assumption~\ref{as:duty} draws the on or
off state once per period and holds it, which a scheduled deployment
violates. Giving the producer a wake \emph{window} instead, fixed or
redrawn each period, at the same long-run availability, leaves the
advantage intact: on $\SAT$ it reads $+$\prefaceNwakeBernSATRel\% at
\prefaceNwakeBernSATSigma{} combined standard errors under the Bernoulli
schedule, $+$\prefaceNwakeDetSATRel\% at \prefaceNwakeDetSATSigma{} under
the deterministic one and $+$\prefaceNwakeJitSATRel\% at
\prefaceNwakeJitSATSigma{} under jitter. The error favours a concentrating
rule: every windowed period contains a wake instant, so persistent probing
is eventually rewarded, while~\eqref{eq:belief} assumes a period can be
wholly lost and abandons too early.

\par \textbf{A correlated link.} Assumption~\ref{as:link} makes each probe
an independent trial, which bursty loss denies. A Gilbert chain of the
same stationary delivery probability and lag-1 autocorrelation $\zeta$
holds long-run loss fixed and changes only its clustering. The advantage
survives but narrows monotonically, from
$+$\prefaceNburstIidSATRel\% on $\SAT$ at $\zeta=0$ to
$+$\prefaceNburstModSATRel\% at $\zeta=0.5$ and
$+$\prefaceNburstStrongSATRel\% at $\zeta=0.8$, resolved throughout. Here
the error cuts the other way: a producer awake behind a bad channel looks
exactly like one asleep, so~\eqref{eq:belief} withdraws probes from the
items the demand weight had concentrated them on. That it still resolves
at $\zeta=0.8$, where the mean bad run exceeds half the persistence
budget, is the finding. Both use oracle parameters, so what is tested is
the belief, not the estimators.
```

## 7. Distance from the exact (Whittle) index. (145 words)

Cut when Propositions V.2–V.3 (stopping index, per-period optimality) were added: the new
result states exactly where the threshold is optimal, which this paragraph approximated
numerically. It also carried the manuscript's one unbacked figure (81.7%). It sat after the
"Two properties bound what is claimed" paragraph in Section IV-A.

```latex
\par The distance from the exact index can be measured rather than
assumed. The per-item subproblem is small enough to solve exactly, with
state $(m,t)$, the belief of~\eqref{eq:belief} applied $m$ times and
success absorbing, so the Whittle index is computable here. Over 21
parameter combinations and a 1201-point subsidy grid the passive sets are
nested increasing in the subsidy without a violation, so the family is
indexable at these parameters; this is a numerical result at the evaluated
ranges and not a proof. Against that index, \eqref{eq:index} sits a median
factor of 21.2 high in magnitude. The comparison that matters for a
scheduler is of decisions rather than magnitudes, and there the two rules
choose the same action in 81.7\% of states, with every disagreement of the
same sign: the deployed rule probes where the exact index would pass, and
never the reverse.
```

## 8. What the crossing establishes. (176 words)

Cut to fit Propositions V.2–V.3 and their validation into the 30-page limit. It sat in
Section VI-B, after the "Five axes" paragraph, which already states that the sweeps are fixed-price and gives the energy gap.

```latex
\par \textbf{What the crossing establishes.} The price is fixed along this
axis, and PreFACE's realized energy falls with the catalogue while FRESH's
rises, from \prefaceNprodEnergyGapTen\% more per slot at $|\Prod|=10$ to
\prefaceNprodEnergyGapHundred\% less at $100$. The satisfaction crossing
sits where that gap changes sign, so the two effects cannot be separated
here, and the paired populations of Table~\ref{tab:worlds}, which put the
$|\Prod|=100$ deficit at \prefaceNpopNHundredSATSigma{} standard errors,
hold the price fixed too. The mechanism does give a reason to expect a
scale term, since a fixed allowance concentrated on a fixed-size head
leaves a tail whose demand grows with the catalogue; separating it from
the energy would need the price recalibrated at each size, which we have
not done, so we report the boundary as a property of this operating point
rather than a scale law. Repeating at the fixed ratio $\cH=0.2|\Prod|$
rules out one alternative: the nominal lead rises to
\prefaceNprodSATFixedRatioNom\% and the crossing moves to
$|\Prod|\approx\prefaceNprodCrossSATFixedRatio$, so the shrinking store
explains part of the fall but not all.
```

## 9. Closed-form price for a homogeneous population. (≈65 words)

Kept in PreFACE.tex only; the short version states that the price is the root of one
monotone equation tracked by the dual update. It sat after Proposition V.3.

```latex
\par $\lambda^\star$ solves one monotone equation, which~\eqref{eq:dual}
tracks; for a homogeneous population requested every period, with
$k=\Estar T_D/(N\ep)$ probes per item, $A=1-d$, $B=d/n$ and
$I=\ln\frac{1}{1-n}$, it is explicit:
$M_k=\frac{k-B}{A}+\frac1I W_0\big(\frac{IB}{A}e^{-I(k-B)/A}\big)$ and
$\lambda^\star\ep=\rho n(R_D-M_k)\bel[M_k]$.

```

## 10. Learning section, why the price must be set online. (≈60 words)

Cut 2026-10-24 for the 30-page review build after the timeline figure (Fig. 2) was added. It closed the paragraph after Table~\ref{tab:learning}. Its controller figure (1.999 against 2.000) is from the five-probes-per-slot campaign and must be regenerated before any reinstatement.

```latex
Calibrating the price
offline is not possible here. Once the parameters are estimated, energy is
no longer monotone in $\lambda$. The price decides which producers are
probed, probing decides estimator quality, and estimator quality feeds
back into the threshold. A self-configuring policy therefore needs the
online controller of~\eqref{eq:dual}, which holds 1.999 against a target
of 2.000 over 20 populations.
```

## 11. Conclusion, the limits paragraph. (≈90 words)

Cut 2026-10-24 for the 30-page review build after the timeline figure (Fig. 2) was added. Third paragraph of the Conclusion; Section~\ref{sec:limits} states the same boundaries.

```latex
\par The limits are equally definite. Below
$C\gamma\approx\prefaceNgammaCrossLoad$ demand weighting has nothing to
allocate, and beyond roughly \prefaceNpopCrossSAT{} producers the
abandoned tail carries more demand than the head won. A persistence-only
NFD strategy leads on satisfaction at every budget it reaches, though not
on hit rate or the objective. Tail content pays for the gains, and
flooring the weight recovers most of that for a few percent of aggregate
service; with parameters estimated online the advantage rests on energy
avoided rather than service delivered.
```

## 12. Conclusion, future work on the energy model. (≈35 words)

Cut 2026-10-24 for the 30-page review build after the timeline figure (Fig. 2) was added. End of the Conclusion's future-work sentence.

```latex
conditions of Remark~\ref{rem:timescales}, and relax the medium-agnostic
energy model of Remark~\ref{rem:energyscope}, which prices the radio's
power states rather than the frame exchanges a particular link layer
performs.
```

## 13. Conclusion, opening paragraph. (≈70 words)

Cut 2026-10-24 for the 30-page review build after the timeline figure (Fig. 2) was added. First paragraph of the Conclusion; it restated the Introduction's framing. The Conclusion now opens on the mechanism paragraph, whose first word was adjusted from \par.

```latex
Granting the edge router what NDN routing already gives it, knowledge of
which producer holds which item, changes the structure of last-mile
retrieval: it becomes single-armed optimal stopping, popularity becomes
admissible in the forwarding decision, and caching by identity becomes
possible. PreFACE exploits all three, pricing probe admission against one
shadow price on energy and coupling retention to it through the same
budget.

\par The mechanism
```

## 14. Operating region, the coverage weight. (≈45 words)

Cut 2026-10-24 for the 30-page review build after the timeline figure (Fig. 2) was added. End of the ``Two costs are permanent'' paragraph of Section~\ref{sec:limits}.

```latex
The second is the
objective under self-configuration, whose remedy, the coverage weight $w$,
is weaker: $J$ is non-monotone in $w$ and no setting makes it
non-negative, so the choice is between its endpoints.
```

## 15. Surrogate caveat after the premium threshold. (≈50 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section IV-A, end of the paragraph with Eq. (thresholdpremium); the new paragraph after Theorem (Decomposition) now carries the surrogate caveat.

```latex
\par Two properties bound what is claimed. Substituting the
```

## 16. Surrogate caveat, second half. (≈50 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Same paragraph.

```latex
so pricing the outcome changes the bar but not the form of the rule. And
$\Delta(c,t)$ credits a probe with the demand rate behind $c$ alone,
omitting the batch a success serves and the continuation value of the cache
entry it creates. Within that surrogate the rule is not myopic but exact:
it solves the per-period energy-constrained problem
(Proposition~\ref{prop:waterfill}). For~\eqref{eq:num} itself we claim a
priced $O(1)$ threshold rule, not an optimality result.
```

## 17. Danskin argument for the dual update. (≈45 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section III-D, after Eq. (dual); replaced by one clause.

```latex
lowers it. For a policy that maximizes the Lagrangian exactly, the signed
slack is a subgradient of a convex piecewise-linear dual by Danskin's
theorem, and the iterates converge to $\lambda^\star$. The index deployed
here is the myopic surrogate of~\eqref{eq:index} rather than that
maximizer, so the guarantee does not transfer, and the controller's
behaviour is reported empirically in Section~\ref{sec:res-learning}.
```

## 18. Related work, adjacent areas. (≈45 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. End of Section II.

```latex
\par \textbf{Adjacent areas.} Energy-aware link-layer
design~\cite{studyofWSNmac,nbiot} and wireless-NDN route
learning~\cite{NLB,NDNwireless} are both extensive but neither
is content-aware; Lei \emph{et al.}~\cite{lei_popcost} balance popularity
against transmission cost, but govern where to cache, not whether to keep
probing.
```

## 19. Remark: interface selection is degenerate. (≈90 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section IV-A, after Remark (Reductions). Section II's reference to it now cites Assumption~\ref{as:reach} directly.

```latex
\begin{remark}[Interface selection is degenerate]\label{prop:degenerate}
Under Assumption~\ref{as:reach} the FIB determines the single producer
$i(c)$ that can answer $c$, so in any decision process whose action is a
pair (next hop, probe or stop) the next-hop component has a singleton
feasible set at every state. Every policy over that action space, learned
or fixed, therefore induces the same next-hop map, and two policies can
differ only on the binary probe/stop decision. This is what makes a
learned interface ranking inert in this setting.
\end{remark}
```

## 20. Freshness per served request. (≈35 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section V, end of the paragraph with Eq. (failures).

```latex
Per \emph{served} request it does fall, from
\prefaceNstopSysFreshLo{} to \prefaceNstopSysFreshHi{} over
$\lambda\in[\prefaceNstopSysLamLo,\prefaceNstopSysLamHi]$
(Fig.~\ref{fig:curves}), as older cached copies serve more.
```

## 21. Accuracy paragraph, framing and sizing advice. (≈60 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section V, paragraph ``Accuracy against simulation''.

```latex
\par \textbf{Accuracy against simulation.} The closed forms are a
structural account rather than a predictive one, and their error is
measured rather than asserted. Across
```

## 22. Accuracy paragraph, sizing advice. (≈45 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Same paragraph.

```latex
the quasi-static $\Hot$ of the derivation no longer holds. Used as a
sizing instrument, therefore, the closed form is reliable on $\SAT$ and
$J$, at $\cH\ge5$, and with roughly a fifth held in margin; outside that
window the sweeps rather than the closed form are the provisioning
instrument.
```

## 23. Setup, the per-slot cap B. (≈70 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation, Theorem (Decomposition) and its proof were added. Section VI-A. Obsolete under one transmission per minislot; replaced by the energy-target axis.

```latex
Five axes are swept ($B$, $\gamma$, $|\Prod|$, $s$, $\cH$), each holding
the rest nominal. Two energy quantities should not be confused: $B$ is a per-slot cap the
simulator enforces, while $\lambda$ is bisected to a target realized
energy $\Estar$. At the nominal point the price leaves realized energy
near two probes per slot, well inside $B=5$, so the price binds and not
the cap; the $B$ axis is swept to reach the regime where the cap binds
too. PreFACE
```

## 24. Algorithm paragraph, full version. (≈125 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Section IV-C, ``The algorithm''. Its per-minislot steps are now the decision model of Section III-D and the index policy after Theorem (Decomposition); a shorter version replaces it.

```latex
\par \textbf{The algorithm.} Each slot the router admits arrivals, serves
what is resident and unexpired, and aggregates onto in-flight fetches per
PIT semantics. It then takes the pending items whose belief
satisfies~\eqref{eq:threshold} and spends the minislot's one transmission
(Assumption~\ref{as:radio}) on the one of largest
$\rho_c\bel n_{i(c)}(R_D-t)$, charging $\ep$; the others wait for a later
minislot, their belief unchanged and their residual decaying. A success serves
every request pending on that item and is offered to the Content Store,
which admits it if~\eqref{eq:lu} exceeds the resident minimum; a failure
updates the belief by~\eqref{eq:belief}. Per-slot time is
$O(|\mathcal{U}|+\log\cH)$ for a pending set $\mathcal{U}$ and a
heap-ordered store, independent of the catalogue size, and router state is
$O(N)$ counters.
```

## 25. How the assumptions divide the statistics. (≈70 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Section III-B, after Assumption (Lossy link); a shorter version replaces it.

```latex
\par These assumptions divide the statistics between the two layers.
Forwarding acts before any successful contact and is governed by $d_in_i$;
retention acts after one, when availability is known, and is governed by
$n_i$ alone. Independence in Assumption~\ref{as:link} is a scope choice:
where many producers share one medium, $n_i$ becomes endogenous in the
policy's own transmission rate, and a contended medium is left to future
work.
```

## 26. Prior caching schemes take alpha = 0. (≈40 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Section IV-B, after Proposition (truncation).

```latex
Existing transient-content
schemes~\cite{amadeo_cfpc,meddeb2018,vural2017} take $\alpha=0$ and
justify it by a uniform fetch cost, which Assumption~\ref{as:link} denies
here. On paper $\alpha=1$ is the better-motivated choice.
```

## 27. Why m_c is retained. (≈35 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Section V, ``Two consequences follow''.

```latex
Retaining $m_c$
matters: at the head $m_c=1.95$ against $1.034$ at the tail, so
$m_c\equiv1$ understates the head batch by 95\%, and demand weighting
concentrates precisely there.
```

## 28. Footnote on the long-horizon learning figures. (≈40 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Section VI-D, first paragraph of ``Learning the Parameters Online''.

```latex
horizon.\footnote{These long-horizon figures are the slotted reference
implementation's; the packet-level campaign of
Table~\ref{tab:learning} runs the 20\,000-slot horizon used elsewhere in
this paper.} The margin
```

## 29. Why exploration helps FRESH more. (≈20 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. End of the same paragraph.

```latex
A demand-agnostic rule has more
coverage to repair; a rule that concentrates deliberately has less.
```

## 30. Operating-region caveat. (≈30 words)

Cut 2026-10-24 to keep the review build at 30 pages after the CMDP formulation and Theorem (Decomposition) were added. Opening of Section VI-F.

```latex
The boundaries collect into one envelope, with the caveat that the axes
they come from are swept at a fixed price, so each locates this operating
point rather than a law. Deploy
```

## 31. Derivative step of the stopping index. (≈25 words)

Cut 2026-10-26 when the formal results were reduced to one theorem and two propositions: the stopping index became inline text, and its appendix proof was removed.
The log-odds derivation is kept inline; only the claim about when the index falls with n_i and its derivative step are cut.

```latex
The real-valued index falls with $n_i$ iff it
exceeds $(1-n_i)/\big(n_i(1-\theta_c)\big)$.
```

```latex
With
$k=\theta_cn_i$, fixed in $n_i$, $f=N/D$ for $N=\ell(d_i)+\ln\frac{n-k}{k}$, $D=\ln\frac{1}{1-n}$,
$N'=\frac{1}{n-k}$, $D'=\frac{1}{1-n}$, so $f'<0$ iff
$f>\frac{1-n}{n-k}=\frac{1-n}{n(1-\theta_c)}$. \qed
```

## 32. Proof of the truncation result. (≈60 words)

Cut 2026-10-26: the proposition became a paragraph with the inequality kept as an equation, and its proof is what the paragraph already says.

```latex
\textit{Proof}: only contents in $\mathcal{A}(\lambda)$ are ever fetched
and only fetched contents can occupy a slot, which gives
$\Hot\subseteq\mathcal{A}(\lambda)$. Admission by~\eqref{eq:threshold}
at $m=1$ and $t=0$ requires $\rho_c d_i n_{i(c)} R_D\ge\lambda\ep$,
which rearranges to the stated bound on $n_{i(c)}$. That bound is
increasing in $\lambda$ and proportional to $1/R_D$, so the support of
$n_{i(c)}$ on $\Hot$ is truncated from below at a point that rises with
$\lambda$ and falls with $R_D$. \qed
```

## 33. The stopping index, whole paragraph (short draft). (≈120 words)

Cut 2026-10-27, as agreed: Eq. 19 is a corollary of Theorem IV.1(iii) (it solves the threshold for $m$), not a correctness step. The short draft now names the count "the allowance the threshold admits at full residual" in its stopping-validation paragraph. The long draft keeps the formula in one sentence.

```latex
\par \textbf{Per minislot: the stopping index.} The belief's log-odds
decay linearly, which makes the stopping point explicit. Let
$\theta_c=\lambda\ep/(\rho_c n_i R_D)$ be the bar of~\eqref{eq:threshold}
at a period's first probe. Each silence lowers the log-odds
$\ell(\bel)=\ln\frac{\bel}{1-\bel}$ by $\ln\frac{1}{1-n_i}$, so with the
residual held at $R_D$, \eqref{eq:threshold} admits
\begin{equation}\label{eq:mstar}
M_c^{0}=\left\lfloor\frac{\ln\frac{d_i}{1-d_i}+\ln\frac{1-\theta_c}{\theta_c}}
{\ln\frac{1}{1-n_i}}\right\rfloor+1
\end{equation}
probes per period, capped at $T_D$ and zero if $\theta_c\ge1$; the decay of
$R_D-t$\newproof{, and minislots lost to items of larger index,} can only
lower it. The numerator is a log-odds budget, prior plus price; the
denominator is the evidence of sleep in one silence. So away from
abandonment a better link earns \emph{fewer} probes, its silence being
the stronger evidence.
```

## 34. Interpretation of the stopping index (long draft). (≈50 words)

Cut 2026-10-27 from the long draft, as agreed: the log-odds reading and the "better link earns fewer probes" claim. The formula itself stays.

```latex
only lower it. The numerator is a log-odds budget, prior plus price; the
denominator is the evidence of sleep in one silence. So away from
abandonment a better link earns \emph{fewer} probes, its silence being
the stronger evidence: differentiating, the real-valued index falls with
$n_i$ iff it exceeds $(1-n_i)/\big(n_i(1-\theta_c)\big)$.
```

## 35. Eq. 20 in the statement of Proposition V.2 (both drafts). (≈60 words)

Moved 2026-10-27, not deleted: the marginal-ratio equation is proof machinery, so it now opens the appendix proof of Proposition V.2. The statement keeps only existence of $\lambda^\star$ and optimality within the budget. The former statement:

```latex
\begin{proposition}[Meeting the budget]\label{prop:waterfill}
\newproof{With $t=m$ as above,} the marginal freshness per marginal probe is
\begin{equation}\label{eq:ratio}
\frac{G_c(M{+}1)-G_c(M)}{\mathbb{E}[X_c](M{+}1)-\mathbb{E}[X_c](M)}
=\rho_c\,n_i\,(R_D-M)\,\bel[M],
\end{equation}
strictly decreasing in $M$. Hence~\eqref{eq:threshold} maximizes
$G_c-\lambda\ep\mathbb{E}[X_c]$, and over randomized allowances
$\max\sum_cG_c(M_c)$ s.t.\ \newproof{$\sum_c\mathbb{E}[X_c](M_c)\le T_D\min(\Estar/\ep,1)$,
the energy target and the radio's $T_D$ minislots per period,}
is solved by water-filling on~\eqref{eq:ratio}: it is~\eqref{eq:threshold}
at the price $\lambda^\star$ where the budget binds, the root of one
monotone equation that~\eqref{eq:dual} tracks, with at most one item
randomized. \newproof{At $\lambda^\star$ the rule spends the budget
exactly, and no allocation within the budget delivers more.}
\end{proposition}
```

## 36. The fixed-batch analysis, replaced by the random-arrival analysis (both drafts, 28 October 2026)

Replaced, not trimmed: Sections IV–V and VIII and the appendix were rebuilt on random
arrivals (Theorem with the PIT count in the state, Corollary with the ceiling, Proposition with
the first request at a random minislot). Removed as no longer needed: Proposition V.2
(water-filling), the homogeneous Lambert-W price, F(M) and the fixed-batch b_c accounting.
Each block is the original, verbatim.

### Long draft: the old Theorem IV.1 block, its reading, and the indexability paragraph

```latex
\begin{proofchange}
\textbf{Two simplifications.} Items are coupled twice: by the average
budget~\eqref{eq:budget}, and by Assumption~\ref{as:radio}, at most one
probe in every minislot. Following Whittle~\cite{whittle_restless}, we
relax the second to its time average, at most one probe per minislot in
the long run. That average needs no price of its own: a policy within
the budget probes at most $\Estar/\ep$ times per minislot on average,
and $\Estar\le\ep$ in every setting we evaluate, so the energy price
$\lambda$ carries both limits. To separate the items the reward must
separate too: a success on $c$ at minislot $t$ of its period is credited
$w_c(t)$, which depends on $c$ alone and never increases with $t$; the
rule of Section~\ref{sec:forwarding} uses $w_c(t)=\rho_c(R_D-t)$. The
resident set $\Hot$ is held fixed.

\begin{theorem}[Optimal probing rule]\label{thm:decomp}
With energy priced at $\lambda$, the radio limit relaxed to its average,
rewards $w_c$, and $\Hot$ fixed:
(i)~the problem separates into one probe-or-stop problem per item, with
state $(m,t)$ and cost $\lambda\ep$ per probe;
(ii)~in that problem, probing at $(m,t)$ with $t<T_D$ is optimal if and
only if $\bel n_{i(c)}w_c(t)\ge\lambda\ep$, that is, when the probe's
expected reward covers its price.
\end{theorem}
\textit{Proof}: See Appendix~\ref{proof:decomp}. \qed

\par What is exact and what is not is then explicit. The threshold is the
optimal policy of the doubly relaxed problem. The router must still honour
the hard constraint, so when several items pass the threshold in one
minislot it probes the one of largest $\rho_c\bel n_{i(c)}(R_D-t)$ and
defers the rest. That is an index policy in Whittle's sense: its
optimality for the unrelaxed problem is not claimed, and
Proposition~\ref{lem:realized} accounts for the minislots it defers. The reward
$w_c$ is the second approximation, a surrogate for the marginal value of a
fetch in~\eqref{eq:objective}, discussed with the rule itself.
\end{proofchange}

\par \textbf{What we claim from it, stated at the outset.} The
relaxation~\eqref{eq:lagrangian} loses nothing at a price that meets
the budget \newproof{(Proposition~\ref{prop:waterfill})}, and
Theorem~\ref{thm:decomp} solves the relaxed per-item problem exactly. The rule we deploy is not that exact solution. The index~\eqref{eq:index}
is a myopic surrogate: it drops both the batch a success serves and the
continuation value of the cache entry it creates
(Remark~\ref{rem:myopic}). Within that surrogate the rule is exact: it
solves the per-period energy-constrained problem
(Proposition~\ref{prop:waterfill}). For the full problem we therefore
claim a priced threshold rule with a measured distance from the optimum,
not an optimality result, and we measure that distance rather than bound it.

\par The per-item subproblem is small enough to solve exactly --- state
$(m,\tau)$, belief~\eqref{eq:belief} applied $m$ times, success
absorbing --- so the comparison is available. Over 21 parameter
combinations and a 1201-point subsidy grid the passive sets are nested
increasing in the subsidy without a violation, so the family is indexable
at these parameters and the Whittle index is well defined here; this is a
numerical result at the evaluated ranges, not a proof.
```

### Long draft: the index and threshold paragraph (old wording)

```latex
Consider a pending item $c$ at its known producer $i=i(c)$, at belief
$\bel$ and slot $t$. A probe succeeds with probability $\bel n_i$ by
Assumptions~\ref{as:duty} and~\ref{as:link}. \newproof{The rule credits a success with $w_c(t)=\rho_c(R_D-t)$: the residual
freshness one request receives, weighted by the demand rate behind $c$,
which is also the expected number of requests for $c$ that arrive while
the fetched copy remains servable.} At priced
energy $\lambda\ep$ its marginal Lagrangian gain is
\begin{equation}\label{eq:index}
\Delta(c,t)=\rho_c\,\bel\,n_i\,(R_D-t)-\lambda\ep .
\end{equation}

\par \textbf{The threshold.} Theorem~\ref{thm:decomp}(ii) with this reward probes exactly when
$\Delta(c,t)\ge0$, that is,
\begin{equation}\label{eq:threshold}
\bel \;\ge\; \frac{\lambda\,\ep}{\rho_c\,n_i\,(R_D-t)} ,
\end{equation}
and at $t=T_D$ the producer redraws its state and the episode is
abandoned. \newproof{The \emph{probe allowance} $M_c$ is the number of
probes~\eqref{eq:threshold} admits for $c$ within one duty-cycle period.
Because the belief and the spent-probe count persist across requests for
$c$ within a period, $M_c$ is a property of the period and not of an
individual request. Any reward of the same shape gives a threshold of the
same form; crediting the freshness of every request the copy can serve,
$w_c(t)=\rho_c(R_D-t)(R_D-t+1)/2$, would only steepen it in $t$.}
```

### Long draft: the surrogate paragraph and Remark (myopic), old wording

```latex
$\Delta(c,t)$ is the exact one-step gain of a surrogate in which a probe
is credited with the demand rate behind $c$ and with nothing else, and
Theorem~\ref{thm:decomp} is the optimal stopping rule for that
surrogate, not for~\eqref{eq:num}. The surrogate omits two rewards a
probe earns, both quantified in Remark~\ref{rem:myopic}, so the price it
recovers lies below the true marginal value of energy. \newproof{We claim
optimality for the doubly relaxed surrogate problem
(Theorem~\ref{thm:decomp}), not for~\eqref{eq:num}.} What the derivation buys is a rule
optimal for a stated surrogate, computable in $O(1)$, and better than the
demand-agnostic alternative at equal cost.

\begin{remark}[The index is myopic and the price is conservative]\label{rem:myopic}
Two rewards that a probe actually earns are absent
from~\eqref{eq:index}. Writing $\rho_c$ for the demand behind item $c$ credits a
probe with one slot's arrivals instead of the batch it will serve, and
no continuation value is assigned to the cache entry a success creates.
Both omissions undervalue a probe, so the price that clears the budget
sits below the true marginal value of energy, and the rule admits fewer
probes than the unrelaxed problem would.
\end{remark}
```

### Long draft: old Proposition V.1, the stopping index, Proposition V.2 (water-filling), the homogeneous price, freshness per fetch F(M), and the forwarder check

```latex
\par The belief chain~\eqref{eq:belief} determines when to stop, but
realized outcomes must be evaluated under the true fixed hidden state of
Assumption~\ref{as:duty}. The allowance $M_c$ is exhausted once per
duty-cycle period and not once per request, since the belief and the
spent-probe count persist across requests for $c$ within a period and
reset only when the state is redrawn. Write
\begin{equation}\label{eq:batches}
b_c=\frac{\rho_c T_D}{m_c}
\end{equation}
for the expected number of aggregation groups for $c$ in one period: its
$\rho_c T_D$ requests arrive in slots carrying $m_c$ of them on average
by~\eqref{eq:rho}, so $b_c$ counts the occasions on which the router must
have the item in hand.

\begin{proposition}[Per-period service and cost]\label{lem:realized}\label{prop:hitrate}
(a)~Over one duty-cycle period, \newproof{provided the $M_c$ admitted
probes are issued before it ends,}
\begin{align}
P_s(c) &= d_i\big(1-(1-n_i)^{M_c}\big), \label{eq:ps}\\
\mathbb{E}[X_c] &= d_i\,\frac{1-(1-n_i)^{M_c}}{n_i}
                      +(1-d_i)\,M_c; \label{eq:eprobes}
\end{align}
\newproof{under Assumption~\ref{as:radio} an item can lose minislots to
items of larger index, and both are then upper bounds.}
(b)~\newproof{If moreover $R_D=T_D$, $\Hot$ is held fixed over the period,
the minislots spent before the first success are neglected, and each
re-acquisition of a non-resident item completes within the period,} the
per-request service and hit probabilities are
\begin{align}
s_c &= P_s(c), \label{eq:sc}\\
h_c &= P_s(c)\Big(1-\tfrac{1}{b_c}\Big)^{+}\ \ (c\in\Hot),
       \qquad h_c=0 \ \ (c\notin\Hot), \label{eq:hc}
\end{align}
the correction $1/b_c$ removing the one group the fetch itself serves.
\end{proposition}
\textit{Proof}: See Appendix~\ref{proof:realized}. \qed

\par \textbf{Per minislot: the stopping index.} At a period's first probe
the bar of~\eqref{eq:threshold} is $\theta_c=\lambda\ep/(\rho_c n_i R_D)$,
and each silence lowers the belief's log-odds by $\ln\frac{1}{1-n_i}$, so
with the residual held at $R_D$ the rule admits
\begin{equation}\label{eq:mstar}
M_c^{0}=\left\lfloor\frac{\ln\frac{d_i}{1-d_i}+\ln\frac{1-\theta_c}{\theta_c}}
{\ln\frac{1}{1-n_i}}\right\rfloor+1
\end{equation}
probes per period, capped at $T_D$ and zero if $\theta_c\ge1$; the decay
of $R_D-t$\newproof{, and minislots lost to items of larger index,} can
only lower it.

\par \textbf{Per period: meeting the budget.} \newproof{When $c$'s probes
occupy consecutive minislots from the start of its period, so that its
$m$-th probe is issued at $t=m$,} allowance $M$ delivers
$G_c(M)=\rho_c d_i\sum_{m<M}(1-n_i)^m n_i(R_D-m)$ at cost~\eqref{eq:eprobes}.

\begin{proposition}[Meeting the budget]\label{prop:waterfill}
\newproof{With $t=m$ as above, take the per-period budget
$\sum_c\mathbb{E}[X_c](M_c)\le T_D\min(\Estar/\ep,1)$, the energy target
and the radio's $T_D$ minislots per period.} There is a price
$\lambda^\star$, the root of one monotone equation that~\eqref{eq:dual}
tracks, at which~\eqref{eq:threshold}, with at most one item randomized,
\newproof{spends the budget exactly, and no allocation of randomized
allowances within the budget delivers more $\sum_cG_c(M_c)$.}
\end{proposition}
\textit{Proof}: See Appendix~\ref{proof:waterfill}. \qed

\par For a homogeneous population requested every period, with
$k=\Estar T_D/(N\ep)$ probes per item, $A=1-d$, $B=d/n$ and
$I=\ln\frac{1}{1-n}$, the price is explicit:
$M_k=\frac{k-B}{A}+\frac1I W_0\big(\frac{IB}{A}e^{-I(k-B)/A}\big)$ and
$\lambda^\star\ep=\rho n(R_D-M_k)\bel[M_k]$.

\par \textbf{Freshness per fetch.} Given a success within the allowance,
the expected number of unanswered probes before it is
\begin{equation}\label{eq:failures}
F(M)=\frac{q}{n_i}\cdot\frac{1-Mq^{M-1}+(M-1)q^{M}}{1-q^{M}},
\qquad q=1-n_i,
\end{equation}
rising to $(1-n_i)/n_i$: a lossy link costs one slot of freshness per
expected failure, and the price is paid in $P_s(c)$, not in the freshness
of a fetch. Per \emph{served} request it does fall, from
\prefaceNstopSysFreshLo{} to \prefaceNstopSysFreshHi{} over
$\lambda\in[\prefaceNstopSysLamLo,\prefaceNstopSysLamHi]$
(Fig.~\ref{fig:curves}), as older cached copies serve more.

\par \textbf{Against the forwarder.} These results describe the rule, not
the traffic, so they can be checked exactly. Logging every probe
(\prefaceNstopLambdas{} prices, four uniform link qualities,
\prefaceNstopSeeds{} seeds, \prefaceNstopPairs{} producer--seed pairs), a
period without a reply spends $M_c^{0}$ probes for \prefaceNstopAgree\% of
pairs and the decayed count for the rest, low-demand items not reopened
at full residual. Per-period service and cost match~\eqref{eq:ps}
and~\eqref{eq:eprobes} within \prefaceNstopPsMare\% and \prefaceNstopExMare\%,
served periods spend \prefaceNstopFailMeas{} failed probes against
\prefaceNstopFailPred{} by~\eqref{eq:failures}, and the head item's index
is \prefaceNstopHeadThreeMeas, \prefaceNstopHeadFiveMeas,
\prefaceNstopHeadSevenMeas{} and \prefaceNstopHeadNineMeas{} at
$n=0.3,0.5,0.7,0.9$, as predicted in every seed.
```

### Long draft: the old Analytical Characterization section (b_c, R_D/2 composite metrics)

```latex
\section{Analytical Characterization}\label{sec:analysis}
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\par \textbf{Service is bounded by the producer's duty cycle, not by the
budget.} The closed form below accounts for which quantity drives which
outcome; it is not a provisioning tool, since
Section~\ref{sec:res-model} measures its error and finds it too large to
size a deployment by. The result to carry forward is the service
ceiling $s_c\le d_i$ that the renewal cycle implies: a period's budget is
spent once, so no amount of demand buys more service than the producer's
availability allows.

\par The forms are derived for $R_D=T_D$, where the renewal cycle and the
servable horizon coincide. Where $R_D>T_D$ a copy spans $R_D/T_D$ cycles
and the within-period accounting of~\eqref{eq:hc} under-counts hits by
construction, so the retention results of
Section~\ref{sec:res-retention} are measured rather than modeled. Take
the resident set $\Hot$ to be quasi-static, the top-$\cH$ items
by~\eqref{eq:lu} among retrievable items; a renewal-reward argument over
the duty-cycle period then gives the per-item rates, for any stationary
arrival process and without invoking PASTA: these are the rates $s_c$
and $h_c$ of Proposition~\ref{prop:hitrate}(b), with $b_c$
of~\eqref{eq:batches}. Within one duty-cycle period the first group of
requests for $c$ opens an episode that succeeds with probability
$P_s(c)$; on success every later request in that period is served, from
the resident copy if $c\in\Hot$ and by re-acquisition otherwise, and on
failure none is. The per-consumer rates are
$\SAT=\sum_c\rho_c s_c/\sum_c\rho_c$ and
$\HR=\sum_c\rho_c h_c/\sum_c\rho_c$.

The cache raises $\HR$ toward that same ceiling and not above it, since a
resident copy converts requests that a success has already made servable
into energy-free ones.

\par Retaining $m_c$ is essential. The simplification $m_c\equiv1$
understates the consumers served per fetch of the head item by
95\%, at $m_c=1.95$ against
$1.034$ for the tail. Demand weighting concentrates
precisely on the head, so a model that discards $m_c$ misprices the
mechanism it is meant to evaluate.

\par Taking a hit to deliver mean residual freshness $R_D/2$ and a
successful fetch to deliver $R_D$, the composite metrics follow by
weighting~\eqref{eq:sc}--\eqref{eq:hc} by demand. Their units differ, so we fix them once:
\eqref{eq:sat} is a fraction of issued requests, \eqref{eq:J} is slots of
freshness per issued request, and \eqref{eq:energy} is energy per slot,
which is what the target $\Estar$ constrains. The mixed normalization is
deliberate and easily misread --- comparing $\lambda$ against a derivative
of the per-request $J$ rather than the per-slot one costs a factor
$C\gamma$.
\begin{align}
\SAT &= \frac{\sum_c\rho_c\,s_c}{\sum_c\rho_c},\label{eq:sat}\\
J    &= \frac{\sum_c \rho_c\big[h_c\tfrac{R_D}{2}
        +(s_c-h_c)R_D\big]}{\sum_c\rho_c},\label{eq:J}\\
\mathcal{E} &= \frac{\ep}{T_D}\sum_c\Big[\mathbb{E}[X_c]
        +\mathbb{I}\{c\notin\Hot\}\,\frac{P_s(c)\,\big[b_c-1\big]^{+}}{n_{i(c)}}
        \Big].\label{eq:energy}
\end{align}
The energy sum carries one term per period, not per request: the
identification cost $\mathbb{E}[X_c]$ of~\eqref{eq:eprobes} is paid
once, and a non-resident item additionally costs a geometric
re-acquisition of $1/n_{i(c)}$ probes for each of its remaining $b_c-1$
groups. That term is uncapped where the policy would gate it, which makes
\eqref{eq:energy} a slight over-estimate at high $\lambda$; where the item
is resident, those re-acquisitions are exactly what the cache buys.

% \begin{trimmable}
% \begin{remark}[Validity of the $R_D/2$ approximation]\label{rem:halflife}
% Equations~\eqref{eq:J}--\eqref{eq:energy} take a hit to deliver mean
% residual freshness $R_D/2$, which presumes a resident copy survives its
% full servable horizon. Eviction violates that presumption, and the released data bounds the
% error without assuming anything about the fetch term. Write $x$ for the
% hit share, so that
% $\RToF=x\bar f_{\mathrm{hit}}+(1-x)\bar f_{\mathrm{fetch}}$ with both
% terms in $[0,R_D]$. Placing $\bar f_{\mathrm{fetch}}$ at each extreme
% gives $\bar f_{\mathrm{hit}}\in[20.6,40.0]$ at $\cH=1$ and
% $[19.4,23.8]$ at $\cH=20$ in the forwarding suite, where
% $R_D=T_D=40$. The model value $R_D/2=20$ is admissible for
% $\cH\ge20$ and is excluded by the data below it. At
% $\cH=2$, hits deliver at least 33.3 slots, because a copy
% is evicted long before its lifetime elapses and the hits that occur are
% the early ones. That is the quasi-static failure of
% Section~\ref{sec:limits}, quantified.
% 
% \par It is worth naming exactly what this contaminates, since the
% capacity sweeps run from $\cH=1$ and the capacity claims of
% Section~\ref{sec:res-sweeps} are made at $\cH=1$ and $\cH=10$. The
% approximation enters only~\eqref{eq:J} and~\eqref{eq:energy}, that is,
% only the \emph{predicted} $J$ and $\mathcal{E}$. It does not enter
% \eqref{eq:sat} or~\eqref{eq:hc}, so predicted $\SAT$ and $\HR$ are free
% of it, and it does not enter any measured quantity at all: every
% simulated number in Section~\ref{sec:eval}, the $\cH=1$ and $\cH=10$
% figures included, credits each delivery with the residual freshness it
% actually carried. The approximation therefore bounds how far the
% analytical $J$ curve of Fig.~\ref{fig:energy} may be trusted below
% $\cH=20$, and nothing else.
% \end{remark}
% \end{trimmable}


\par \textbf{Tension and scope.} A cache hit costs no energy but delivers aged data, $R_D/2$ in
expectation against a fresh fetch's $R_D$. Caching therefore raises $\HR$
and lowers mean delivered freshness at the same time, with $\lambda$
arbitrating between them. No single metric is a sufficient statistic
here, which is why Section~\ref{sec:eval} reports three. The analysis
assumes a quasi-static resident set, independent per-item chains, and
$R_D=T_D$, so that a copy fetched late in a period expires with it. The
first assumption fails first. At $\cH\le2$ the resident set turns over
tens of times per content lifetime, the top-$\cH$ set is not stable, and
$\HR$ is over-predicted accordingly. Section~\ref{sec:res-model} reports
where the predictions hold and where they fail.
```

### Long draft: the old appendix proofs (Theorem IV.1, Propositions V.1 and V.2)

```latex
\subsection{Proof of Theorem~\ref{thm:decomp}}\label{proof:decomp}
\begin{proofchange}
(i)~With energy priced, the objective is $\lambda\Estar$ plus the
expectation of
$\sum_c\big[w_c\,\mathbb{I}\{\text{success on }c\}
 -\lambda\ep\,\mathbb{I}\{\text{probe of }c\}\big]$.
With the radio limit averaged the router may probe any subset of the
pending items, so each item's probes are its own decision. A probe of $c$
succeeds with probability $\bel n_{i(c)}$, which depends only on $c$'s
producer, since each producer sources one item, and on $c$'s own failed
probes $m$; $w_c$ depends on $c$ alone. Each term of the sum involves one
item, so the sum is maximized term by term. Producers redraw their state
every period (Assumption~\ref{as:duty}), so each term is a stopping
problem within one period, on $(m,t)$.
(ii)~Let $g(m,t)=\bel n_{i(c)}w_c(t)-\lambda\ep$ be the expected gain of
one probe at $(m,t)$. A failed probe moves the item to $(m{+}1,t{+}1)$
and a skipped minislot to $(m,t{+}1)$. By~\eqref{eq:belief}
$\bel[m+1]\le\bel$, and $w_c(t{+}1)\le w_c(t)$, so $g$ never increases
along either move. A policy's expected payoff is the sum of $g$ over the
probes it issues, each weighted by the probability that the item is still
unserved, because $\bel$ is the probability that the producer is on
given the failures so far. If $g(m,t)<0$, every probe the item can still
issue has $g<0$, so any further probing earns less than stopping. If
$g(m,t)\ge0$, probing now earns $g(m,t)\ge0$ and keeps the option to go
on, while waiting first only lowers $g$. Probing is therefore optimal
exactly while $g\ge0$, the monotone case of optimal
stopping~\cite{chow_stopping}; for $w_c(t)=\rho_c(R_D-t)$ this
is~\eqref{eq:threshold}. $M_c$ is finite since $\bel\to0$ while
$\lambda\ep>0$. \qed
\end{proofchange}

\subsection{Proof of Proposition~\ref{lem:realized}}\label{proof:realized}
(a)~Condition on the hidden state, drawn once per period by
Assumption~\ref{as:duty}. With probability $d_i$ the producer is on and
the $M_c$ probes admitted in that period are independent
Bernoulli$(n_i)$ trials by Assumption~\ref{as:link}; with probability
$1-d_i$ none can succeed. Therefore:
\[P_s(c)=d_i\big(1-(1-n_i)^{M_c}\big),\]
which is~\eqref{eq:ps}. The $M_c$ trials are the period's, however
distributed among its episodes, since the belief and the spent-probe
count persist across requests within the period and
Assumption~\ref{as:within} halts identification after the first success.
Conditioned on ``on'' the probe count is geometric truncated at $M_c$,
with mean $\big(1-(1-n_i)^{M_c}\big)/n_i$; conditioned on ``off'' it is
$M_c$. Weighting the two by $d_i$ and $1-d_i$ gives~\eqref{eq:eprobes}.
(b)~Take the cycle to be one duty-cycle period. The belief, the spent-probe
count and, under the $R_D=T_D$ scope of Section~\ref{sec:analysis}, the
resident copy all reset at its boundary, so cycles are i.i.d.\ and
renewal-reward applies. Per cycle $c$ draws $\rho_cT_D$ requests in
$b_c$ groups by~\eqref{eq:batches}. The opening group opens an episode,
which succeeds with probability $P_s(c)$ (part~(a)); on
that event every later group is served, from the resident copy if
$c\in\Hot$ and otherwise by re-acquisition, which succeeds within the
period since the producer is known awake (Assumption~\ref{as:within}).
On the complement none is. Hence:
\[s_c=\frac{P_s(c)\,\rho_cT_D}{\rho_cT_D}=P_s(c),\]
which is~\eqref{eq:sc}. The opening group is served by the fetch and is
not a hit, leaving $b_c-1$ groups, which are hits iff $c\in\Hot$:
\[h_c=\frac{P_s(c)\,\rho_cT_D\,(1-1/b_c)^{+}}{\rho_cT_D}
      =P_s(c)\Big(1-\tfrac{1}{b_c}\Big)^{+},\]
giving~\eqref{eq:hc}. Only within-cycle stationarity is used, not PASTA.
\newproof{The hypotheses enter here: the minislots before the first success
are not deducted, each re-acquisition completes in the period, and a copy
fetched late in a period expires with it; the first two are second-order
at $b_c\gg1$.} \qed

\subsection{Proof of Proposition~\ref{prop:waterfill}}\label{proof:waterfill}
With $q=1-n_i$ the increments of $G_c$ and of~\eqref{eq:eprobes} in $M$ are
$\rho_cd_iq^Mn_i(R_D-M)$ and $d_iq^M+1-d_i$, so the marginal freshness per
marginal probe is
\begin{equation}\label{eq:ratio}
\frac{G_c(M{+}1)-G_c(M)}{\mathbb{E}[X_c](M{+}1)-\mathbb{E}[X_c](M)}
=\rho_c\,n_i\,(R_D-M)\,\bel[M].
\end{equation}
Both factors decrease, so each item's frontier is concave
and piecewise linear, and stopping at the first ratio below $\lambda\ep$
maximizes $G_c-\lambda\ep\mathbb{E}[X_c]$. \newproof{The energy target and
Assumption~\ref{as:radio} bound the same per-period total
$\sum_c\mathbb{E}[X_c]$, by $\Estar T_D/\ep$ and by $T_D$, so only the
smaller binds and there is one linear budget.} The budget is an average, so
mixing two allowances is feasible, and a sum of concave functions under
one linear budget is maximized by taking increments in decreasing ratio,
the last fractionally. \newproof{Optimality within the budget is Lagrangian
sufficiency~\cite{everett_lagrange}. Write $\Gamma$ and $X$ for total
delivered value and total expected probes, $\bar X$ for the budget, and
$a^\star$ for the water-filling allocation, which maximizes
$\Gamma-\lambda^\star\ep X$ and has $X(a^\star)=\bar X$. Any allocation
$a$ with $X(a)\le\bar X$ then satisfies
$\Gamma(a)\le\Gamma(a)-\lambda^\star\ep\big(X(a)-\bar X\big)
\le\Gamma(a^\star)-\lambda^\star\ep\big(X(a^\star)-\bar X\big)=\Gamma(a^\star)$.} \qed
```

### Short draft: the old Theorem block and its reading

```latex
\begin{proofchange}
\textbf{Two simplifications.} Items are coupled twice: by the average
budget~\eqref{eq:budget}, and by Assumption~\ref{as:radio}, at most one
probe in every minislot. Following Whittle~\cite{whittle_restless}, we
relax the second to its time average, at most one probe per minislot in
the long run. That average needs no price of its own: a policy within
the budget probes at most $\Estar/\ep$ times per minislot on average,
and $\Estar\le\ep$ in every setting we evaluate, so the energy price
$\lambda$ carries both limits. To separate the items the reward must
separate too: a success on $c$ at minislot $t$ of its period is credited
$w_c(t)$, which depends on $c$ alone and never increases with $t$; the
rule of Section~\ref{sec:forwarding} uses $w_c(t)=\rho_c(R_D-t)$. The
resident set $\Hot$ is held fixed.

\begin{theorem}[Optimal probing rule]\label{thm:decomp}
With energy priced at $\lambda$, the radio limit relaxed to its average,
rewards $w_c$, and $\Hot$ fixed:
(i)~the problem separates into one probe-or-stop problem per item, with
state $(m,t)$ and cost $\lambda\ep$ per probe;
(ii)~in that problem, probing at $(m,t)$ with $t<T_D$ is optimal if and
only if $\bel n_{i(c)}w_c(t)\ge\lambda\ep$, that is, when the probe's
expected reward covers its price.
\end{theorem}
\textit{Proof}: See Appendix~\ref{proof:decomp}. \qed

\par The threshold is thus optimal for the doubly relaxed problem. The
router enforces the hard constraint by probing the largest
$\rho_c\bel n_{i(c)}(R_D-t)$ among items that pass and deferring the rest,
an index policy whose optimality is not claimed
(Proposition~\ref{lem:realized} accounts for the deferrals). And $w_c$ is a
surrogate for a fetch's marginal value in~\eqref{eq:objective}, omitting
the batch a success serves and the cache entry it creates; within it the
rule is exact per period (Proposition~\ref{prop:waterfill}).
\end{proofchange}
```

### Short draft: the threshold paragraph (old wording)

```latex
Theorem~\ref{thm:decomp}(ii) with this
reward probes exactly when $\Delta(c,t)\ge0$, that is,
\begin{equation}\label{eq:threshold}
\bel \;\ge\; \frac{\lambda\,\ep}{\rho_c\,n_i\,(R_D-t)} ,
\end{equation}
and at $t=T_D$ the producer redraws its state and the episode is
abandoned. The probe allowance $M_c$ is the number of probes
\eqref{eq:threshold} admits for $c$ within one period; since the belief
and the spent-probe count persist across requests for $c$, it is a
property of the period, not of a request.
```

### Short draft: the old Analytical Characterization body (b_c, Propositions V.1 and V.2, F(M), composite metrics)

```latex
The closed forms below account for which quantity drives which outcome.
The result to carry forward is a service ceiling: a period's budget is
spent once, so no amount of demand buys more service than the producer's
availability allows. They are derived for $R_D=T_D$, where the renewal
cycle and the servable horizon coincide; where $R_D>T_D$ a copy spans
several cycles and the within-period accounting under-counts hits by
construction, so the retention results of Section~\ref{sec:res-caching}
are measured rather than modelled.

\par Take the resident set $\Hot$ to be quasi-static, the top-$\cH$ items
by~\eqref{eq:lu} among retrievable items. A renewal-reward argument over
the duty-cycle period then gives the per-item rates for any stationary
arrival process, without invoking PASTA. Writing
\begin{equation}\label{eq:batches}
b_c=\frac{\rho_c T_D}{m_c}
\end{equation}
for the expected number of aggregation groups in one period, the
$\rho_c T_D$ requests for $c$ arrive in slots carrying $m_c$ of them on
average, so $b_c$ counts the occasions on which the router would have to
have the item in hand.

\par The belief chain~\eqref{eq:belief} determines when to stop, but
realized outcomes are evaluated under the true hidden state of
Assumption~\ref{as:duty}, and the allowance $M_c$ is exhausted once per
period, not once per request.

\begin{proposition}[Per-period service and cost]\label{lem:realized}\label{prop:hitrate}
(a)~Over one period, \newproof{provided the $M_c$ admitted probes are
issued before it ends,}
\begin{align}
P_s(c) &= d_i\big(1-(1-n_i)^{M_c}\big), \label{eq:ps}\\
\mathbb{E}[X_c] &= d_i\,\frac{1-(1-n_i)^{M_c}}{n_i}
                      +(1-d_i)\,M_c; \label{eq:eprobes}
\end{align}
\newproof{under Assumption~\ref{as:radio} an item can lose minislots to
items of larger index, and both are then upper bounds.}
(b)~\newproof{If moreover $R_D=T_D$, $\Hot$ is fixed over the period, the
minislots before the first success are neglected, and each
re-acquisition of a non-resident item completes within the period,}
the first group of requests for $c$ opens an episode that succeeds with
probability $P_s(c)$, after which every later request in the period is
served and otherwise none is, so
\begin{align}
s_c &= P_s(c), \label{eq:sc}\\
h_c &= P_s(c)\Big(1-\tfrac{1}{b_c}\Big)^{+}\ \ (c\in\Hot),
       \qquad h_c=0 \ \ (c\notin\Hot), \label{eq:hc}
\end{align}
the correction $1/b_c$ removing the one group the fetch itself serves.
\end{proposition}
\textit{Proof}: See Appendix~\ref{proof:realized}. \qed

\par \textbf{Per period: meeting the budget.} \newproof{When $c$'s probes
occupy consecutive minislots from its period's start ($t=m$),} allowance
$M$ delivers
$G_c(M)=\rho_c d_i\sum_{m<M}(1-n_i)^m n_i(R_D-m)$ at cost~\eqref{eq:eprobes}.

\begin{proposition}[Meeting the budget]\label{prop:waterfill}
\newproof{With $t=m$, take the per-period budget
$\sum_c\mathbb{E}[X_c](M_c)\le T_D\min(\Estar/\ep,1)$, the energy target
and the radio's $T_D$ minislots per period.} There is a price
$\lambda^\star$, the root of one monotone equation that~\eqref{eq:dual}
tracks, at which~\eqref{eq:threshold}, with at most one item randomized,
\newproof{spends the budget exactly, and no allocation of randomized
allowances within the budget delivers more $\sum_cG_c(M_c)$.}
\end{proposition}
\textit{Proof}: See Appendix~\ref{proof:waterfill}. \qed

\par \textbf{Freshness per fetch.} Given a success within the allowance,
the expected number of unanswered probes before it is
\begin{equation}\label{eq:failures}
F(M)=\frac{q}{n_i}\cdot\frac{1-Mq^{M-1}+(M-1)q^{M}}{1-q^{M}},
\qquad q=1-n_i,
\end{equation}
rising to $(1-n_i)/n_i$: a lossy link costs one slot of freshness per
expected failure, and the price is paid in $P_s(c)$, not in the freshness
of a fetch.

\par \textbf{Against the forwarder.} These results describe the rule, not
the traffic, so they can be checked exactly. Logging every probe
(\prefaceNstopLambdas{} prices, four uniform link qualities,
\prefaceNstopSeeds{} seeds, \prefaceNstopPairs{} producer--seed pairs), a
period without a reply spends the allowance the threshold admits at full
residual for \prefaceNstopAgree\% of pairs and the decayed count for the rest, low-demand items not reopened
at full residual. Per-period service and cost match~\eqref{eq:ps}
and~\eqref{eq:eprobes} within \prefaceNstopPsMare\% and \prefaceNstopExMare\%,
served periods spend \prefaceNstopFailMeas{} failed probes against
\prefaceNstopFailPred{} by~\eqref{eq:failures}, and the head item's allowance
is \prefaceNstopHeadThreeMeas, \prefaceNstopHeadFiveMeas,
\prefaceNstopHeadSevenMeas{} and \prefaceNstopHeadNineMeas{} at
$n=0.3,0.5,0.7,0.9$, as predicted in every seed.


\par Two consequences follow. Per-request service is bounded by
$s_c\le d_i$ whatever the cache or the demand, a ceiling absent from an
episode-based formulation, and the cache raises $\HR$ toward that same
ceiling rather than above it, since a resident copy converts requests a
success has already made servable into energy-free ones.

\par A hit is taken to deliver mean residual freshness $R_D/2$, and a
fetch to deliver $R_D$. Weighting~\eqref{eq:sc}--\eqref{eq:hc} by demand
then gives the composite metrics,
\begin{align}
\SAT &= \frac{\sum_c\rho_c\,s_c}{\sum_c\rho_c},\label{eq:sat}\\
J    &= \frac{\sum_c \rho_c\big[h_c\tfrac{R_D}{2}
        +(s_c-h_c)R_D\big]}{\sum_c\rho_c},\label{eq:J}\\
\mathcal{E} &= \frac{\ep}{T_D}\sum_c\Big[\mathbb{E}[X_c]
        +\mathbb{I}\{c\notin\Hot\}\,\frac{P_s(c)\,\big[b_c-1\big]^{+}}{n_{i(c)}}
        \Big].\label{eq:energy}
\end{align}
The energy sum carries one term per period: the identification cost
of~\eqref{eq:eprobes} is paid once, and a non-resident item additionally
costs a geometric re-acquisition of $1/n_{i(c)}$ probes for each of its
remaining $b_c-1$ groups, which is exactly what the cache buys where the
item is resident.
```

### Short draft: the old appendix proofs

```latex
\subsection{Proof of Theorem~\ref{thm:decomp}}\label{proof:decomp}
\begin{proofchange}
(i)~With energy priced, the objective is $\lambda\Estar$ plus the
expectation of
$\sum_c\big[w_c\,\mathbb{I}\{\text{success on }c\}
 -\lambda\ep\,\mathbb{I}\{\text{probe of }c\}\big]$.
With the radio limit averaged the router may probe any subset of the
pending items, so each item's probes are its own decision. A probe of $c$
succeeds with probability $\bel n_{i(c)}$, which depends only on $c$'s
producer, since each producer sources one item, and on $c$'s own failed
probes $m$; $w_c$ depends on $c$ alone. Each term of the sum involves one
item, so the sum is maximized term by term. Producers redraw their state
every period (Assumption~\ref{as:duty}), so each term is a stopping
problem within one period, on $(m,t)$.
(ii)~Let $g(m,t)=\bel n_{i(c)}w_c(t)-\lambda\ep$ be the expected gain of
one probe at $(m,t)$. A failed probe moves the item to $(m{+}1,t{+}1)$
and a skipped minislot to $(m,t{+}1)$. By~\eqref{eq:belief}
$\bel[m+1]\le\bel$, and $w_c(t{+}1)\le w_c(t)$, so $g$ never increases
along either move. A policy's expected payoff is the sum of $g$ over the
probes it issues, each weighted by the probability that the item is still
unserved, because $\bel$ is the probability that the producer is on
given the failures so far. If $g(m,t)<0$, every probe the item can still
issue has $g<0$, so any further probing earns less than stopping. If
$g(m,t)\ge0$, probing now earns $g(m,t)\ge0$ and keeps the option to go
on, while waiting first only lowers $g$. Probing is therefore optimal
exactly while $g\ge0$, the monotone case of optimal
stopping~\cite{chow_stopping}; for $w_c(t)=\rho_c(R_D-t)$ this
is~\eqref{eq:threshold}. $M_c$ is finite since $\bel\to0$ while
$\lambda\ep>0$. \qed
\end{proofchange}

\subsection{Proof of Proposition~\ref{lem:realized}}\label{proof:realized}
(a)~Condition on the hidden state, drawn once per period by
Assumption~\ref{as:duty}. With probability $d_i$ the producer is on and
its $M_c$ admitted probes are independent Bernoulli$(n_i)$ trials by Assumption~\ref{as:link}; with probability
$1-d_i$ none can succeed, which gives~\eqref{eq:ps}. The $M_c$ trials are the period's, however
distributed among its episodes, since the belief and the spent-probe
count persist across requests within the period and
Assumption~\ref{as:link} halts identification after the first success.
Conditioned on ``on'' the probe count is geometric truncated at $M_c$,
with mean $\big(1-(1-n_i)^{M_c}\big)/n_i$; conditioned on ``off'' it is
$M_c$. Weighting the two by $d_i$ and $1-d_i$ gives~\eqref{eq:eprobes}.
(b)~Take the cycle to be one duty-cycle period. The belief, the spent-probe
count and, under the $R_D=T_D$ scope of Section~\ref{sec:analysis}, the
resident copy all reset at its boundary, so cycles are i.i.d.\ and
renewal-reward applies. Per cycle $c$ draws $\rho_cT_D$ requests in
$b_c$ groups by~\eqref{eq:batches}. The opening group opens an episode,
which succeeds with probability $P_s(c)$ (part~(a)); on
that event every later group is served, from the resident copy if
$c\in\Hot$ and otherwise by re-acquisition, which succeeds within the
period since the producer is known awake (Assumption~\ref{as:link}).
On the complement none is, so a fraction $P_s(c)$ of the
$\rho_cT_D$ requests is served, which is~\eqref{eq:sc}. The opening group
is served by the fetch and is not a hit, leaving a fraction
$(1-1/b_c)^{+}$ of the groups, which are hits iff $c\in\Hot$;
this is~\eqref{eq:hc}; only within-cycle stationarity is used.
\newproof{The neglected identification minislots and re-acquisition delay
are second-order at $b_c\gg1$.} \qed

\subsection{Proof of Proposition~\ref{prop:waterfill}}\label{proof:waterfill}
With $q=1-n_i$ the increments of $G_c$ and of~\eqref{eq:eprobes} in $M$ are
$\rho_cd_iq^Mn_i(R_D-M)$ and $d_iq^M+1-d_i$, so the marginal freshness per
marginal probe is
\begin{equation}\label{eq:ratio}
\frac{G_c(M{+}1)-G_c(M)}{\mathbb{E}[X_c](M{+}1)-\mathbb{E}[X_c](M)}
=\rho_c\,n_i\,(R_D-M)\,\bel[M].
\end{equation}
Both factors decrease, so each item's frontier is concave
and piecewise linear, and stopping at the first ratio below $\lambda\ep$
maximizes $G_c-\lambda\ep\mathbb{E}[X_c]$. \newproof{The energy target and
Assumption~\ref{as:radio} bound the same per-period total
$\sum_c\mathbb{E}[X_c]$, by $\Estar T_D/\ep$ and by $T_D$, so only the
smaller binds and there is one linear budget.} The budget is an average, so
mixing two allowances is feasible, and a sum of concave functions under
one linear budget is maximized by taking increments in decreasing ratio,
the last fractionally. \newproof{Optimality within the budget is Lagrangian
sufficiency~\cite{everett_lagrange}. Write $\Gamma$ and $X$ for total
delivered value and total expected probes, $\bar X$ for the budget, and
$a^\star$ for the water-filling allocation, which maximizes
$\Gamma-\lambda^\star\ep X$ and has $X(a^\star)=\bar X$. Any allocation
$a$ with $X(a)\le\bar X$ then satisfies
$\Gamma(a)\le\Gamma(a)-\lambda^\star\ep\big(X(a)-\bar X\big)
\le\Gamma(a^\star)-\lambda^\star\ep\big(X(a^\star)-\bar X\big)=\Gamma(a^\star)$.} \qed
```

