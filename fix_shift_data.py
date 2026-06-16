import sqlite3

# Connect to database
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()

# Get shift IDs
cursor.execute("SELECT id, code FROM core_shift")
shifts = cursor.fetchall()
print("班次表中的ID和代码:")
for shift in shifts:
    print(f"ID: {shift[0]}, 代码: {shift[1]}")

# Create a mapping from code to id
shift_map = {code: shift_id for shift_id, code in shifts}
print(f"\n班次映射: {shift_map}")

# Update tasks with old string values
updated_count = 0
cursor.execute("SELECT id, shift FROM core_inspectiontask WHERE shift IS NOT NULL AND shift != ''")
rows = cursor.fetchall()

print(f"\n找到 {len(rows)} 个有班次的任务")

for row in rows:
    task_id = row[0]
    shift_value = row[1]
    
    if isinstance(shift_value, str) and shift_value in shift_map:
        new_shift_id = shift_map[shift_value]
        cursor.execute("UPDATE core_inspectiontask SET shift = ? WHERE id = ?", (new_shift_id, task_id))
        updated_count += 1
        print(f"更新任务 {task_id}: {shift_value} -> {new_shift_id}")

conn.commit()
print(f"\n总共更新了 {updated_count} 个任务")

# Verify the updates
cursor.execute("SELECT id, shift FROM core_inspectiontask WHERE shift IS NOT NULL AND shift != '' LIMIT 5")
rows = cursor.fetchall()
print("\n更新后的数据示例:")
for row in rows:
    print(f"任务ID: {row[0]}, shift: {row[1]}")

conn.close()