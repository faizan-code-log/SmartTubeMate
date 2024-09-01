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
from app.src.config import dbConnection 

URL = URL.create(
    drivername="postgresql+psycopg2",
    username="postgres",                   #dbConnection['DB_USER'],
    password="12345",                   #dbConnection['DB_PASSWORD'],
    host="localhost",          #dbConnection['DB_HOST'],
    port=5432,                  #dbConnection['DB_PORT'],
    database="newschatbot"                   #dbConnection['DB_NAME'],
)

ENGINE = create_engine(
    URL)
    # , 
#     connect_args={"options": "-csearch_path={}".format("public")}  #dbConnection['DB_SCHEMA']
# )

Session = sessionmaker(autoflush=False, autocommit=False, bind=ENGINE)


def get_db_session() -> Generator:
    base = declarative_base()
    base.metadata.create_all(ENGINE)
    #print(URL)
    """
    Returns a new SQLAlchemy session for the PostgreSQL database.
    """
    # Create a new session
    session = Session()
    try:
        yield session  # This will be used in FastAPI or similar frameworks
    except: 
        print("Error creating session")
    finally:
        session.close()  # Ensure the session is closed after use


class Base(DeclarativeBase):
    metadata = MetaData(schema=dbConnection['DB_SCHEMA'])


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

def update_ingested_status(db: Session, url: str, status: int) -> bool: # type: ignore
    try:
        ingestedObj = db.query(Ingested).filter_by(url=url).first()
        if ingestedObj:
            ingestedObj.status = status
            db.flush()
            db.refresh(ingestedObj)
            db.commit()
            return True
    except Exception as e:
        #raise (f"Error updating status for URL {url}: {e}")
        return False

def get_title_by_url(session: Session, url: str) -> str: # type: ignore
    try:
        result = session.execute(select(Ingested.title).where(Ingested.url == url))
        title = result.scalar_one_or_none() 
        return title
    except Exception as e:
        raise Exception(f"Error retrieving title for URL {url}: {e}")
        return None

def add_status(db: Session, status: int, description: str) -> int:  # type: ignore
    status = Status(status, description)
    db.add(status)
    db.flush()
    db.refresh(status)
    db.commit()
    return status.status


def video_exists(db: Session, url: str) -> bool: # type: ignore
    return db.query(Ingested).filter_by(url=url).first() is not None

