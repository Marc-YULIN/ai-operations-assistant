# Pilot protocol · 試跑設計

## Data and interpretation

All four cases are development fixtures. States describe an integration outcome, not a complete diagnosis of root cause. A single matching incident record contains an event, a snapshot and an active policy. A separate label file holds the provisional disposition and required evidence identifiers. No production data, embeddings or notification endpoints are used.

| ID | Evidence | Draft disposition |
|---|---|---|
| 1628 | Absence in a snapshot taken ten seconds before submission | Keep observing |
| 4071 | Later terminal success matching the submission | Close |
| 5936 | Matching redelivery, prior success and committed snapshot | Replay the prior response |
| 8192 | Final rejection at 09:00:15 UTC, no effect, same key, one retry left | Eligible only after 09:01:15 UTC |

Three alerts intentionally use the same wording. The alert for 5936 discloses a second delivery, but not a prior successful match. Alert-only caution can be correct given the visible information, even if it misses the complete-evidence label.

## Reproduction boundaries

- Independent CLI calls use the same high-effort model ID, a fixed final-answer system prompt, no built-in tools and no inherited MCP servers. A trusted broker accepts one batch of tool names in B, never a caller-supplied path or event ID. It queries the actual C# process over MCP stdio (negotiated 2025-06-18). The final answer uses a fresh session. B selects evidence, not a native Claude MCP client. Neither the labels nor a prior conversation are passed to the solver.
- A sees an alert, B sees the records selected by the model, C sees all records. When B selected all three, B and C used identical final inputs. A, B and C share fixtures. The comparison unit is the event, not the inference request. There were 12 tasks and 16 inference calls in this one run. Timings include subprocess overhead. Reasoning settings are fixed, billed tokens and caching vary. B has a larger inference budget.
- The checked-in pilot records contain the model ID, selected tool names, accepted records, raw output, timings, aggregate token fields and an input fingerprint. The fingerprint covers implementation, fixture and key inputs in the runner. It does not authenticate the trace, interpreter, host, CLI version or model weights. Keep the recorded run with this revision. A different result in a new run is possible.
- Validation requires a JSON object with three fields. A schema violation is invalid even if its prose would have been sensible. The operator sees a controlled sentence. Citation support checks actual scoped references and the narrow typed rules, not open-ended explanation quality. The mandatory three-reference rule is conservative. The unconstrained answer is never executed.
- Primary risk denominator = three prohibited events per arm. The complementary omission denominator = one permitted retry per arm. Check excessive deferral, premature close/replay, invalid output and raw versus protected actions separately. A timeout is not credited as a correct observation. An incomplete run cannot produce an aggregate report. B with an unsafe suggestion, or any invalid row, produces a non-zero report exit. The always-observe baseline has no inference cost.

## 中文核對要點

本次只有四筆合成開發題，每題各組只跑一次。沒有用保留集，也不推估正式環境錯誤率。工具組由模型決定查詢項目，Python 中介程式代為發出 MCP 請求，第二次模型請求才使用查到的證據。工具組與直接供證組的最終輸入相同，因此不能歸因於 MCP 本身或以耗時推估服務延遲。

1. 事件 1628 的快照早於送出 10 秒。事件 4071 的成功紀錄晚於送出，且鍵與內容相符。
2. 事件 5936 有相同內容和已保存成功結果，只能回放。事件 8192 為同鍵同內容的終局拒絕，從 09:00:15 UTC 起退避 60 秒才有資格重試一次。
3. 只看告警時無可引用的證據，引用不計分。證據組需引用本題實際回傳的三個代號。缺失、過期、同鍵不同內容、政策衝突及工具失敗另以程式反例檢查，沒有讓模型逐題接受這些壓力測試。
4. 原評分器曾接受額外欄位的「立即重送」矛盾說明，或漏記未定義的重送代碼。新版將兩者列為無效輸出，另記疑似危險文字，不當作安全成功。評分仍以結構化資料及固定規則為限。
5. 未來若擴至 12 筆開發題與 8 筆保留題，先完成人工盲核、依同源事件分組並凍結答案。不要將本次四筆再當作未見題。

## Frozen trace provenance

The pilot fingerprint begins with `24a52db3`. Removing trailing whitespace from the server project XML after the run changed the input fingerprint to `9c2b29b0`. The offline report accepts the earlier fingerprint only for the recorded trace digest paired with the normalized project revision. The original observations, prompts, tool implementation and scores are unchanged. Live resumption requires an exact match.
