import uvicorn

if __name__ == "__main__":
    print("=" * 50)
    print("  IT Qurilmalar Taqsimot Tizimi")
    print("  Brauzerda oching: http://127.0.0.1:8000")
    print("  Login: admin  |  Parol: admin")
    print("=" * 50)

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="info")
