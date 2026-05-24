from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import sqlite3
from datetime import datetime, date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / 'database.sqlite'
FRONTEND_DIR = BASE_DIR / 'frontend'

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path='')
CORS(app)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        buying_price REAL NOT NULL,
        selling_price REAL NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 0,
        supplier TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS stock_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        movement_type TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL,
        note TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        unit_selling_price REAL NOT NULL,
        unit_buying_price REAL NOT NULL,
        total_price REAL NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(product_id) REFERENCES products(id)
    );

    CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
    CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
    CREATE INDEX IF NOT EXISTS idx_sales_created_at ON sales(created_at);
    ''')
    conn.commit()
    conn.close()


def seed_data():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) as c FROM products')
    if cur.fetchone()['c'] == 0:
        samples = [
            ('Rice 25kg Bag', 'Kirana', 2800, 3100, 20, 'Biratnagar Rice Traders'),
            ('Hammer 16oz', 'Hardware', 450, 650, 15, 'Shiv Hardware Supply'),
            ('Men T-Shirt (L)', 'Clothes', 350, 700, 40, 'Janaki Garments'),
            ('Cooking Oil 1L', 'Kirana', 180, 220, 60, 'Nepal Oil Distributors'),
            ('PVC Pipe 1 inch', 'Hardware', 120, 180, 80, 'Eastern Pipe House'),
        ]
        cur.executemany(
            'INSERT INTO products (name, category, buying_price, selling_price, quantity, supplier) VALUES (?, ?, ?, ?, ?, ?)',
            samples,
        )
        conn.commit()
    conn.close()


@app.route('/api/health')
def health():
    return jsonify({'ok': True})


@app.route('/api/products', methods=['GET'])
def get_products():
    search = request.args.get('search', '').strip()
    category = request.args.get('category', '').strip()
    query = 'SELECT * FROM products WHERE 1=1'
    params = []
    if search:
        query += ' AND name LIKE ?'
        params.append(f'%{search}%')
    if category and category != 'All':
        query += ' AND category = ?'
        params.append(category)
    query += ' ORDER BY id DESC'

    conn = get_conn()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/products', methods=['POST'])
def add_product():
    data = request.json
    required = ['name', 'category', 'buying_price', 'selling_price', 'quantity']
    for key in required:
        if key not in data:
            return jsonify({'error': f'{key} is required'}), 400

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        '''INSERT INTO products (name, category, buying_price, selling_price, quantity, supplier, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)''',
        (
            data['name'], data['category'], data['buying_price'], data['selling_price'],
            data['quantity'], data.get('supplier', '')
        )
    )
    conn.commit()
    product_id = cur.lastrowid
    conn.close()
    return jsonify({'id': product_id}), 201


@app.route('/api/products/<int:product_id>', methods=['PUT'])
def update_product(product_id):
    data = request.json
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        '''UPDATE products
           SET name=?, category=?, buying_price=?, selling_price=?, quantity=?, supplier=?, updated_at=CURRENT_TIMESTAMP
           WHERE id=?''',
        (
            data['name'], data['category'], data['buying_price'], data['selling_price'],
            data['quantity'], data.get('supplier', ''), product_id
        )
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'updated'})


@app.route('/api/products/<int:product_id>', methods=['DELETE'])
def delete_product(product_id):
    conn = get_conn()
    conn.execute('DELETE FROM products WHERE id=?', (product_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'deleted'})


@app.route('/api/stock/add', methods=['POST'])
def add_stock():
    data = request.json
    pid, qty = data['product_id'], int(data['quantity'])
    conn = get_conn()
    conn.execute('UPDATE products SET quantity = quantity + ?, updated_at=CURRENT_TIMESTAMP WHERE id=?', (qty, pid))
    conn.execute(
        'INSERT INTO stock_movements (product_id, movement_type, quantity, unit_price, note) VALUES (?, "IN", ?, ?, ?)',
        (pid, qty, data.get('unit_price'), data.get('note', 'Purchase entry')),
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'stock added'})


@app.route('/api/stock/reduce', methods=['POST'])
def reduce_stock():
    data = request.json
    pid, qty = data['product_id'], int(data['quantity'])
    conn = get_conn()
    product = conn.execute('SELECT quantity FROM products WHERE id=?', (pid,)).fetchone()
    if not product:
        conn.close()
        return jsonify({'error': 'Product not found'}), 404
    if product['quantity'] < qty:
        conn.close()
        return jsonify({'error': 'Not enough stock'}), 400

    conn.execute('UPDATE products SET quantity = quantity - ?, updated_at=CURRENT_TIMESTAMP WHERE id=?', (qty, pid))
    conn.execute(
        'INSERT INTO stock_movements (product_id, movement_type, quantity, unit_price, note) VALUES (?, "OUT", ?, ?, ?)',
        (pid, qty, data.get('unit_price'), data.get('note', 'Manual reduction')),
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'stock reduced'})


@app.route('/api/sales', methods=['POST'])
def record_sale():
    data = request.json
    pid, qty = data['product_id'], int(data['quantity'])
    conn = get_conn()
    product = conn.execute('SELECT * FROM products WHERE id=?', (pid,)).fetchone()
    if not product:
        conn.close()
        return jsonify({'error': 'Product not found'}), 404
    if product['quantity'] < qty:
        conn.close()
        return jsonify({'error': 'Not enough stock'}), 400

    total = qty * product['selling_price']
    conn.execute('UPDATE products SET quantity = quantity - ?, updated_at=CURRENT_TIMESTAMP WHERE id=?', (qty, pid))
    conn.execute(
        '''INSERT INTO sales (product_id, quantity, unit_selling_price, unit_buying_price, total_price)
           VALUES (?, ?, ?, ?, ?)''',
        (pid, qty, product['selling_price'], product['buying_price'], total),
    )
    conn.execute(
        'INSERT INTO stock_movements (product_id, movement_type, quantity, unit_price, note) VALUES (?, "OUT", ?, ?, "Sale")',
        (pid, qty, product['selling_price']),
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'sale saved', 'total': total})


@app.route('/api/sales/today', methods=['GET'])
def sales_today():
    today = date.today().isoformat()
    conn = get_conn()
    rows = conn.execute(
        '''SELECT s.*, p.name as product_name FROM sales s
           JOIN products p ON p.id = s.product_id
           WHERE date(s.created_at) = ?
           ORDER BY s.id DESC''',
        (today,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/dashboard', methods=['GET'])
def dashboard():
    today = date.today().isoformat()
    conn = get_conn()
    totals = conn.execute(
        'SELECT COUNT(*) as total_products, COALESCE(SUM(quantity * buying_price),0) as stock_value FROM products'
    ).fetchone()
    today_sales = conn.execute(
        'SELECT COALESCE(SUM(total_price),0) as today_sales FROM sales WHERE date(created_at) = ?',
        (today,),
    ).fetchone()
    low_stock = conn.execute(
        'SELECT id, name, quantity FROM products WHERE quantity <= 10 ORDER BY quantity ASC LIMIT 10'
    ).fetchall()
    conn.close()
    return jsonify({
        'total_products': totals['total_products'],
        'stock_value': totals['stock_value'],
        'today_sales': today_sales['today_sales'],
        'low_stock': [dict(r) for r in low_stock],
    })


@app.route('/api/reports/daily', methods=['GET'])
def daily_report():
    selected_date = request.args.get('date', date.today().isoformat())
    conn = get_conn()
    summary = conn.execute(
        '''SELECT COALESCE(SUM(total_price),0) as sales,
                  COALESCE(SUM((unit_selling_price-unit_buying_price)*quantity),0) as profit
           FROM sales WHERE date(created_at)=?''',
        (selected_date,),
    ).fetchone()
    low = conn.execute('SELECT name, quantity FROM products WHERE quantity <= 10 ORDER BY quantity').fetchall()
    conn.close()
    return jsonify({'date': selected_date, 'sales': summary['sales'], 'profit': summary['profit'], 'low_stock': [dict(r) for r in low]})


@app.route('/')
def root():
    return send_from_directory(FRONTEND_DIR, 'index.html')


if __name__ == '__main__':
    init_db()
    seed_data()
    app.run(host='0.0.0.0', port=5000, debug=False)
