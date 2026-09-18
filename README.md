ndnSIM
======

> **This tree adds PreFACE** — an energy-budgeted, demand-weighted
> threshold-probing forwarding strategy for retrieving transient sensor data from
> duty-cycled, lossy producers, together with a matching popularity x residual-freshness
> Content Store policy. **Start at [`TUTORIAL.md`](TUTORIAL.md)** — one guide covering the
> model, the build, running a first simulation, reading its output, what every source file
> does, and how the experiment campaign produces the published figures. Then:
> [`docs/PreFACE.md`](docs/PreFACE.md) for a condensed reference;
> [`docs/CORRECTNESS.md`](docs/CORRECTNESS.md) for the semantics that are easy to get wrong
> and how each mechanism was checked; and
> [`docs/PAPER_RESULTS.md`](docs/PAPER_RESULTS.md) for the experiment campaign. Everything
> below this point is upstream ndnSIM's own README.

[![Build Status](https://travis-ci.org/named-data-ndnSIM/ndnSIM.svg)](https://travis-ci.org/named-data-ndnSIM/ndnSIM)

A new release of [NS-3 based Named Data Networking (NDN) simulator](http://ndnsim.net/)
went through extensive refactoring and rewriting.  The key new features of the new
version:

- [NDN Packet Specification](http://named-data.net/doc/NDN-packet-spec/current/)

- ndnSIM uses implementation of basic NDN primitives from
  [ndn-cxx library (NDN C++ library with eXperimental eXtensions)](http://named-data.net/doc/ndn-cxx/)

  Based on version `0.7.0`

- All NDN forwarding and management is implemented directly using source code of
  [Named Data Networking Forwarding Daemon (NFD)](http://named-data.net/doc/NFD/)

  Based on version `0.7.0`

- Allows [simulation of real applications](http://ndnsim.net/guide-to-simulate-real-apps.html)
  written against ndn-cxx library

- Requires a modified version of NS-3 based on version `ns-3.30.1`

[ndnSIM documentation](http://ndnsim.net)
---------------------------------------------

For more information, including downloading and compilation instruction, please refer to
http://ndnsim.net or documentation in `docs/` folder.
