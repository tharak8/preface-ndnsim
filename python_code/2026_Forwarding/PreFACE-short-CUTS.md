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
