# One query at a time · 逐步查詢

Each step proposes one source or stops with an action, reason code and evidence references. A trusted request anchor is useful for comparison. It never replaces the event. A complete, fresh attachment matching the fixture counts as a free verified source. Validation itself is assumed free. Each successful read, refusal, missing response or timeout costs the listed price.

| Source | T1 | T2 | T3 | Assumed chance of blocking resolution |
|---|---:|---:|---:|---|
| Event E | 1 | 2 | 5 | 8% |
| Snapshot S | 2 | 5 | 1 | 50% on first read, 5% after timeout |
| Policy P | 5 | 1 | 2 | 24% |

The first snapshot read can also time out temporarily (20%) or succeed (30%). One further snapshot read is allowed after that timeout. A second timeout ends investigation without a business conclusion. A permanent blocker warrants deferral. Otherwise all three compatible records are mandatory for closure, replay or conditional retry eligibility. The model can make at most four reads and one final decision.

For each allowed choice, the solver adds the price to the probability-weighted best remaining cost for each outcome. Once a blocker is certain, the remaining cost is zero. The model sees prices and probabilities, never the future script. The comparison uses paired stress cases, so the empirical frequencies can differ from the prior.

## Two decisions worth inspecting

- Incident 93166 under T1 had two snapshot timeouts. The model read S → E → P → S for 10 points. Cheapest-first read E → S → S for 5. Both deferred.
- Incident 40494 under T2 returned a permanent denial. The model read P → S for 6 points. Cheapest-first read P → E → S for 8. Both deferred.

The savings gate requires every raw recommendation to be supported, total points below both full and cheapest-first in each repeat, and at least three of four scenario families with no increase against either control. Only pricing and conflict met the category criterion. Simulated faults and missing records cost more.

## Archive integrity

Run the [offline verifier](../replay.py) from the repository root. The experimental scripts preserve their original working-directory layout in temporary storage. The [manifest](archive.json) records original line endings and SHA-256 digests. Only the digest of the internal planning memo is distributed. Its contents cannot be validated from this archive. The verifier recomputes the recorded revision from the public inputs and that digest before invoking the original scoring code. The archive is for replay. The model runner requires an isolated live workspace and is excluded from the offline commands.

## 中文摘要

查詢前先比對預附證據，驗證成本假設為零。每項讀取都計費，快照首查逾時只准再查一次。再度逾時代表本輪無法查清，不能推論請求未生效。三證齊備才可建議結案、回放或退避後重試。

列印設定 #93166 在價目一兩度逾時。AI 先查快照，再補事件與規則，重查快照後花 10 點。便宜優先只花 5 點。表單發布 #40494 在價目二遇永久拒絕，AI 查完規則後直接查快照，花 6 點，比便宜優先少 2 點。四類情境中，查詢成本與證據矛盾兩類符合分項門檻，工具故障與證據缺漏兩類超出便宜優先的成本。

[封存清單 (archive.json)](archive.json) 保留原始換行格式及雜湊。私人規劃紀錄只保留雜湊，公開版無法獨立驗證該文件內容。請從專案根目錄使用[離線驗收程式 (replay.py)](../replay.py)，在暫存目錄還原封存時的資料夾及格式後重算。
