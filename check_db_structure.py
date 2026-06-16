import sqlite3

# Connect to database
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()

# Get table structure
cursor.execute("PRAGMA table_info(core_inspectiontask)")
columns = cursor.fetchall()
print("core_inspectiontask表的结构:")
for col in columns:
    print(col)

# Get shift IDs
cursor.execute("SELECT id, code FROM core_shift")
shifts = cursor.fetchall()
print("\n班次表中的ID和代码:")
for shift in shifts:
    print(f"ID: {shift[0]}, 代码: {shift[1]}")

conn.close()