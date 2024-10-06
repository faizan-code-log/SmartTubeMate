import datetime
from typing import Any, Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import VARCHAR, TEXT, INTEGER, DATE, SMALLINT
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import ForeignKey, MetaData
from config import dbConnection
from pytube import Channel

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

### SCHEMA ###

class Base(DeclarativeBase):
    metadata = MetaData(schema=dbConnection["DB_SCHEMA"])

class Status(Base):
    __tablename__ = "status"
    status: Mapped[int] = mapped_column(SMALLINT, primary_key=True, nullable=False)
    description: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, status, description):
        self.status = status
        self.description = description


class Ingested(Base):
    __tablename__ = "ingested"
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    title: Mapped[str] = mapped_column(VARCHAR, nullable=False)
    url: Mapped[str] = mapped_column(VARCHAR, nullable=False, unique=True)
    uploadDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    insertDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    status: Mapped[int] = mapped_column(
        SMALLINT, ForeignKey(Status.status), nullable=False
    )

    def __init__(self, title, url, uploadDate, insertDate, status):
        self.title = title
        self.url = url
        self.uploadDate = uploadDate
        self.insertDate = insertDate
        self.status = status

class Channel(Base):
    __tablename__ = "channel"
    channelId: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    channelName: Mapped[str] = mapped_column(VARCHAR, nullable=False)
    channelUrl: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, channelUrl, channelName):
        self.channelUrl = channelUrl
        self.channelName = channelName

class Chat(Base):
    __tablename__ = "chat"
    channelId: Mapped[int] = mapped_column(INTEGER, ForeignKey(Channel.channelId), primary_key=True,  nullable=False)
    chatId: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    previewText: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, channelId, channelName, previewText):
        self.channelId = channelId
        self.channelName = channelName
        self.previewText = previewText

class MsgType(Base):
    __tablename__ = "msgtype"
    msgtype: Mapped[int] = mapped_column(SMALLINT, primary_key=True, nullable=False)
    description: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, msgtype, description):
        self.msgtype = msgtype
        self.description = description

class Conversation(Base):
    __tablename__ = "conversation"
    channelId: Mapped[int] = mapped_column(INTEGER, ForeignKey(Chat.channelId), primary_key=True,  nullable=False)
    chatId: Mapped[int] = mapped_column(INTEGER, ForeignKey(Chat.chatId), primary_key=True, nullable=False)
    # messageSerial: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    msgtype: Mapped[int] = mapped_column(SMALLINT, ForeignKey(MsgType.msgtype), nullable=False)
    messageText: Mapped[str] = mapped_column(VARCHAR, nullable=False)


    def __init__(self, channelId, chatId, msgtype, messsageText):
        self.channelId = channelId
        self.chatId = chatId
        # self.messageSerial = messageSerial
        self.msgtype = msgtype
        self.messageText = messsageText


### DB functions ###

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

def add_new_channel(db: Session, # type: ignore
                    channel_url: str) -> bool: 
    
    channel_obj = Channel(channel_url)
    print("Channl obj created")
    try:
        channel_name = {channel_obj.channel_name}
        print("got channel name")
        print("\nChannel Name: " + channel_name)
    except:
        print("Error while getting name")

    print("\nChannel URL: " + channel_url)

    new_channel = Channel(channel_url, channel_name)
    try:
        db.add(new_channel)
        db.flush()
        db.refresh(new_channel)
        db.commit()
        return True
    except Exception as e:
        print("Error occured while addding a channel: " + e)
        return False
