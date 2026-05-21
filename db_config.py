import mysql.connector

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",          # Default XAMPP
            password="",          # Default XAMPP kosong
            database="db_optimasi_rute" # Pastikan nama ini sama dengan di phpMyAdmin
        )
        return connection
    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return None