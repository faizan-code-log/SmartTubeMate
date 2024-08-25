import datetime
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import TEXT, INTEGER, DATE
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import ForeignKey, MetaData
from config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_SCHEMA, DB_USER

URL = URL.create(
    drivername="postgresql",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)

ENGINE = create_engine(
    URL, connect_args={"options": "-csearch_path={}".format(DB_SCHEMA)}
)

Session = sessionmaker(autoflush=False, autocommit=False, bind=ENGINE)


def get_db() -> Generator:
    db = Session()
    try:
        yield db
    finally:
        db.close()


class Base(DeclarativeBase):
    metadata = MetaData(schema=DB_SCHEMA)


class Status(Base):
    __tablename__ = "status"
    status: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    description: Mapped[str] = mapped_column(TEXT, nullable=False)

    def __init__(self, status, description):
        self.status = status
        self.description = description


class Ingested(Base):
    __tablename__ = "ingested"
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    title: Mapped[str] = mapped_column(TEXT, nullable=False)
    url: Mapped[str] = mapped_column(TEXT, nullable=False, unique=True)
    uploadDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    insertDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    status: Mapped[int] = mapped_column(
        INTEGER, ForeignKey(Status.status), nullable=False
    )

    def __init__(self, title, url, uploadDate, insertDate, status):
        self.title = title
        self.url = url
        self.uploadDate = uploadDate
        self.insertDate = insertDate
        self.status = status


def add_ingested(
    db: Session,  # type: ignore
    title: str,
    url: str,
    uploadDate: datetime.date,
    insertDate: datetime.date,
    status: int,
) -> int:
    ingested = Ingested(title, url, uploadDate, insertDate, status)
    db.add(ingested)
    db.flush()
    db.refresh(ingested)
    db.commit()
    return ingested.id


def add_status(db: Session, status: int, description: str) -> int:  # type: ignore
    status = Status(status, description)
    db.add(status)
    db.flush()
    db.refresh(status)
    db.commit()
    return status.status


def video_exists(db: Session, url: str) -> bool: # type: ignore
    return db.query(Ingested).filter_by(url=url).first() is not None
