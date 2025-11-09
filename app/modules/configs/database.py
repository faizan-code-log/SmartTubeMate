import datetime
from typing import Any, Generator, List, Dict, Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import VARCHAR, TEXT, INTEGER, DATE, SMALLINT, JSONB
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import ForeignKey, MetaData
from app.config import dbConnection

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


class YtChannel(Base):
    __tablename__ = "channel"
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    name: Mapped[str] = mapped_column(VARCHAR, nullable=False)
    url: Mapped[str] = mapped_column(VARCHAR, nullable=False)
    profileImg: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, channelUrl, channelName, profile):
        self.url = channelUrl
        self.name = channelName
        self.profileImg = profile


class Chat(Base):
    __tablename__ = "chat"
    channelId: Mapped[int] = mapped_column(
        INTEGER, ForeignKey(YtChannel.id), primary_key=True, nullable=False
    )
    id: Mapped[int] = mapped_column(
        INTEGER, primary_key=True, nullable=False, autoincrement=True
    )
    previewText: Mapped[str] = mapped_column(VARCHAR, nullable=False)

    def __init__(self, channelId, previewText):
        self.channelId = channelId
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
    channelId: Mapped[int] = mapped_column(
        INTEGER, ForeignKey(Chat.channelId), primary_key=True, nullable=False
    )
    chatId: Mapped[int] = mapped_column(
        INTEGER, ForeignKey(Chat.id), primary_key=True, nullable=False
    )
    id: Mapped[int] = mapped_column(
        INTEGER, primary_key=True, nullable=False, autoincrement=True
    )
    msgtype: Mapped[int] = mapped_column(
        SMALLINT, ForeignKey(MsgType.msgtype), nullable=False
    )
    messageText: Mapped[str] = mapped_column(TEXT, nullable=False)
    response_metadata: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)

    def __init__(
        self,
        channelId,
        chatId,
        msgtype,
        messsageText,
        response_metadata: Optional[Dict] = None,
    ):
        self.channelId = channelId
        self.chatId = chatId
        self.msgtype = msgtype
        self.messageText = messsageText
        self.response_metadata = response_metadata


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


def add_message(
    db: Session,  # type: ignore
    channel_id: int,
    chat_id: int,
    msgtype: int,
    messageText: str,
    docs: Dict = None,
) -> int:
    try:
        message = Conversation(channel_id, chat_id, msgtype, messageText, docs)
        db.add(message)
        db.flush()
        db.refresh(message)
        db.commit()
        return message.id
    except Exception as e:
        db.rollback()
        raise Exception(str(e))


def add_new_channel(db: Session, url: str, channel_name: str, channel_profile_url: str) -> int:  # type: ignore
    yt_channel = YtChannel(url, channel_name, channel_profile_url)
    print(url)
    print(channel_name)
    print(channel_profile_url)
    try:
        db.add(yt_channel)
        db.flush()
        db.refresh(yt_channel)
        db.commit()
        return yt_channel.id
    except Exception as e:
        print("Channel already present with the same URL" + e.__str__())
        return None


def add_new_chat(db: Session, channel_id: int) -> int:  # type: ignore
    yt_chat = Chat(channel_id, "New Chat")
    db.add(yt_chat)
    db.flush()
    db.refresh(yt_chat)
    db.commit()
    return yt_chat.id


def get_video_status(db: Session, url: str) -> Optional[int]:
    """Get the current status of a video by URL."""
    try:
        ingestedObj = db.query(Ingested).filter_by(url=url).first()
        if ingestedObj:
            return ingestedObj.status
        return None
    except Exception as e:
        raise Exception(f"Error getting status for video {url}: {e}")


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


def update_chat_label(db: Session, channel_id: int, chat_id: int, label: str) -> None:  # type: ignore
    try:
        chatObj = db.query(Chat).filter_by(channelId=channel_id, id=chat_id).first()
        if chatObj:
            chatObj.previewText = label
            db.flush()
            db.refresh(chatObj)
            db.commit()
    except Exception as e:
        raise (f"Error updating label for chat {chat_id} of channel {channel_id}: {e}")


def get_title_by_url(session: Session, url: str) -> str:  # type: ignore
    try:
        result = session.execute(select(Ingested.title).where(Ingested.url == url))
        title = result.scalar_one_or_none()
        return title
    except Exception as e:
        raise Exception(f"Error retrieving title for video {url}: {e}")


def video_exists(db: Session, url: str) -> bool:  # type: ignore
    return db.query(Ingested).filter_by(url=url).first() is not None


def get_publish_date(session: Session, url: str) -> datetime.date:  # type: ignore
    try:
        result = session.execute(select(Ingested.uploadDate).where(Ingested.url == url))
        upload_date = result.scalar_one_or_none()
        return upload_date
    except Exception as e:
        raise Exception(f"Error retrieving upload date for video {url}: {e.__str__()}")


def get_channels(session: Session) -> List[Dict]:  # type: ignore
    result = session.query(YtChannel.__table__.columns).all()
    channels = [{"id": row[0], "channel_name": row[1], "img": row[3]} for row in result]
    return channels


def get_chats(session: Session, channel_id: int) -> List[Dict]:  # type: ignore
    result = session.execute(
        select(Chat.__table__.columns).where(Chat.channelId == channel_id)
    )
    channels = [{"id": row[1], "previewText": row[2]} for row in result]
    return channels


def get_a_conversation(session: Session, channel_id: int, chat_id: int):  # type: ignore
    result = session.execute(
        select(Conversation.__table__.columns)
        .where(
            (Conversation.channelId == channel_id) & (Conversation.chatId == chat_id)
        )
        .order_by(Conversation.id.asc())
    )
    conversation = [
        {
            "id": row[2],
            "msgType": row[3],
            "msgText": row[4],
            "metadata": row[5]["metadata"] if row[5] and "metadata" in row[5] else None,
        }
        for row in result
    ]
    return conversation


def get_channel_url(session: Session, id: int) -> str:  # type: ignore
    try:
        result = session.execute(select(YtChannel.url).where(YtChannel.id == id))
        url = result.scalar_one_or_none()
        print(url)
        return url
    except Exception as e:
        raise Exception(f"Error retrieving channel url: {e}")


def get_channel_name(session: Session, id: int) -> str:  # type: ignore
    try:
        result = session.execute(select(YtChannel.name).where(YtChannel.id == id))
        name = result.scalar_one_or_none()
        return name
    except Exception as e:
        raise Exception(f"Error retrieving channel name: {e}")


def get_messages(session: Session, id: int) -> str:  # type: ignore
    try:
        result = session.execute(select(YtChannel.name).where(YtChannel.id == id))
        name = result.scalar_one_or_none()
        return name
    except Exception as e:
        raise Exception(f"Error retrieving channel name: {e}")
