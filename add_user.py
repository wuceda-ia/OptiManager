# -*- coding: utf-8 -*-
"""
Herramienta para agregar nuevos usuarios al sistema.
Uso: python add_user.py
"""
import json
from pathlib import Path

import bcrypt

USERS_FILE = Path(__file__).parent / "src/mantenimiento_saas/auth/users.json"


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def load() -> dict:
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    USERS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def list_users(data: dict) -> None:
    print("\nUsuarios actuales:")
    print(f"{'#':<3} {'Username':<20} {'Nombre':<30} {'Rol':<10} {'Activo'}")
    print("-" * 75)
    for i, u in enumerate(data["users"], 1):
        activo = "Si" if u.get("active", True) else "No"
        print(f"{i:<3} {u['username']:<20} {u['name']:<30} {u['role']:<10} {activo}")
    print()


def add_user(data: dict) -> None:
    print("\n── Nuevo usuario ─────────────────────────")
    username = input("  Username (sin espacios): ").strip().lower()
    if not username:
        print("Cancelado.")
        return

    # Verificar duplicado
    if any(u["username"].lower() == username for u in data["users"]):
        print(f"  ERROR: El usuario '{username}' ya existe.")
        return

    name = input("  Nombre completo: ").strip()
    password = input("  Contraseña: ").strip()
    role = input("  Rol [admin/supervisor/viewer] (enter = viewer): ").strip() or "viewer"

    new_user = {
        "username": username,
        "password_hash": _hash(password),
        "name": name,
        "role": role,
        "active": True,
    }
    data["users"].append(new_user)
    save(data)
    print(f"\n  ✓ Usuario '{username}' creado correctamente.")


def disable_user(data: dict) -> None:
    list_users(data)
    username = input("Username a desactivar: ").strip().lower()
    for u in data["users"]:
        if u["username"].lower() == username:
            u["active"] = False
            save(data)
            print(f"  Usuario '{username}' desactivado.")
            return
    print("  Usuario no encontrado.")


def change_password(data: dict) -> None:
    list_users(data)
    username = input("Username: ").strip().lower()
    for u in data["users"]:
        if u["username"].lower() == username:
            new_pass = input("Nueva contraseña: ").strip()
            u["password_hash"] = _hash(new_pass)
            save(data)
            print(f"  Contraseña de '{username}' actualizada.")
            return
    print("  Usuario no encontrado.")


def main():
    print("=" * 45)
    print("  Gestión de usuarios — Dashboard Riego")
    print("=" * 45)

    data = load()

    while True:
        list_users(data)
        print("Opciones:")
        print("  1. Agregar usuario")
        print("  2. Desactivar usuario")
        print("  3. Cambiar contraseña")
        print("  0. Salir")
        op = input("\nOpción: ").strip()

        if op == "1":
            add_user(data)
            data = load()
        elif op == "2":
            disable_user(data)
            data = load()
        elif op == "3":
            change_password(data)
            data = load()
        elif op == "0":
            print("Listo.")
            break
        else:
            print("Opción inválida.")


if __name__ == "__main__":
    main()
