import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, abort

app = Flask(__name__)

# init_db.py と同じ場所の diary.db を使う
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diary.db')


# データベース接続用の関数
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # 辞書のようにアクセスできる
    return conn


# 全カテゴリを取得する関数（sort='id' ならID昇順、それ以外は名前順）
def get_categories(sort='name'):
    order_by = 'id ASC' if sort == 'id' else 'name'
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'SELECT * FROM categories ORDER BY {order_by}')
    categories = cursor.fetchall()
    conn.close()
    return categories


# フォームの category_id を取り出す（空文字なら None = カテゴリなし）
def get_category_id_from_form():
    category_id = request.form.get('category_id')
    if category_id == '':
        category_id = None
    return category_id


# IDで日記を1件取得（カテゴリ名もJOINで取得・なければ404）
def get_diary_or_404(diary_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT diaries.*, categories.name AS category_name
        FROM diaries
        LEFT JOIN categories ON diaries.category_id = categories.id
        WHERE diaries.id = ?
    ''', (diary_id,))
    diary = cursor.fetchone()
    conn.close()
    if diary is None:
        abort(404)
    return diary


# カスタムフィルター：日付をフォーマット
@app.template_filter('format_date')
def format_date(date_string):
    dt = datetime.strptime(date_string, '%Y-%m-%d %H:%M:%S')
    return dt.strftime('%Y年%m月%d日 %H:%M')


# 一覧（検索・絞り込み付き）
@app.route('/')
def index():
    # 検索パラメータを取得
    keyword = request.args.get('keyword', '')
    year_month = request.args.get('year_month', '')
    category_filter = request.args.get('category_filter', '')

    conn = get_db_connection()
    cursor = conn.cursor()

    # 基本のSQL - LEFT JOINでカテゴリ名も取得（カテゴリなしの日記も表示される）
    sql = '''
        SELECT diaries.*, categories.name AS category_name
        FROM diaries
        LEFT JOIN categories ON diaries.category_id = categories.id
        WHERE 1=1
    '''
    params = []

    # キーワード検索
    if keyword:
        sql += ' AND (diaries.title LIKE ? OR diaries.content LIKE ?)'
        search_word = f'%{keyword}%'
        params.extend([search_word, search_word])

    # 年月絞り込み
    if year_month:
        sql += ' AND diaries.created_at LIKE ?'
        params.append(f'{year_month}%')

    # カテゴリ絞り込み
    if category_filter:
        sql += ' AND diaries.category_id = ?'
        params.append(category_filter)

    # 並び替え
    sql += ' ORDER BY diaries.created_at DESC'

    cursor.execute(sql, params)
    diaries = cursor.fetchall()
    conn.close()

    # カテゴリ一覧も取得
    categories = get_categories()

    return render_template('index.html',
                           diaries=diaries,
                           categories=categories,
                           keyword=keyword,
                           year_month=year_month,
                           category_filter=category_filter)


# 投稿
@app.route('/add', methods=['POST'])
def add_diary():
    title = request.form['title']
    content = request.form['content']
    category_id = get_category_id_from_form()
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO diaries (title, content, category_id, created_at)
        VALUES (?, ?, ?, ?)
    ''', (title, content, category_id, created_at))
    conn.commit()
    conn.close()

    return redirect(url_for('index'))


# 詳細
@app.route('/detail/<int:diary_id>')
def detail(diary_id):
    diary = get_diary_or_404(diary_id)
    return render_template('detail.html', diary=diary)


# 編集画面
@app.route('/edit/<int:diary_id>')
def edit(diary_id):
    diary = get_diary_or_404(diary_id)
    categories = get_categories()
    return render_template('edit.html', diary=diary, categories=categories)


# 更新
@app.route('/update/<int:diary_id>', methods=['POST'])
def update(diary_id):
    get_diary_or_404(diary_id)
    title = request.form['title']
    content = request.form['content']
    category_id = get_category_id_from_form()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE diaries
        SET title = ?, content = ?, category_id = ?
        WHERE id = ?
    ''', (title, content, category_id, diary_id))
    conn.commit()
    conn.close()

    return redirect(url_for('detail', diary_id=diary_id))


# 削除（リンクを開くだけで消えないよう POST のみ受け付ける）
@app.route('/delete/<int:diary_id>', methods=['POST'])
def delete(diary_id):
    get_diary_or_404(diary_id)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM diaries WHERE id = ?', (diary_id,))
    conn.commit()
    conn.close()

    return redirect(url_for('index'))


# カテゴリ管理ページ
@app.route('/categories')
def categories():
    sort = request.args.get('sort', 'name')
    categories = get_categories(sort)
    return render_template('categories.html', categories=categories, sort=sort)


# カテゴリ追加
@app.route('/categories/add', methods=['POST'])
def add_category():
    name = request.form['name'].strip()

    if name:
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO categories (name) VALUES (?)', (name,))
            conn.commit()
        except sqlite3.IntegrityError:
            # 同じ名前のカテゴリが既に存在する場合
            pass
        conn.close()

    return redirect(url_for('categories'))


# カテゴリ削除（日記の削除と同じく POST のみ受け付ける）
@app.route('/categories/delete/<int:category_id>', methods=['POST'])
def delete_category(category_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    # このカテゴリを使っている日記のcategory_idをNULLに
    cursor.execute('''
        UPDATE diaries
        SET category_id = NULL
        WHERE category_id = ?
    ''', (category_id,))

    # カテゴリを削除
    cursor.execute('DELETE FROM categories WHERE id = ?', (category_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('categories'))


if __name__ == '__main__':
    app.run(host="127.0.0.1", port=8888, debug=True)
