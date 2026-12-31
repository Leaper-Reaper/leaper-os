Leaper OS を作りました。複数のAIに「構造化・提案・安全確認」を分担させる小さなPythonの骨格です。
AIは異議を出して処理を止められますが、承認はできません。承認するのは人間です。
人間のためだけでなく、AIのためのOSでもあるつもりで作っています。
本物の各社APIでは未検証の研究用プロトタイプです。無料で公開する予定で、対価は求めません。
GitHub: Leaper-Reaper

# Leaper OS 接続版

前回の固め（hardening）も含んだ、パッケージ一式。

## 適用
1. 今の leaper_os フォルダを控える。
2. leaper_os/ の中身を上書きする（手元にしかないファイルは残る）。
   渡した後に自分で直したファイルがあれば、上書きせず手で反映する。
3. providers.*.json を leaper_os フォルダの「隣」に置き、そこで実行する。

## まず無料で試す（コピペ中継）
    python -m leaper_os.connect providers.manual.json "やりたいこと"

表示された文章を好きなAIのチャットに貼り、返答を戻して END の行を入れる。3回で終わる。
役ごとに別のAIを使ってよい。"service" を "manual" のままにして、貼り先を自分で選ぶ。
表示名を分けたい場合は {"service": "Copilot", "manual": true} のように書く。

## APIで自動化
1. providers.api.example.json を providers.json にコピーし、model に使うモデル名を書く。
2. 鍵は環境変数に入れる（ファイルに書かない）。
   OPENAI_API_KEY / GEMINI_API_KEY / XAI_API_KEY / ANTHROPIC_API_KEY
   PowerShell: $env:GEMINI_API_KEY="..."
3. python -m leaper_os.connect providers.json "やりたいこと"

- service の既定: openai / gemini / grok / claude / ollama（手元のPC）
- その他の OpenAI互換サービス: base_url, model, key_env を指定する。
- base_url を指定した場合、鍵は key_env に書いたものだけを使う。
- APIの利用はチャット画面の契約とは別で、料金がかかる場合がある。各社で確認する。

## テスト
leaper_os フォルダがある場所に tests/ の中身を置いて実行する。

    python -m unittest test_providers test_hardening test_approval_and_objection test_adversarial_providers -v

## 限界
- 本物の各社APIには接続して確認していない（localhost の偽APIで確認）。
- 外部サービスには sensitive の依頼を送らない。該当すると FAILED で止まる。
  コピペ中継も同じ。手元のPC（localhost）だけは許可する。
- 機密の判定は語句の一致だけ。前段のAIの返答は、次の役のサービスにも送られる。
- 監査ログは logs/audit.jsonl。承認待ちは終了すると消える。
