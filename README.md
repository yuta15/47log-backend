# 47log-backend

47log のバックエンドリポジトリです。

## 開発用コマンド

コミット前は`make check`で検証します。pre-commitも同じ項目を実行します。

| コマンド | 説明 |
| --- | --- |
| `make check` | lint・整形・型・依存・複雑度・単体テストを検証 |
| `make lint` / `make lint-fix` | Ruffのlint / 自動修正 |
| `make format` / `make format-check` | 整形 / 整形チェック |
| `make typecheck` | Pyrightの型チェック |
| `make imports` | importの依存ルールを検証 |
| `make complexity` | 循環的複雑度10超を検出 |
| `make test` | 単体テストとカバレッジ計測 |
| `make test-integration` | 統合テスト（DynamoDB Localの起動が必要） |

## ローカル DynamoDB

| コマンド | 説明 |
| --- | --- |
| `make dynamodb-up` | 起動・テーブル初期化 |
| `make dynamodb-down` | 停止・データ削除 |

## AWS開発環境

| コマンド | 説明 |
| --- | --- |
| `make develop` | Terraform apply（自動承認） |
| `make develop-destroy` | Terraform destroy（自動承認） |
| `make develop-deploy` | イメージのビルド・ECRへpush・Lambda更新 |

設定と手順は[開発環境のREADME](terraform/development/README.md)を参照してください。

## 訪問記録 API

API Gateway HTTP API（payload v2）で検証済みの Cognito アクセストークンが必要です。登録済みかつ有効なユーザーだけが、自分の訪問記録を読み書きできます。ユーザー ID をリクエストの本文やクエリには指定しません。

| メソッド | パス | 本文 | 成功時 |
| --- | --- | --- | --- |
| GET | `/visits` | なし | 200 `{"visits":[...]}` |
| POST | `/visits` | `{"prefectureId":13}`（1〜47 の整数） | 201 作成した訪問記録 |

記録は `visitId`（UUIDv7）、`prefectureId`、`createdAt`（ISO 8601）を返します。訪問テーブルは `VISIT_TABLE_NAME`、ユーザーテーブルは `USERS_TABLE_NAME` で設定します。既存の開発用 Terraform は両方を設定済みです。DynamoDB Local 上で登録後の読み出しを検証するには `make dynamodb-up` の後に `make test-integration` を実行します。
