# Studio music preview authorization — 2026-12-01

Director approved public delivery of produced **Ogg review audio only** in Studio on 2026-12-01. This does not adopt a recording, bind it to game runtime, or authorize publication of native scores, raw samples, lossless masters, private canon or protected archives.

Initial exact source candidates (original synthesized music, no external sample dependencies; #629 and #631 production receipts):

| File | Artifact | Size | SHA-256 |
|---|---|---:|---|
| rilde-a01.ogg | 15260444465 | 408435 | 00ffc1e7c44bb5b44549a1464f170965985a082229820cca3eefc483ef8f3136 |
| rilde-a02.ogg | 15261507321 | 356433 | 41769209ea7e6fd679c6c117de0834fc09d397c3cc991ec6bceb4cbc1e62bf52 |

Both exact ZIP and member hashes, CRC and local FFmpeg decode were verified on 2026-12-01. Prior Chromium playback/loop technical tests passed. Listening QA and formal adoption remain NOT_RUN / unadopted. Further C/D tracks require their own actual byte retrieval and redistribution-rights check before registration. No raw sample or native archive publication.

## Private D10 local library compatibility (not public distribution)

Original D10 review ZIP: 26,518,046 bytes, SHA-256 `968e64d3aae2744dfb574e6fe523143e8babf8b7a10337b134c06cc59a0db2af`. Repacked locally to ZIP_STORED solely for compatibility with the existing bounded parser: 26,528,792 bytes, SHA-256 `935faaccc8dc85431fb62e4b8179e4db3ff163af42ff78067a464a210f34e425`. All 22 Ogg members, catalog and README are byte-identical to source; ZIP CRC and individual catalog SHA/size/Ogg magic verified. Private package is not in GitHub, Actions or Pages. Only the pin is public. Select this exact local package once, optionally save on this device, then subsequent visits restore and reverify locally without selecting the ZIP. No automatic playback; shared devices should not save. This does not clear redistribution rights or adopt any track. CI uses synthetic fixtures only for private archive compatibility.
