from flask import Flask, jsonify, request, send_from_directory
import sqlite3
import os
from flask_cors import CORS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=None)

# Enable CORS
CORS(app)

DB_NAME = os.path.join(BASE_DIR, 'expenses.db')

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        amount REAL NOT NULL,
        date TEXT NOT NULL,
        category TEXT NOT NULL,
        type TEXT DEFAULT 'expense',
        user_email TEXT NOT NULL DEFAULT ''
    )''')
    # Migrate old DB: add user_email column if missing
    try:
        c.execute("ALTER TABLE transactions ADD COLUMN user_email TEXT NOT NULL DEFAULT ''")
    except sqlite3.OperationalError:
        pass  # Column already exists
    conn.commit()
    conn.close()

init_db()

# ====================== API ROUTES ======================

@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    email = request.headers.get('X-User-Email')
    if not email:
        return jsonify({'error': 'Unauthorized'}), 401

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        SELECT * FROM transactions 
        WHERE user_email=? 
        ORDER BY date DESC, id DESC
    """, (email,))
    rows = c.fetchall()
    conn.close()

    transactions = [
        {
            'id': r[0],
            'name': r[1],
            'amount': float(r[2]),
            'date': r[3],
            'category': r[4],
            'type': r[5]
        } for r in rows
    ]
    return jsonify(transactions)


@app.route('/api/transactions', methods=['POST'])
def add_transaction():
    data = request.get_json()
    email = request.headers.get('X-User-Email')

    if not email:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    if not data or not all(k in data for k in ['name', 'amount', 'date', 'category']):
        return jsonify({'status': 'error', 'message': 'Missing fields'}), 400

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("""INSERT INTO transactions 
                     (name, amount, date, category, type, user_email)
                     VALUES (?, ?, ?, ?, ?, ?)""",
                  (data['name'], float(data['amount']), data['date'],
                   data['category'], data.get('type', 'expense'), email))
        conn.commit()
        new_id = c.lastrowid
        return jsonify({'status': 'success', 'id': new_id}), 201
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500
    finally:
        conn.close()


@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
def delete_transaction(tid):
    email = request.headers.get('X-User-Email')
    if not email:
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM transactions WHERE id=? AND user_email=?", (tid, email))
    deleted = c.rowcount > 0
    conn.commit()
    conn.close()
    return jsonify({'status': 'success' if deleted else 'error'})


@app.route('/api/summary', methods=['GET'])
def get_summary():
    email = request.headers.get('X-User-Email')
    if not email:
        return jsonify({'total_expense': 0, 'category_breakdown': {}})

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        SELECT COALESCE(SUM(amount), 0) 
        FROM transactions 
        WHERE type='expense' AND user_email=?
    """, (email,))
    total_expense = float(c.fetchone()[0])

    c.execute("""
        SELECT category, COALESCE(SUM(amount), 0)
        FROM transactions 
        WHERE type='expense' AND user_email=? 
        GROUP BY category
    """, (email,))
    category_data = dict(c.fetchall())
    conn.close()

    return jsonify({
        'total_expense': round(total_expense, 2),
        'category_breakdown': category_data
    })


# ====================== SERVE STATIC FILES ======================
@app.route('/')
def serve_index():
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/monthly.html')
@app.route('/monthly')
def serve_monthly():
    return send_from_directory(BASE_DIR, 'monthly.html')

@app.route('/login.html')
@app.route('/login')
def serve_login():
    return send_from_directory(BASE_DIR, 'login.html')

@app.route('/style.css')
def serve_css():
    return send_from_directory(BASE_DIR, 'style.css')

@app.route('/script.js')
def serve_js():
    return send_from_directory(BASE_DIR, 'script.js')

@app.route('/auth.js')
def serve_auth_js():
    return send_from_directory(BASE_DIR, 'auth.js')


# ====================== PRODUCTION / LOCAL RUN ======================
if __name__ == "__main__":
    print("✅ Expense Tracker is running!")
    print("URL → http://127.0.0.1:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)