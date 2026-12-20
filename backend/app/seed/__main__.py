from app.core.database import SessionLocal
from app.seed.loader import seed_curriculum


def main() -> None:
    with SessionLocal() as db:
        created = seed_curriculum(db)
    print("Seed complete. Rows created this run:", created)


if __name__ == "__main__":
    main()
