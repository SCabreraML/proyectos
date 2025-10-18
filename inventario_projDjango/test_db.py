import psycopg2

try:
    conn = psycopg2.connect(
        dbname="sistema_inventario",
        user="postgres",
        password="admin",  # tu contraseña
        host="localhost",
        port="5432"
    )
    print("¡Conexión exitosa a PostgreSQL!")
    conn.close()
except Exception as e:
    print("Error al conectar a PostgreSQL:", e)
