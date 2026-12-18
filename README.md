# 亞大校園二手書平台

文青風格的校園二手書媒合網站（FastAPI + SQLite + HTML/CSS/JS）。

## 功能
- 公開瀏覽、搜尋出售中的書籍
- 任何人可註冊會員；會員可刊登書籍、留言
- 賣家只能管理自己刊登的書籍
- 只有該書賣家能標記「已售出」或刪除自己的書籍
- 圖片上傳、留言列表、我的賣場
- 手機/桌面自適應

## 本機執行
需要 Python 3.11+
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```
設定環境變數 `SECRET_KEY`（正式環境務必使用長且隨機的值），再啟動：
```bash
# macOS/Linux
export SECRET_KEY="請換成至少32字元的隨機密鑰"
# Windows PowerShell
$env:SECRET_KEY="請換成至少32字元的隨機密鑰"
uvicorn main:app --reload
```
瀏覽 http://127.0.0.1:8000

## 部署公開網址
專案附 `Dockerfile`，可部署到支援 Docker 與持久化磁碟的主機。
**重要：SQLite 與上傳圖片需要持久化磁碟**，否則免費主機重新部署/休眠可能清空資料。
部署時設定：
- `SECRET_KEY`：至少 32 字元的隨機密鑰
- `DATA_DIR=/data`：掛載持久化磁碟至 `/data`
- `PORT`：主機通常會自動提供
- 啟動命令：`uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}`
- 持久化目錄：`/data`
將平台網址分享給任何人即可公開瀏覽與註冊。

## 上線前必做
1. 使用正式 HTTPS 網址。
2. 設定強密碼與 `SECRET_KEY`，不要把密鑰提交到 Git。
3. 設定備份（資料庫與 uploads）。
4. 加上寄信驗證、檢舉/管理機制與垃圾留言防護。
5. 若要大量公開使用，建議改用 PostgreSQL、物件儲存及速率限制。

目前版本是可運行的 MVP。公開部署需要你自己的主機/雲端帳號與持久化儲存設定；本套件不會自動替你建立第三方帳號或公開網址。
