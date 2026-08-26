# Patches to the build environment

Per can-we-address-the-cozy-acorn.md Sec. 0: record every environment patch here so the build
is reproducible. `ns-3/` itself is not tracked by this repo's git (it's a separate local
checkout the top-level `.gitignore`/workflow treats as a build sibling, not a submodule), so
this file plus the `.patch` files in `ndnsim/patches/` are the *only* durable record of
anything changed inside it -- if `ns-3/` is ever recreated from a clean ndnSIM/ns-3-dev
checkout, these need to be reapplied.

## Build environment actually used

Contrary to Sec. 0's "Docker primary, native fallback" plan: this machine (the lab Mac Pro,
`csnetworkslab.local`, Intel x86_64, macOS 26.5) already has a working **native** ndnSIM build
(ns-3.35 fork, WAF) under `ns-3/`, predating this work. Docker Desktop is present but owned by
a different local account (`mahendran`) and its socket isn't reachable from this account, so
native build is what's actually in use, not a fallback.

Also note: `ns-3/src/ndnSIM/` is a **separate git checkout** of this same repository, not a
symlink -- it's what waf actually compiles. Source-of-truth edits happen in this repo's
top-level `apps/`, `NFD/`, `utils/`, `examples/`, `helper/`, `wscript`, etc.; they must be
copied into `ns-3/src/ndnSIM/` (same relative paths) before `./waf build` picks them up. There
is no automated sync -- easy to forget, and the symptom (edits appear to have no effect, or a
stale binary keeps running) gives no direct hint why.

## 1. `wscript`: add `lr-wpan` as an ndnSIM module dependency

`utils/energy-tracer.cpp` links against `LrWpanNetDevice`/`LrWpanPhy` (see
can-we-address-the-cozy-acorn.md Sec. 1's EnergyTracer), which isn't among ndnSIM's stock
module dependencies. Without this, the module fails to *link* (not compile) with "symbol(s)
not found for architecture x86_64" for `LrWpanNetDevice::GetPhy()`/its typeinfo.

In `wscript`, the `deps` list building the `ndnSIM` ns-3 module:

```diff
-    deps = ['core', 'network', 'point-to-point', 'topology-read', 'mobility', 'internet']
+    deps = ['core', 'network', 'point-to-point', 'topology-read', 'mobility', 'internet', 'lr-wpan']
```

Applied identically to both copies (this repo's `wscript` and `ns-3/src/ndnSIM/wscript`, see
the sync note above). Requires `./waf configure` (not just `./waf build`) to take effect.

## 2. `ns-3/src/lr-wpan/model/lr-wpan-net-device.{h,cc}`: implement promiscuous receive

**The real blocker for the whole lr-wpan contention arm**, found empirically: with the module
dependency fixed and everything else wired up (topology, strategy, apps), the contention
scenario built and ran cleanly but delivered *nothing* -- zero probes ever sent, let alone
answered. Isolating step by step (see the session's investigation) traced it to
`LrWpanNetDevice::SetPromiscReceiveCallback()` being an unconditional no-op stub in stock
ns-3's lr-wpan module ("Unsupported; use LrWpan MAC APIs instead"), while ndnSIM's
`NetDeviceTransport` (`model/ndn-net-device-transport.cpp`) registers its receive handler in
*promiscuous* mode on every device type it's given, lr-wpan included
(`Node::RegisterProtocolHandler(..., true)`). Since the stub silently discarded that
registration, nothing lr-wpan received was ever delivered to any upper layer that asked for it
promiscuously -- which is every ndnSIM face, unconditionally.

Confirmed as the actual, sufficient fix: after patching, a one-producer/always-on/perfect-link
isolation run (no contention possible) delivered 56/56 Interests (100% SAT) -- see
`results/run_contention_experiment.py`'s companion isolation check in the session log; the
scenario's basic PHY/MAC/association plumbing was already correct, it was purely this receive
path that was dark.

The patch (full diff: `ndnsim/patches/lr-wpan-promiscuous-receive.patch`):
- Adds a real `PromiscReceiveCallback m_promiscReceiveCallback` member, actually stored by
  `SetPromiscReceiveCallback()` instead of discarded.
- `McpsDataIndication()` now calls it when set, in preference to the plain (non-promiscuous)
  `m_receiveCallback`.
- Reports protocol number `0x7777` on that path -- `ns3::ndn::L3Protocol::ETHERNET_FRAME_TYPE`,
  hardcoded as a literal rather than adding an ndnSIM dependency to the lr-wpan module, since a
  raw 802.15.4 frame has no real ethertype field to report and NDN traffic is the only thing
  this patch's promiscuous path exists to carry. If lr-wpan is ever reused here for something
  that isn't ndnSIM traffic, this hardcoding is the first place to revisit.

Apply with, from `ns-3/`:
```
git apply /path/to/ndnsim/patches/lr-wpan-promiscuous-receive.patch
```
(or just re-copy the two files from a checkout where it's already applied -- see the sync note
above for why `ns-3/` needs manual copying regardless).

Not upstreamed to ns-3/ndnSIM proper; scoped to this experiment.
