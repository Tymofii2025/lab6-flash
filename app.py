import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for
import uuid  # Для генерації надійних session_id
from functools import wraps
from werkzeug.security import check_password_hash
from flask import Flask, render_template, request, redirect, url_for, make_response

app = Flask(__name__)

sessions_storage = {}

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 1. Зчитуємо session_id з кукі браузера
        session_id = request.cookies.get('session_id')
        
        # 2. Перевіряємо, чи є цей ідентифікатор у нашому списку в пам'яті
        if not session_id or session_id not in sessions_storage:
            # Якщо сесії немає — перенаправляємо на сторінку входу
            return redirect(url_for('login'))
        
        # Якщо сесія чинна — дозволяємо виконання функції
        return f(*args, **kwargs)
    return decorated_function

@app.route('/logout')
def logout():
    # 1. Зчитуємо ідентифікатор сесії з cookie [cite: 55]
    session_id = request.cookies.get('session_id')
    
    # 2. Видаляємо запис із серверного сховища сесій (пам'яті) 
    if session_id in sessions_storage:
        del sessions_storage[session_id]
        print(f"Сесію {session_id} видалено з пам'яті сервера.")

    # 3. Створюємо перенаправлення на головну сторінку 
    response = make_response(redirect(url_for('index')))
    
    # 4. Інвалідуємо cookie (встановлюємо час життя на 0) 
    response.set_cookie('session_id', '', expires=0)
    
    return response

# Ця функція — наш "замок"
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Перевіряємо, чи є в браузері "ключ" (cookie)
        session_id = request.cookies.get('session_id')
        
        # Перевіряємо, чи цей "ключ" записаний у нашому списку в пам'яті
        if not session_id or session_id not in sessions_storage:
            # Якщо ключа немає — виганяємо на сторінку входу
            return redirect(url_for('login'))
        
        # Якщо ключ підійшов — дозволяємо працювати далі
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    # Якщо користувач натиснув кнопку "Увійти" (POST)
    if request.method == 'POST':
        login_val = request.form.get('login')
        password_val = request.form.get('password')

        # Шукаємо користувача в базі даних за логіном
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE login = ?', (login_val,)).fetchone()
        conn.close()

        # Перевіряємо: чи є такий юзер і чи підходить пароль до хешу
        if user and check_password_hash(user['password_hash'], password_val):
            # Створюємо унікальний "номер браслета"
            session_id = str(uuid.uuid4())
            
            # Записуємо в наш "зошит", що цей номер належить цьому користувачу
            sessions_storage[session_id] = {'user_id': user['id'], 'login': user['login']}
            
            # Готуємо відповідь: перенаправляємо на головну сторінку
            resp = make_response(redirect(url_for('all_grades')))
            
            # Вручаємо браузеру цей "номер браслета" (Cookie)
            # httponly=True захищає кукі від крадіжки скриптами
            resp.set_cookie('session_id', session_id, httponly=True)
            
            print(f"Успішний вхід! Сесія створена: {session_id}")
            return resp
        
        # Якщо дані невірні
        return "Невірний логін або пароль! <a href='/login'>Спробувати знову</a>", 401

    # Якщо користувач просто відкрив сторінку (GET) — показуємо форму
    return render_template('login.html')

@app.after_request
def add_csp_header(response):
    
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self';"
    return response

@app.after_request
def add_security_headers(response):
    
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self';"
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    
    return response

# @app.after_request
# def add_csp_header(response):
    # Цей заголовок дозволяє скрипти тільки з твого сервера і забороняє inline-скрипти (alert з бази)
#    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self';"
#    return response

# Функція підключення до БД
def get_db_connection():
    conn = sqlite3.connect('points.db')
    conn.row_factory = sqlite3.Row  # Дозволяє звертатися до полів за назвою
    return conn

# Головна сторінка
@app.route('/')
def index():
    return render_template('index.html')

# 1. Сторінка перегляду всіх оцінок студентів
@app.route('/grades')
def all_grades():
    conn = get_db_connection()
    # Об'єднуємо 3 таблиці, щоб отримати ім'я, предмет і оцінку
    query = '''
        SELECT points.id, student.name, course.title, points.value 
        FROM points
        JOIN student ON points.id_student = student.id
        JOIN course ON points.id_course = course.id
    '''
    grades = conn.execute(query).fetchall()
    conn.close()
    return render_template('all_grades.html', grades=grades)

# 2. Сторінка списку студентів 
@app.route('/students')
def students():
    conn = get_db_connection()
    students = conn.execute('SELECT * FROM student').fetchall()
    conn.close()
    return render_template('students.html', students=students)

# 3. Сторінка перегляду оцінок конкретного студента
@app.route('/student/<int:student_id>')
def student_grades(student_id):
    conn = get_db_connection()
    
    # Отримуємо ім'я студента
    student = conn.execute('SELECT name FROM student WHERE id = ?', (student_id,)).fetchone()
    
    # Отримуємо його оцінки
    query = '''
        SELECT course.title, points.value 
        FROM points
        JOIN course ON points.id_course = course.id
        WHERE points.id_student = ?
    '''
    grades = conn.execute(query, (student_id,)).fetchall()
    conn.close()
    return render_template('student_grades.html', student=student, grades=grades)

# 4. Сторінка списку дисциплін
@app.route('/courses')
def courses():
    conn = get_db_connection()
    courses = conn.execute('SELECT * FROM course').fetchall()
    conn.close()
    return render_template('courses.html', courses=courses)

# 5. Сторінка рейтингового списку за дисципліною 
@app.route('/course/<int:course_id>')
def course_rating(course_id):
    conn = get_db_connection()
    
    # Отримуємо назву дисципліни
    course = conn.execute('SELECT title FROM course WHERE id = ?', (course_id,)).fetchone()
    
    # Вибираємо студентів і сортуємо за оцінкою (DESC - від найбільшого до найменшого)
    query = '''
        SELECT student.name, points.value 
        FROM points
        JOIN student ON points.id_student = student.id
        WHERE points.id_course = ?
        ORDER BY points.value DESC
    '''
    ratings = conn.execute(query, (course_id,)).fetchall()
    conn.close()
    return render_template('course_rating.html', course=course, ratings=ratings)

# 6. Сторінка середнього балу по кожній дисципліні
@app.route('/average_grades')
def average_grades():
    conn = get_db_connection()
    
    # Запит з групуванням та обчисленням середнього
    query = '''
        SELECT course.title, ROUND(AVG(points.value), 1) as avg_grade
        FROM points
        JOIN course ON points.id_course = course.id
        GROUP BY course.id
        ORDER BY avg_grade DESC
    '''
    averages = conn.execute(query).fetchall()
    conn.close()
    return render_template('average_grades.html', averages=averages)

# [cite_start]7. Статистика ECTS по дисциплінах [cite: 279]
@app.route('/ects_stats')
def ects_stats():
    conn = get_db_connection()
    
    # Складний запит з використанням CASE для розподілу по категоріях
    query = '''
        SELECT 
            course.title,
            SUM(CASE WHEN points.value >= 90 THEN 1 ELSE 0 END) AS A,
            SUM(CASE WHEN points.value >= 82 AND points.value <= 89 THEN 1 ELSE 0 END) AS B,
            SUM(CASE WHEN points.value >= 74 AND points.value <= 81 THEN 1 ELSE 0 END) AS C,
            SUM(CASE WHEN points.value >= 64 AND points.value <= 73 THEN 1 ELSE 0 END) AS D,
            SUM(CASE WHEN points.value >= 60 AND points.value <= 63 THEN 1 ELSE 0 END) AS E,
            SUM(CASE WHEN points.value < 60 THEN 1 ELSE 0 END) AS F
        FROM points
        JOIN course ON points.id_course = course.id
        GROUP BY course.id
    '''
    stats = conn.execute(query).fetchall()
    conn.close()
    return render_template('ects_stats.html', stats=stats)

# 8. Статистика ECTS по студентах та семестрах
@app.route('/student_semester_stats')
def student_semester_stats():
    conn = get_db_connection()
    
    query = '''
        SELECT 
            student.name,
            course.semester,
            SUM(CASE WHEN points.value >= 90 THEN 1 ELSE 0 END) AS A,
            SUM(CASE WHEN points.value >= 82 AND points.value <= 89 THEN 1 ELSE 0 END) AS B,
            SUM(CASE WHEN points.value >= 74 AND points.value <= 81 THEN 1 ELSE 0 END) AS C,
            SUM(CASE WHEN points.value >= 64 AND points.value <= 73 THEN 1 ELSE 0 END) AS D,
            SUM(CASE WHEN points.value >= 60 AND points.value <= 63 THEN 1 ELSE 0 END) AS E,
            SUM(CASE WHEN points.value < 60 THEN 1 ELSE 0 END) AS F
        FROM points
        JOIN student ON points.id_student = student.id
        JOIN course ON points.id_course = course.id
        GROUP BY student.id, course.semester
        ORDER BY student.name, course.semester
    '''
    stats = conn.execute(query).fetchall()
    conn.close()
    return render_template('student_semester_stats.html', stats=stats)

# 9. Редагування оцінки
@app.route('/edit_grade/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_grade(id):
    conn = get_db_connection()
    
    # Отримуємо оцінку, яку хочемо редагувати, щоб заповнити форму старими даними
    grade = conn.execute('SELECT * FROM points WHERE id = ?', (id,)).fetchone()

    if request.method == 'POST':
        # Отримуємо нові дані з форми
        student_id = request.form['student_id']
        course_id = request.form['course_id']
        grade_value = request.form['grade']

        # Оновлюємо запис у базі даних
        conn.execute('''
            UPDATE points 
            SET id_student = ?, id_course = ?, value = ?
            WHERE id = ?
        ''', (student_id, course_id, grade_value, id))
        
        conn.commit()
        conn.close()
        return redirect(url_for('all_grades'))

    # Для GET-запиту: завантажуємо списки студентів та курсів для випадаючих списків
    students = conn.execute('SELECT * FROM student').fetchall()
    courses = conn.execute('SELECT * FROM course').fetchall()
    conn.close()
    
    return render_template('edit_grade.html', grade=grade, students=students, courses=courses)

# --- НОВИЙ БЛОК: Додавання оцінки ---
@app.route('/add_grade', methods=['GET', 'POST'])
@login_required
def add_grade():
    conn = get_db_connection()

    # Якщо метод POST - це означає, що форму відправили
    if request.method == 'POST':
        # Отримуємо дані з форми за іменами полів (name)
        student_id = request.form['student_id']
        course_id = request.form['course_id']
        grade_value = request.form['grade']

        # Виконуємо запит INSERT
        conn.execute(
            'INSERT INTO points (id_course, id_student, value) VALUES (?, ?, ?)',
            (course_id, student_id, grade_value)
        )
        conn.commit() # Зберігаємо зміни
        conn.close()
        
        # Перенаправляємо на сторінку всіх оцінок
        return redirect(url_for('all_grades'))

    # Якщо метод GET - ми просто показуємо сторінку
    # Спочатку завантажуємо списки для <select>
    students = conn.execute('SELECT * FROM student').fetchall()
    courses = conn.execute('SELECT * FROM course').fetchall()
    conn.close()
    
    return render_template('add_grade.html', students=students, courses=courses)

# 10. Видалення оцінки
@app.route('/delete_grade/<int:id>', methods=['POST'])
@login_required
def delete_grade(id):
    conn = get_db_connection()
    
    # Виконуємо запит DELETE
    conn.execute('DELETE FROM points WHERE id = ?', (id,))
    
    conn.commit()
    conn.close()
    
    # Після видалення повертаємось до списку оцінок
    return redirect(url_for('all_grades'))

if __name__ == '__main__':
    port = int(os.getenv("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
