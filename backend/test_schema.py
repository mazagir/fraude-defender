from app.models.schemas import UsuarioCreate

if __name__ == "__main__":
    u = UsuarioCreate(nombre="Test", email="test@gmail.com", password="claveSegura2026!")
    print("OK", u.email)
