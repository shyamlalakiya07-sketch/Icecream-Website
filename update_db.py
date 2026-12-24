import sqlite3

conn = sqlite3.connect('maruti.db')
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE user ADD COLUMN is_admin BOOLEAN DEFAULT 0")
    print("Column added!")
except:
    print("Column already exists")

conn.commit()
conn.close()