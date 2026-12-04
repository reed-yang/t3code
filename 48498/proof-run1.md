### Scenario: A fork of a moved thread stays a thread of this machine

**Proven: the scenario fails on base `32b4ca1e3f` and passes on head `1d55ac14a0`.**

|  | Base `32b4ca1e3f` | Head `1d55ac14a0` |
| --- | --- | --- |
| Result | ❌ failed<br>ASSERTION_FAILED: expected {"move":"departed to Scenario as thread:import:2e44cd433c6ce0e02eaf7d2e75eca7f5","page":"/88d55213-b484-432a-8428-ea9709c7d0f0/thread:import:2e44cd433c6ce0e02eaf7d2e75eca7f5","send":"refused: This thread moved to Scenario. Continue it there."} to equal {"move":"none","page":"/4653d055-b910-48de-a4c1-e64d465ac9a7/fork-of-moved","send":"accepted"} | ✅ passed |
| source moved | ![Base 32b4ca1e3f: source moved](before-001-source-moved.png) | ![Head 1d55ac14a0: source moved](after-001-source-moved.png) |
| control fork replies | ![Base 32b4ca1e3f: control fork replies](before-002-control-fork-replies.png) | ![Head 1d55ac14a0: control fork replies](after-002-control-fork-replies.png) |
| moved fork opened | ![Base 32b4ca1e3f: moved fork opened](before-003-moved-fork-opened.png) | ![Head 1d55ac14a0: moved fork opened](after-003-moved-fork-opened.png) |
| failure | (automatic failure capture omitted: same page as moved fork opened) |  |
| moved fork replies |  | ![Head 1d55ac14a0: moved fork replies](after-004-moved-fork-replies.png) |
