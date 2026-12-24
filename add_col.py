import sqlite3

# તમારા ડેટાબેઝ ફાઈલનું સાચું પાથ લખો (જેમ કે 'instance/database.db' અથવા 'app.db')
conn = sqlite3.connect('instance/database.db') 
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE product ADD COLUMN description TEXT;")
    conn.commit()
    print("✅ Success: description column added successfully!")
except Exception as e:
    print("❌ Error:", e)

conn.close()