
from database.db import (
    create_database,
    create_tables,
)

from database.seed import seed_initial_data


def initialize():

    print("Initializing RENAL AI database...")

    # Create database
    create_database()

    # Create tables
    create_tables()

    # Create default roles and Super Admin
    seed_initial_data()

    print("RENAL AI database initialization completed.")


if __name__ == "__main__":
    initialize()
