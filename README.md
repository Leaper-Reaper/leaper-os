# Leaper OS

複数のAIに「構造化・提案・安全確認」を分担させる、小さなPythonの骨格です。
AIは異議を出して処理を止められますが、承認はできません。承認するのは人間です。
人間のためだけでなく、AIのためのOSでもあるつもりで作っています。

本物の各社APIでは未検証の研究用プロトタイプです。
無料で使えます。対価は求めません。

## 必要なもの
Python 3.10 以上。外部ライブラリは不要です。以下はこのフォルダの直下で実行します。

## 無料で試す（コピペ中継）
    python -m leaper_os.connect providers.manual.json "やりたいこと"

表示された文章をAIのチャットに貼り、返答を戻して `END` だけの行を入れます。3回で終わります。
役ごとに別のAIを使えます。

## APIで自動化
1. `providers.api.example.json` を `providers.json` にコピーし、`model` にモデル名を書きます。
2. 使うサービスの鍵を環境変数に入れます（ファイルに書かないでください）。
   `OPENAI_API_KEY` / `GEMINI_API_KEY` / `XAI_API_KEY` / `ANTHROPIC_API_KEY`
3. `python -m leaper_os.connect providers.json "やりたいこと"`

`service` の既定は openai / gemini / grok / claude / ollama です。
その他の OpenAI互換サービスは `base_url`、`model`、`key_env` を指定します。
APIの利用には料金がかかる場合があります。

## テスト
    python -m unittest discover -s tests -v

## 限界
- 本物の各社APIには接続して確認していません（localhost の偽APIで確認）。
- 外部サービスとコピペ中継には、sensitive の依頼を送りません（FAILED で止まります）。
- 機密の判定は語句の一致だけです。前段のAIの返答は、次の役のサービスにも送られます。
- 監査ログは `logs/audit.jsonl` です。承認待ちは終了すると消えます。
- 承認の操作が人間のものかは確かめません。
