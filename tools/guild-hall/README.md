# Guild Hall offline QA

Run the synthetic transport and display-contract fixtures on Node.js 22.13 or later.

```sh
node --permission --allow-fs-read=. offline.test.mjs
```

Serve this directory through a local static server and open `index.html` to inspect the three sample run states. The panel consumes two enumerated display fields and rejects additional fields. The browser policy disallows network requests from the panel.

The state-machine fixtures exercise registration, failure and recovery against an injected fake API. The proposed Actions job uses a standard Linux runner, read-only checkout, no dependency install and a three-minute limit. Its path filter and per-PR cancellation keep unrelated and superseded runs out of the queue.
