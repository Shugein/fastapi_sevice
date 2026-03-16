ALGORITHM = "HS256"

# Используется в /login для защиты от timing attack:
# всегда вызываем verify_password, даже если пользователь не найден.
DUMMY_HASH = "$2b$12$KIXnHu3DybMLY9styGfcpOGFyOEjDbpBOJPhCPQkBEJMkCf7YQhee"
