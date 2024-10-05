import datetime
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import TEXT, INTEGER, DATE
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import ForeignKey, MetaData
from config import dbConnection

URL = URL.create(
    drivername="postgresql+psycopg2",
    username=dbConnection["DB_USER"],
    password=dbConnection["DB_PASSWORD"],
    host=dbConnection["DB_HOST"],
    port=dbConnection["DB_PORT"],
    database=dbConnection["DB_NAME"],
)

ENGINE = create_engine(URL)
Session = sessionmaker(autoflush=False, autocommit=False, bind=ENGINE)


def get_db_session() -> Generator:
    session = Session()
    try:
        yield session
    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
    finally:
        session.close()


class Base(DeclarativeBase):
    metadata = MetaData(schema=dbConnection["DB_SCHEMA"])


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
    title = title.replace(" |", " ")
    ingested = Ingested(title, url, uploadDate, insertDate, status)
    db.add(ingested)
    db.flush()
    db.refresh(ingested)
    db.commit()
    return ingested.id


def update_ingested_status(db: Session, url: str, status: int) -> None:  # type: ignore
    try:
        ingestedObj = db.query(Ingested).filter_by(url=url).first()
        if ingestedObj:
            ingestedObj.status = status
            db.flush()
            db.refresh(ingestedObj)
            db.commit()
    except Exception as e:
        raise (f"Error updating status for video {url}: {e}")


def get_title_by_url(session: Session, url: str) -> str:  # type: ignore
    try:
        result = session.execute(select(Ingested.title).where(Ingested.url == url))
        title = result.scalar_one_or_none()
        return title
    except Exception as e:
        raise Exception(f"Error retrieving title for video {url}: {e}")


def add_status(db: Session, status: int, description: str) -> int:  # type: ignore
    status = Status(status, description)
    db.add(status)
    db.flush()
    db.refresh(status)
    db.commit()
    return status.status


def video_exists(db: Session, url: str) -> bool:  # type: ignore
    return db.query(Ingested).filter_by(url=url).first() is not None

def get_publish_date(session: Session, url: str) -> datetime.date:  # type: ignore
    try:
        result = session.execute(select(Ingested.uploadDate).where(Ingested.url == url))
        upload_date = result.scalar_one_or_none()
        return upload_date
    except Exception as e:
        raise Exception(f"Error retrieving upload date for video {url}: {e.__str__()}")
    