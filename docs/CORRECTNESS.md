# Correctness notes

This records what was hard to get right in this implementation and how each piece was checked.
It is the document to read before changing `PrefaceStrategy`, the duty-cycle producer or the
scenario instrumentation, because most of the traps below are silent: the simulation runs, the
numbers look plausible, and the model being simulated is not the intended one.

## Semantics that are easy to get wrong

Each of these was a real defect at some point, each was found by a targeted check rather than by
a number looking off, and each is guarded now. They are listed because the guard is easy to
remove by accident.

1. **The gain is computed in slot counts, not seconds.** `remainingFreshness()` returns slots.
   The gain multiplies a per-slot arrival rate by a residual freshness, so both factors have to
   be in slot units. Returning real seconds scales the gain by `1/slotSeconds` — 100x at the
   default 10 ms slot — against a `lambda` calibrated in slot units, which drives every marginal
   gain negative and delivers nothing at all.

2. **The demand rate is per slot.** Same trap from the other side: computing
   `nConsumers * gamma / slot.GetSeconds()` gives a per-second rate, inflating the demand term
   by 100x so that `lambda` gates nothing and every content is probe-eligible for essentially
   its whole window. The asymmetry is the diagnostic — it affects the demand-weighted arm only,
   since the freshness-only arm forces the demand term to 1.

3. **Consumers must set `MustBeFresh`.** NFD's `cs-entry.cpp` refuses a stale match only
   `if (interest.getMustBeFresh() && !this->isFresh())`. Without the flag an *expired* cached
   Data keeps being served once the catalogue is resident, and satisfaction is inflated wherever
   the cache is large relative to the catalogue. `ConsumerZipfBernoulli::SendPacket()` sets it.

4. **`remaining` is measured from the episode, not the period.** There are two independent
   clocks: the episode clock (`episodeStart`, bounding how long a request is worth chasing) and
   the duty-cycle period index (which only resets belief). Using the period start for both gives
   a request arriving late in a period `remaining ~ 0`, so it is abandoned on arrival — turning
   "probe while the request is fresh" into a hard periodic gate that shuts off most of every
   period for every content at once.

5. **Belief-period phase must advance by whole periods.** On rollover, `refreshPeriod()` advances
   `periodStart` by exact multiples of the duty-cycle period, not to "now". Setting it to the
   current time lets an idle name re-draw a fresh, optimistic prior on any touch after a gap,
   regardless of how many real periods elapsed while it sat idle.

6. **Producers are phase-staggered, and the strategy must share their phase.** Each producer
   draws an independent duty-cycle offset. If every producer instead starts at t=0 while the
   strategy anchors its belief period to each name's *first Interest*, belief resets land at an
   arbitrary offset inside the producer's real on/off period, and "confirmed awake for the rest
   of this period" gets asserted across a toggle. `DutyCycleProducer` carries a `PhaseOffset`
   attribute and `SetOracleInfo()` takes the matching phase.

7. **Install the strategy on the router only.**
   `StrategyChoiceHelper::InstallAll(prefix, strategy)` is
   `Install(NodeContainer::GetGlobal(), ...)` — it puts a *separate* strategy instance, with its
   own token bucket and its own per-name belief map, on every producer and consumer too. A
   consumer's own outgoing Interest is a locally-incoming Interest to its own node's forwarding
   pipeline, so every consumer independently gain-checks and budget-throttles its own traffic
   before it reaches the router. On a producer it is worse than wrong: the only nexthop for a
   name is that node's own local app face, and probing it makes `AppLinkService::doSendInterest`
   call `shared_from_this()` on a stack-allocated Interest, which throws `bad_weak_ptr`. Use
   `Install(router, prefix, strategy)`.

8. **Abandonment is terminal.** An abandoned episode's requests stay unserved.
   `rejectPendingInterest()` alone only drops the PIT entry; `ndn::Consumer` re-queues the
   sequence number and retries forever, so the simulator keeps retrying exactly what the policy
   gave up on.

9. **The router owns retries, not the consumer.** `Consumer::SendPacket()` drains `m_retxSeqs`
   *before* drawing a new request, so a consumer with a backlog stops generating new demand —
   the arrival process is no longer the specified one. Retransmissions also count again as
   issued Interests, so the satisfaction denominator stops being the same quantity across arms.
   Consumer retransmission is therefore off by default, and a pending episode is re-ranked and
   re-probed by the strategy every slot until it fetches, gives up or expires.

10. **Deliveries include PIT-aggregated requests.** `served` counts every request that
    aggregated behind a fetched episode, which `AppDelayTracer` cannot report (see
    [`docs/PreFACE.md`](PreFACE.md), Known limitations). `SAT`, `HR` and delay come from the
    router's own Content Store signals plus the strategy's episode instrumentation.

Points 4, 8 and 9 together are why the strategy has the shape it does: `runSlot()` performs the
whole ranked pass once per slot and `afterReceiveInterest()` does no forwarding. That ordering
is not cosmetic — with forward-on-arrival, the demand term can gate the abandon threshold but
never the *priority*, so the probe budget goes to whichever content arrived first rather than to
the most valuable one.

## Component checks

Each mechanism was verified in isolation rather than inferred from an aggregate metric:

- **Link loss.** All producers held awake, `n_i = 0.70` for every producer: measured per-probe
  success 0.6977. At `n_i = 1.0`: 2495 successes in 2495 probes.
- **Energy budget.** Saturated but never exceeded: 4.9975 probes/slot against a budget of 5.
- **Core episode loop.** `N=1`, `C_H=0`, `lambda=0`, so the threshold never binds and only
  arrivals, aggregation, probing and expiry are exercised. Episode counts, probe counts and
  fetch counts track the analytic expectation across seeds.
- **Arrival process.** `issued` lands within 0.5% of `C * gamma * T_SLOTS` on every run. A
  discrepancy here means retransmissions are being counted as new demand (point 9 above).
- **Demand weighting is visible in the allocation.** At a tight budget the demand-weighted arm
  spends 33.2% of its probes on the 10 most popular contents against the freshness-only arm's
  15.4%, and 36 of 50 contents are ever probed at all rather than all 50.

## One producer population is not enough

The set of contents that clear the threshold at a tight budget is decided by the population's
per-producer `d_i`/`n_i` draw, not by traffic: it is **byte-identical across traffic seeds**.
Averaging over traffic seeds therefore cannot smooth a per-rank curve, and the between-population
spread of satisfaction at this scale is large enough to look like a systematic effect.

This is not a hypothetical. A measured "+0.05 satisfaction offset, uniform at every capacity and
in both arms" turned out to be the variance of a two-draw population sample; at 10-30 draws per
side the mean absolute difference was 0.0079 and not one of 16 points differed significantly.
Separately, an early single-population figure showed the freshness-only arm as *tail-heavy*
(head-to-tail ratio 0.64) and it was written up as a real effect; averaged over populations it is
flat, as the model says.

The rule that follows: **any per-rank shape, and any difference small enough to be interesting,
must be measured across enough population draws to see the population variance.** Sweeps that
compare arms within one fixed population are fine — the draw is common to both arms — but a
claim about a *level* is not.

## The PIT assertion, and the guard

`Assertion failed: (nte != nullptr), function erase, file pit.cpp` is reachable in stock NFD
under this workload. It fires within seconds when the router runs stock `best-route` or `asf`
with a non-empty Content Store, with none of this tree's code involved: the same run with
`cacheSize=0` completes, so the trigger is the Content-Store-hit finalisation path —
`Forwarder::onContentStoreHit` sets a zero-length expiry timer and the entry is erased a second
time after already being detached from the NameTree. `multicast` survives, so it is
strategy-dependent in its timing rather than universal.

The fix here is deliberately conservative. `Pit::erase` returns instead of asserting when the
entry is already detached — erasing twice is a no-op by construction — and **counts** how often
that happens. Every scenario reports the count as `pit_detached_erases`, so a run that hit it can
be identified rather than trusted.

Across the 6534-run campaign the counter reads **0** for every run of every main sweep, and
non-zero in 93 runs: the 90 stock-NFD baseline runs, plus 3 runs of this tree's own strategy at
the lowest price on the frontier (`lambda = 0.05`, where it probes at 4.96 of its 5-probe
budget). In those three it fired 1-3 times and left no visible trace — their satisfaction values
(0.650, 0.655, 0.656) sit mid-distribution against a ten-seed mean of 0.652 with a standard
deviation of 0.004.

So the honest statement is not that `PrefaceStrategy` never reaches it, but that reaching it
takes the highest probe rates on the axis. The guard is what makes the stock baselines
measurable at all, and it is not load-bearing for any headline number.

A related regime does still abort: at a *low enough* `lambda`, where almost nothing is abandoned
and probe volume peaks, the assertion reproduced deterministically in 4 of 90 runs of one
figure. Those runs are recorded and excluded, never silently averaged over; see
[`docs/PAPER_RESULTS.md`](PAPER_RESULTS.md) for the balanced-panel handling, which matters
because the affected populations are systematically the easier ones.

Both scenarios install a `SIGABRT`/`SIGSEGV` backtrace handler. On macOS lldb needs interactive
authorisation, so a batch sweep would otherwise lose the stack entirely.

## Do not change the event scheduler

Profiling shows the scenario spends most of its time in ns-3's `Scheduler::Insert`, because
ndn-cxx's scheduler shim reschedules its next-deadline event on every event it runs. Swapping
ns-3's event scheduler looks like free speed and is not: at `nSlots=4000`, `heap` runs 13% faster
but **returns different numbers** (satisfaction 0.5190 against `map`'s 0.5267), and `calendar` is
far slower. The `--scheduler` flag exists to record this. Leave it at `map`, which is what every
published result was produced under.

Run cost at full scale is therefore roughly 20 minutes of CPU per run, growing faster than
linearly in the horizon (7 s at 1000 slots, 51 s at 4000, ~1300 s at 20000) with flat memory.
Budget for it rather than trying to tune it away.
