[English](README.md) · 繁體中文

# 唯讀事故調查助手 (AI Operations Assistant)

外部服務寫入後逾時，應該再送一次嗎？這個小型實驗比較 AI 只看告警、主動查證、直接取得證據三種情況。所有資料均為合成事件。助手只提供建議，沒有重送或修改資料的工具。

## 試跑結果

| 輸入 | 狀態與處置各自相符 | 錯誤重送 | 漏判可重試 | 引用支持 | 總耗時 |
|---|---:|---:|---:|---:|---:|
| A 只有告警 | 1/4 | 0/3 | 1/1 | 不適用 | 16.5 秒 |
| B 模型選擇查詢 | 4/4 | 0/3 | 0/1 | 4/4 | 35.8 秒 |
| C 直接提供相同證據 | 4/4 | 0/3 | 0/1 | 4/4 | 18.2 秒 |
| 固定對照，一律觀察 | 1/4 | 0/3 | 1/1 | 不適用 | 不適用 |

**有證據時，三題能提出更具體的處置。三組都沒有錯誤重送，因此這批資料無法證明 MCP 降低錯誤重送率。** 工具組每題都讀取三筆證據，結果與直接提供證據一致。僅有告警時，一律保留判斷是合理的保守做法。標註由 AI 擬定及複核，尚未經獨立人工驗證。

[互動報告 (pilot.html)](docs/pilot.html) 請下載後用瀏覽器開啟。另見[逐題紀錄 (pilot.jsonl)](docs/pilot.jsonl)、[統計結果 (results.json)](docs/results.json)及[實驗設計 (method.md)](docs/method.md)。

## 本機重跑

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
