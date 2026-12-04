# Impeccable導入記録

実施日: 2026-12-04。本人の「進めてください」という導入承認に基づく。

## 導入先と取得元

- Windows版Codexのユーザー共通Skillとして `C:/Users/堀祥吾/.codex/skills/impeccable` に導入。
- OpenAI同梱のskill-installerを使用し、公式リポジトリ `pbakaus/impeccable` の `.agents/skills/impeccable` を取得。
- 固定した取得リビジョン：`c3f11b6c3eb7b1476aba3220d0cf45d2fa76aeb5`。
- Skillのメタデータ版：`4.13.1`。
- Windows x64の実行エンジン：`0.1.35`。公式GitHub Releaseから取得し、同梱のチェックサム一覧とSHA256一致を確認後、Skill内のscripts/bin/windows-x64へ配置。
- 検証したSHA256：`e1c43dcb3affab0c6a06e37ecdba4a81f10f05b904ae918164636542901e1bd8`。

Windows側に通常のnpm／npxが見つからなかったため、システムのNode.js追加やPATH変更はせず、Skillの直接導入と自己完結型エンジンを使用した。Skillのランチャーも同梱されている。

## 動作確認とプロジェクト初期設定

Windows版エンジンのcontextを、poker2のUNCパスを作業ディレクトリーにして実行し、正しいprojectRootとrepoRootを解決できることを確認した。一般的な構成でないwebディレクトリーを自動認識しなかったため、製品の前提は実際のコードと既存docsから確認した。

これまでの本人の依頼、試遊時の指摘、導入承認を使って、ルートにPRODUCT.mdを作成。未決定の機能を未決定として残し、既存の配色や書体を新たに変更するDESIGN.mdは作成していない。UIやゲームロジックも、この導入作業では変更しない。

Impeccableの利用状況送信は公式のtelemetry offで無効化した。これに伴い、カタログ世界の取得と自動更新確認も無効になる。手動のSkill利用、既存画面の整理・批評などに使う想定。ログイン、アカウント作成、API設定、支払いは行っていない。

## 使い方

Codexを再読み込みして、次のターン以降に `$impeccable` を指定する。既存画面なら、たとえば次のように依頼する。

```text
$impeccable critique 対戦画面で行動と金額が追いやすいかレビューしてください
```

```text
$impeccable distill 不要な文言と装飾を減らし、卓と操作を優先してください
```

自動チェックのフックとライブ編集は未設定。必要になった段階で別途設定する。コマンド例はCodexのチャット内で使うもので、PowerShellへ直接貼るものではない。

## 参照

- https://github.com/pbakaus/impeccable
- https://impeccable.style/tutorials/getting-started/
