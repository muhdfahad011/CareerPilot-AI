from backend.app.core.database import Base, engine
from backend.app.models import Application, Candidate, Communication, Job


def initialize_database() -> None:
    """Create all registered database tables."""
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    initialize_database()
    print("CareerPilot AI database initialized successfully.")