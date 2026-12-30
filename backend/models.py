from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
import json

from sqlalchemy.pool import StaticPool
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Base = declarative_base()

class Vehicle(Base):
    __tablename__ = 'vehicles'
    id = Column(Integer, primary_key=True)
    plate = Column(String, unique=True)
    owner = Column(String)
    violations = Column(Integer)
    category = Column(String)
    region = Column(String)

Base.metadata.create_all(engine)

Session = sessionmaker(bind=engine)
session = Session()

# Load mock data
from pathlib import Path
with Path(__file__).with_name("mock_db.json").open(encoding="utf8") as f:
    data = json.load(f)
    for v in data['vehicles']:
        session.add(Vehicle(**v))
session.commit()
session.close()