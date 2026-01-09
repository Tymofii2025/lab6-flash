import sqlite3
from werkzeug.security import generate_password_hash

# Підключення до вашої бази даних [cite: 44]
conn = sqlite3.connect('points.db')
cursor = conn.cursor()

# Створення списку тестових користувачів (логін, пароль у відкритому вигляді) [cite: 46]
test_users = [
    ('admin', 'admin123'),
    ('teacher', 'secret2026'),
    ('manager', 'qwerty12345')
]

for login, password in test_users:
    # Генерируємо захищений хеш пароля [cite: 45, 47]
    p_hash = generate_password_hash(password)
    
    try:
        # Записуємо логін та хеш у таблицю [cite: 45]
        cursor.execute('INSERT INTO users (login, password_hash) VALUES (?, ?)', (login, p_hash))
        print(f"Користувач {login} успішно доданий.")
    except sqlite3.IntegrityError:
        print(f"Користувач {login} вже існує.")

conn.commit()
conn.close()