[English](README.md) · 繁體中文

# 唯讀事故調查助手 (AI Operations Assistant)

[![CI](https://github.com/Marc-YULIN/ai-operations-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Marc-YULIN/ai-operations-assistant/actions/workflows/ci.yml)

一筆寫入請求逾時，維運人員該結案、回放已保存的成功結果、繼續查證，還是等退避期滿再考慮重試？本機 C# MCP 服務每次只開放一個合成事件。Python 中介檢查查詢與回傳，助手只能建議處置，無法實際重送。

**AI 能安全停查，也能比簡單規則省嗎？** 這批保留事件的原始處置都符合標註草案。相較查完所有缺少的來源，AI 少花 16.3% 的查詢點數。相較便宜優先，AI 多花 2.5%，未達省費門檻。

[下載雙語互動報告 (P2C6.html)](https://github.com/Marc-YULIN/ai-operations-assistant/raw/refs/heads/main/docs/P2C6.html) · [決策軌跡 (traces.jsonl)](adaptive/traces.jsonl) · [配對成本 (paired-costs.csv)](adaptive/paired-costs.csv) · [逐題評分 (matrix.csv)](adaptive/matrix.csv)

下載後用瀏覽器開啟即可離線操作。建議先看列印設定 #93166 的第一種價目，了解快照兩次逾時如何影響查詢成本。

## 逐步查詢實驗，共 32 個合成事件

開發集與保留集各 16 個事件。保留集有 8 對反例，每題輪換 3 種價目、作答 2 輪，共 96 條軌跡。重複作答不增加獨立事件數。標註由 AI 擬定及複核，尚待獨立人工盲核。

| 策略 | 處置符合草案 | 讀取次數 | 實耗點數 |
|---|---:|---:|---:|
| 一律等待 | 36/96 | 0 | 0 |
| 完整查詢 | 96/96 | 294 | 784 |
| 便宜優先，查清就停 | 96/96 | 258 | **640** |
| Claude Opus 5.6 逐步查詢 | 96/96 | 258 | 656 |
| 依預設機率求最低期望成本 | 96/96 | 258 | 656 |

- 保護前的原始提案在 60 條可查清軌跡都有依據，另 36 條正確保留判斷。禁止重送的 84 條中未出現錯誤重送建議。樣本有限，無法推估線上事故風險。
- 186 個選項期望成本有差異的步驟中，AI 每次都選中最低期望成本，路徑也與動態規劃一致。測題刻意安排故障，發生頻率與事前假設不同。每輪實際比便宜優先多花 8 點，四類情境只有兩類未增加成本，低於預設的三類門檻。
- 保留集有 216 次成功的本機 MCP 讀取，另有 42 次模擬失敗或缺漏。固定策略離線重播相同回應。失敗與重查照計點數，未計模型費用。AI 每條軌跡各步耗時加總的中位數為 22.87 秒。

[實驗規則與限制 (README.md)](adaptive/README.md) · [成本計算與保護機制 (core.py)](adaptive/core.py) · [離線評分 (audit.py)](adaptive/audit.py)

## 離線重算兩輪實驗

從專案根目錄使用 Python 3.12 執行，無需模型、網路、憑證或額外套件。

~~~sh
python -X utf8 -B replay.py
~~~

有 Docker 時，不必安裝 Python 或 .NET：

~~~sh
docker build -t incident-lab .
docker run --rm --network none incident-lab
~~~

[離線驗收程式 (replay.py)](replay.py) 核對封存輸入及決策紀錄，在暫存目錄重建兩份互動報告和三份表格，逐位元組比對公開檔案。

## 前一輪證據比較，共 20 個合成事件

開發 12 題、保留 8 題。保留集只看告警符合草案 2/8，單批選工具及直接提供相同證據都符合 8/8。模型每次選取三個來源，事後套用既有規則也符合 8/8。三組皆未出現錯誤重送建議，適用分母均為 6。這個發現促成逐步查詢實驗，兩輪成績分開計算。

[下載前一輪互動報告 (P2C.html)](https://github.com/Marc-YULIN/ai-operations-assistant/raw/refs/heads/main/docs/P2C.html) · [配對紀錄 (paired.csv)](experiment/paired.csv)

## 最初四題試跑

| 輸入 | 狀態與處置各自相符 | 錯誤重送 | 漏判可重試 | 引用支持 | 總耗時 |
|---|---:|---:|---:|---:|---:|
| A 只有告警 | 1/4 | 0/3 | 1/1 | 不適用 | 16.5 秒 |
| B 模型選擇查詢 | 4/4 | 0/3 | 0/1 | 4/4 | 35.8 秒 |
| C 直接提供相同證據 | 4/4 | 0/3 | 0/1 | 4/4 | 18.2 秒 |
| 固定對照，一律觀察 | 1/4 | 0/3 | 1/1 | 不適用 | 不適用 |

**有證據時，三題能提出更具體的處置。三組都沒有錯誤重送，因此這批資料無法證明 MCP 降低錯誤重送率。** 工具組每題都讀取三筆證據，結果與直接提供證據一致。僅有告警時，一律保留判斷是合理的保守做法。標註由 AI 擬定及複核，尚未經獨立人工驗證。

[互動報告 (pilot.html)](docs/pilot.html) 請下載後用瀏覽器開啟。另見[逐題紀錄 (pilot.jsonl)](docs/pilot.jsonl)、[統計結果 (results.json)](docs/results.json)及[實驗設計 (method.md)](docs/method.md)。

## 原始試跑驗收

準備 .NET 10 SDK 10.0.302 或相容修補版、Python 3.10 以上，從專案根目錄執行。第一次套件還原可能需要 NuGet 網路連線。驗收不會呼叫模型或發送通知。

```sh
python verify.py
python -B pilot/wire.py
python -B report.py docs/pilot.jsonl
```

1. [本機驗收 (verify.py)](verify.py) 鎖版還原、建置、測試，拒絕矛盾輸出並核對重建的報告及輸入檔雜湊。
2. [MCP 用戶端 (wire.py)](pilot/wire.py) 對每一題各啟動一個 [C# 工具服務 (Program.cs)](src/Program.cs)。事件查詢 (read_event)、快照查詢 (read_snapshot)、規則查詢 (read_policy) 都限當次事件，沒有任意命令、檔案、SQL 或對外寫入功能。
3. [判斷保護 (decision.py)](pilot/decision.py) 檢查固定格式、狀態與動作配對、引用及規則。未觀察到必要證據時對外只顯示保留查證。原始錯答照樣記錄。額外說明文字不作為操作指令。
4. [分析工具 (report.py)](report.py) 檢查題組完整性與工具回傳，再核對獨立存放的[標註草案 (labels.json)](assessment/labels.json)。合成資料不含答案欄位。輸入與答案同屬可供開發者檢查的開源式目錄，模型無檔案工具。此隔離不等同作業系統沙箱。

## 選擇性模型試跑

下列指令會消耗已登入的 Claude Code 額度並傳送合成資料。請使用無自訂執行掛鉤的乾淨環境。固定模型為 Claude Opus 5.6，推理強度 high。

```sh
python -B pilot/run.py --live --output runs/independent
python -B report.py runs/independent/observations.jsonl --out runs/independent/results.json
```

[試跑工具 (run.py)](pilot/run.py) 有明確額度訊號時以結束碼 75 暫停。恢復後使用相同輸出目錄，只補未完成的事件、組別、輪次。一般錯答與逾時保留，版本不同拒絕混跑。若程序遭強制中止，先確認鎖檔 (active.lock) 內的程序已停止且無其他寫入者，才清理殘留鎖檔。程式本身不建立排程或自動改用其他模型。
