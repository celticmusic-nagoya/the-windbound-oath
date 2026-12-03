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

## Staged seven-preview intake (2026-12-01)

The director authorized public preview Ogg only. The seven tagged Oggs below are selected from the 13-track public candidate archive and matched to exact source production Oggs and decoded PCM. CC0 and CC BY 4.0 sources with attribution and modifications in `CREDITS-D09-D18.txt` (3136 bytes, SHA-256 `fcde91a1e4b1f820cb9067e0854bc579dc1d708a4cbb42d7f6236a6ee0ea6787`). Intake package SHA-256 `888f5f5de98c1f3df5bc2542978a57d3a9286c27ca514fee1c0587df54b63a2f`. No raw recordings or editable sources. Do not open/merge the PR until the seven exact files and credit file exist; the browser smoke verifies all nine Oggs, bytes/SHA, duration/loop, visible credits, and existing negative tests. Formal adoption and independent listening remain NOT_RUN.

| File | Bytes | SHA-256 |
|---|---:|---|
| D09-The-Silver-Grove.ogg | 1282005 | 3685d411ca9f7ce9a8c74751dca65731df5a0403d3c1337452ca2258848f3628 |
| D11-The-Oath-at-Dawn.ogg | 1596878 | 56a310071de84c8ebf321856267bf6a03a0289de16bcf0da1aeff80d8869ad32 |
| D14-Beneath-the-Hollow.ogg | 1745804 | 14b1230be97919a2a2cf3a26d627769e64b0c1426ccb3e50cfffdd09f702aff2 |
| D15-The-Broken-Crown.ogg | 1042571 | 1f0d91bc621f19b04add457e4bb5582ceb9df2b02e4a3b262a723198747c6a0d |
| D16-After-the-Storm.ogg | 548470 | f9c4a3ffe63a688a052bd3109697b2d0c6fd8164bdd609e1ebe4f79c41204c31 |
| D17-The-Parting-Path.ogg | 1550332 | c6ab70d19f2b47671e95c66bd37bd7dcf8fb234811a5e69c2d936c6d55db6255 |
| D18-The-Road-Home.ogg | 1820947 | 179458b30410cca568e37a4763f47e53490c3c402ae15a9869c68a63e5d8544c |

## Artist correction (2026-12-01)

Director decision #706 comment 7298636486 supersedes earlier artist wording: **by Yuki Vael**; artist/album artist Yuki Vael. The preceding intake table and credits hash are historical original-source pins at main f1b39898. Current public derivatives use verified stream-copy metadata changes only, exact decoded f32le equality, no re-encoding or changed rights. Original A01/A02 comparison bytes retained, dedicated tagged copies for direct playback. No additional track approved. Current credits SHA-256: 238108e5dd70418d455eaa3b20213b1d0afdc0d98f2e82bc81b8f7e79ca5e356 (3376 bytes).

| Source | Current public file | Bytes | SHA-256 | Decoded f32le SHA-256 |
|---|---|---:|---|---|
| rilde-a01.ogg | rilde-a01-vael.ogg | 408480 | 52cd205c94864f570ba4b338102dbf818b356e38df1e696efbca20992fc5d82c | 40e950bd4d4bc1850a72f42e7c5b130443675e0c4f6556e2b8007c26f4d07ee1 |
| rilde-a02.ogg | rilde-a02-vael.ogg | 356478 | 8508922fea01543cd3051105d4e8ef4918b129b7dec3b806e9c05a38a4aec0b1 | b9182f90716fe97406492982743649fd03a010019ad70f39bc9099347f4fbbc5 |
| D09-The-Silver-Grove.ogg | D09-The-Silver-Grove.ogg | 1282018 | 4b3714d1e36335209ac2469248560b3df0e14c02f4ddca935dac2a1825f95beb | b6e436f73c1b7e8d19847ea451dec33da8b84b8eabd4f4cec08d56c78778a00c |
| D11-The-Oath-at-Dawn.ogg | D11-The-Oath-at-Dawn.ogg | 1596892 | 1e3b4f958140cb2d2b58dcc3f9e00a0c449df5999bc9bd92a3625da985b45406 | 44e08a8a11dcf9f7a4b20ea494942b1010282e2a781ee6b12b8ae9e45e01d99a |
| D14-Beneath-the-Hollow.ogg | D14-Beneath-the-Hollow.ogg | 1745817 | eb90bbd52cdfc2629d8a1930bbbb0e439ff4a95e119ea3359a8700ca0c973534 | 74d9a4b5d8c2b8568880d4909040523d747c7a89e8eb853fe43f921d8ff2ce2f |
| D15-The-Broken-Crown.ogg | D15-The-Broken-Crown.ogg | 1042585 | ff787fac124f8294640e029366ee22210da0c9b5a3e1389e57d19a023fb2aa8b | 564c0d6547336d2d5f3b53633d2a3ef782bf735f70596ec136f52d57491533b0 |
| D16-After-the-Storm.ogg | D16-After-the-Storm.ogg | 548484 | 9269f0b0aebe74b8c73a2c8de8fbfb90fca601dd07529e8f1dfa86ba8ed0aa97 | 8979bee8a4218c380caa564fdef61f9f3eff8fbafb57ab0bd59b223a3995befc |
| D17-The-Parting-Path.ogg | D17-The-Parting-Path.ogg | 1550346 | 842d07085f71779ef229eedf3239882ff307393b5f3faffe6eea52a1822717dc | d5c0339705badec07edae233d1c04b144d206be1e6625b0046e7c0e2c8a18d57 |
| D18-The-Road-Home.ogg | D18-The-Road-Home.ogg | 1820961 | 41bf45be2ef16763bee729085e26653e765542be1fca0c9a24ebf98d27884d79 | c51772914743a8f7da85e5b97e76dcf3699e239e27a42e2190c102313422aeb4 |

## D12 individual redistribution review (2026-12-01)

Director explicitly authorized publication of all rights-cleared music previews. Exact D12 production archive SHA-256 `3c348f7f4bef701498fcbb8f76ecae271642dfc915d3e4c538ea78c2e131da03`, CRC PASS; original Ogg SHA-256 `01cbb0e7261707673a1c437c15819f207582652975d5f15fe7d19d6ee904832d` matches D19 archive and production original. All nine whistle recording SHA pins match Freesound downloaded archive SHA `9c0762200f33b0a9fdff4c66152a8838c8672c2f489e06d143cba2843ada7dd4` including per-recording CC0 notices; all nine cello source files/metadata and all 21 harp source files/metadata match exact production receipt. Cello CC0, harp CC BY 4.0, source attribution and modifications retained above. Prior tagged review SHA `e705cc525e823952a011eb0c707a225c2199a856a5c099aa189b18d0825143a7` matched existing approved transfer file. Ogg OpusTags-only edit, exact decoded f32le SHA `391c0b41d26327169856aa7dc3a60f2615001eef2dce23bb18365795c0984d86` unchanged, original audio packets preserved. New public file 1,870,956 bytes SHA `98434d6d146c706a25f71af1481540b29ad05274fbef0b6f23409cd1a3bfad94`, Git blob `5d3f6d9b6ddd8a2f61f789b700e62c5aa47c418e`. New shared credits 4236 bytes SHA `d2baed48bc053272faaa89cb5dba48467a8232a0c9f6d46c7707155f7706b3a2`. No raw sample, editable score, master or private archive publication. D10/D13 remain held: recovered drum recording matches production receipt, but independent distributor-original hash remains unverified. Independent listening and game binding not claimed.

## 2026-12-02 candidate review library (local import)

Director instruction: deliver each newly produced musical candidate for listening in Production Studio; formal adoption must precede publication on Yuki Vael. Studio review is not adoption or game binding. Ogg review only; private master, score, raw recordings, stems and editable originals stay protected. The existing rights-cleared direct-public preview pathway remains separate; never list missing direct Ogg bytes or change Yuki Vael before adoption.

Exact local pack `TWO-Studio-Review-20261202.zip` (29,022,413 bytes, SHA-256 `6928ecc6821f1c90c27b500ca0a13fa375d85568d13254d0cb00564464255f37`): 16 Ogg Opus candidates across D09 (3), D12 (6), D15 (6), D18 (1). All exact production pins (R06-B from original B.ogg manifest), full FFmpeg decode 48kHz stereo, ZIP CRC/18 entries and per-audio hashes verified; no re-encode. D15 R04 HOLD explicitly labeled. Import using existing opt-in local library, optional device storage, no network upload or automatic playback. Public direct catalog unchanged until authorized exact audio bytes can be transferred and verified. CI uses synthetic fixture only. Full Studio QA pending.

## 2026-12-03 — D18-R02-B Concert Harp Edition (rights-first Studio preview)

Original TWO arrangement, using only verified CC0 VCSL concert harp recordings (14 of 16 acquired; upstream c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e). [Acquisition and rights evidence](https://github.com/celticmusic-nagoya/the-windbound-oath/pull/717#issuecomment-7332349579). Rights preflight before production SHA-256 `b18c635b513a1074259da2406aa9e2a9f751cc2e6e77324ed87d5b713b0f9783`. The existing rights-cleared Ogg preview authorization applies, not formal adoption. Exact restored Ogg 3,149,520 bytes SHA-256 `94b9a920e90e43ea991f45544584417b7b8f670d02388216596633246d8b09a8`, Git blob `16371d72c85703fe95555a850ab3561dbfdc3b61`, 48 kHz stereo 108.290896 s, full strict FFmpeg decode PASS; no re-encode. Seven-part binreg inbox transfer; exact full Base64 readback at d18617083b620db5ed69be7d8e295a83ebab8319 matched locally verified bytes. Binreg receipt 20261202-ca0a4aa67604b059.json, QA PASS at 25f7a23c93861795dae8a615b366e7f7b65b36c2. Existing D18 and prior previews unchanged. Credits 4958 bytes SHA-256 `79915aa376230346673ed09f9519e768b46a2a7204005e3a95f9f0511ca2b02a`. No native originals, raw recordings, FLAC, score, or rights-uncleared candidate distributed. Browser regression and independent listening/review remain pending; no game binding or Yuki Vael release.
