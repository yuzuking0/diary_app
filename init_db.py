import os
import sqlite3

# このファイルと同じフォルダに diary.db を作る（実行場所に左右されない）
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diary.db')

# データベースファイルに接続（存在しなければ作成される）
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# テーブルを作成
cursor.execute('''
    CREATE TABLE IF NOT EXISTS diaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
''')

# 変更を保存
conn.commit()
# 接続を閉じる
conn.close()

print("データベースの初期化が完了しました！")
