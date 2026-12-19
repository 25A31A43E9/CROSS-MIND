import sqlite3

def create_database():
    conn = sqlite3.connect("crossmind.db")

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team TEXT NOT NULL,
            problem TEXT NOT NULL,
            root_cause TEXT,
            solution TEXT,
            outcome TEXT
        )
    """)

    conn.commit()
    conn.close()

    print("CROSS-MIND database created successfully!")

if __name__ == "__main__":
    create_database()