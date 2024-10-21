from typing import Union, Tuple
from pytube import Channel
from modules.configs.database import (
    add_new_channel,
    get_db_session,
    get_channels,
    get_chats,
    get_a_conversation,
)


def get_channel_name(url: str) -> Union[str, None]:
    try:
        channelObj = Channel(url)
        channel_name = channelObj.channel_name
        return channel_name
    except:
        print("Error in fetching channel name from URL")
        return None


def add_channel(url: str) -> Union[Tuple, None]:
    try:
        id = None
        channel_name = get_channel_name(url)
        if channel_name:
            for session in get_db_session():
                id = add_new_channel(session, url, channel_name)
            if id:
                return (id, channel_name)
            else:
                return ()
        else:
            raise Exception("Unable to fetch channel name from URL")
    except Exception as e:
        print(f"Error: {e.__str__()}")
        return None


def get_all_channels():
    try:
        result = None
        for session in get_db_session():
            result = get_channels(session)
        return result
    except Exception as e:
        raise Exception(f"Unable to load channels: {e.__str__()}")


def get_all_chats(channel_id: str):
    try:
        result = None
        for session in get_db_session():
            result = get_chats(session, channel_id)
        return result
    except Exception as e:
        raise Exception(f"Unable to load chats: {e.__str__()}")


def get_conversation(channel_id: int, chat_id: int):
    try:
        result = None
        for session in get_db_session():
            result = get_a_conversation(session, channel_id, chat_id)
        return result
    except Exception as e:
        raise Exception(f"Unable to get conversation: {e.__str__()}")
