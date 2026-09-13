from app import init_db, DB_PATH  # Importez depuis votre application
import os

if __name__ == '__main__':
    if os.path.exists(DB_PATH):
        response = input("La base de données existe déjà. Voulez-vous la réinitialiser? (o/n): ")
        if response.lower() == 'o':
            init_db(force=True)
            print("Base de données réinitialisée")
        else:
            print("Annulé")
    else:
        init_db()
        print("Base de données créée")