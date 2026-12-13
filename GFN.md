# 在 GeForce NOW 上跑 Jasna

GeForce NOW 的雲端電腦不讓程式啟動 `nvidia-smi.exe`（會回「Access is denied」）。官方的 Jasna 靠它檢查驅動版本、列出顯示卡。照程式碼（`jasna/gui/system_checks.py`），它啟動不了時系統檢查會把驅動、GPU、CUDA 三項都判成失敗，命令列版會直接結束。

這個 fork 不改官方的 `jasna.exe`，改成提供一個補丁資料夾：

- `gfn\nvidia-smi.cmd` 代替被擋的 `nvidia-smi.exe`。它用補丁附的 Python 從顯示卡驅動的 `nvml.dll` 讀出一樣的資料，照 nvidia-smi 的格式印出來。
- `jasna-gfn.cmd` 把 `gfn` 資料夾放到 PATH 最前面，再啟動同一個資料夾裡的官方 `jasna.exe`。

官方版的 LTX、UNet 4x、SD 1.5 與授權都照常使用，補丁不碰模型與授權。

## 安裝

1. 下載官方 Jasna 的 Windows NVIDIA 版，解壓到 I 槽（例如 `I:\Jasna`）。路徑不能有中文。
2. 下載這個 fork 的 Releases 裡的 `jasna-gfn-patch-<版本>.zip`，解壓到同一個資料夾。解壓之後 `jasna-gfn.cmd` 要跟 `jasna.exe` 在同一層。
3. 每次都雙擊 `jasna-gfn.cmd` 開 Jasna，不要直接開 `jasna.exe`。

授權啟用時選「Rented or shared PC (works online)」（中文介面是「租用或共用的电脑（在线使用）」）。

## 已驗證與還沒驗證的

在開發機（RTX 4070 SUPER，驅動 610.62，nvidia-smi 沒被擋）驗證過：

- 補丁對 Jasna 會問的兩種查詢，印出來的 UUID、名稱、顯存總量與驅動版本跟 `nvidia-smi.exe` 相同。
- 照 `jasna-gfn.cmd` 設好 PATH 之後，Jasna 自己的找程式函式找到的是補丁的 `nvidia-smi.cmd`，讀顯示卡在狀態列給的 0.5 秒內完成。

還沒在 GeForce NOW 上實測。下面幾項要實測才知道：

- GeForce NOW 准不准啟動 `jasna.exe`、`tools\ffprobe.exe` 與補丁附的 `python.exe`。
- 每次串流換機器之後，TensorRT 引擎要不要重新準備（引擎放在 `model_weights`，裝在 I 槽就會留著）。
- 補丁每次回答要先開 cmd 再開 Python，開發機量到約 0.1 到 0.3 秒。I 槽讀得慢的話可能超過狀態列給的 0.5 秒，GPU 用量會顯示空白，不影響處理影片。

補丁沒處理的（使用者 2026-11-18 在 GeForce NOW 用 CMD 試過，`powershell.exe` 被擋）：

- App 內的「New version」原地更新用 PowerShell（`jasna/updater.py`），所以應該會失敗，還沒實測。要更新就照官方說明解壓到新資料夾，再把 `model_weights` 搬過去，最後把補丁解壓進新資料夾。
- 系統報告裡的顯示卡段落用 PowerShell 讀（`jasna/system_report.py`），應該會是空的，還沒實測。不影響處理影片。

## 關掉補丁

設定環境變數 `JASNA_GFN_NVML=0` 之後，補丁的 `nvidia-smi.cmd` 不讀顯示卡，結束代碼是 1，跟 nvidia-smi 被擋的情況一樣。直接開 `jasna.exe` 就完全不經過補丁。

## 自己打包補丁

```cmd
py gfn\build_patch.py
```

腳本會下載 python.org 的 Python 3.13.17 embeddable 版並核對 SHA-256，組好補丁後在這台電腦跑一次 `nvidia-smi.cmd`，最後寫出 `gfn\.cache\jasna-gfn-patch-<版本>.zip`。跑的那台要有 NVIDIA 顯示卡。

測試：

```cmd
py -m pytest gfn\tests
```
