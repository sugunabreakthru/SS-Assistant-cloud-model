import os
import pyodbc

from dotenv import load_dotenv

load_dotenv(override=True)

server = os.getenv("DB_SERVER")
port = os.getenv("DB_PORT", "1433")
database = os.getenv("DB_DATABASE")
driver = os.getenv("DB_DRIVER")
username = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")

server_spec = f"{server},{port}" if port else server

connection_string = (
    f"DRIVER={{{driver}}};"
    f"SERVER={server_spec};"
    f"DATABASE={database};"
    f"UID={username};"
    f"PWD={{{password}}};"
    "TrustServerCertificate=yes;"
)

print("Server   :", server_spec)
print("Database :", database)
print("Driver   :", driver)
print("User     :", username)

try:
    connection = pyodbc.connect(connection_string)

    cursor = connection.cursor()
    cursor.execute("SELECT DB_NAME()")

    row = cursor.fetchone()

    print("\n[SUCCESS] SQL Server connection successful!")
    print("Connected database:", row[0])

    connection.close()

except pyodbc.Error as exc:
    print("\n[FAILED] SQL Server connection failed.")
    print(exc)