# secure-ai-dev-team-1

研修用の架空システム向け社員検索関数の案です。

## 機能

- サーバーが認証済み社員IDから所属部署を特定する
- 橄検索は氏名の部分一致
- 検索結果は氏名と業務用メールのみ
- 件数は1〜100件
- 不正入力・検索0件・認可不可・障害を区別する
- 個人を識別できる検索語はログに残さない

## スキーマ前提

```sql
CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    full_name TEXT NOT NULL,
    business_email TEXT NOT NULL
);
```

## テスト

```bash
python -m pytest
```
