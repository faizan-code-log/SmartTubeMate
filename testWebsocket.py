import asyncio
from websockets.exceptions import ConnectionClosedOK
import websockets
import json


async def test_websocket(channel_id, chat_id, query):
    url = f"ws://localhost:8000/ws/chat/{channel_id}/{chat_id}"
    response = ""
    async with websockets.connect(url) as websocket:
        print("WebSocket connection established")

        # Send a query to the WebSocket server
        await websocket.send(query)
        print(f"Sent query: {query}")

        # Wait for the response
        try:
            while True:
                ans = await websocket.recv()
                # print("Received response:", response)
                response += ans

                # Check if the end of response message is received
                if "[End of Response]" in response:
                    print(response)
                    print("End of response received, closing connection.")

        except ConnectionClosedOK:
            print(response)
            print("Connection Close Ok...")

        except Exception as e:
            print(f"Error receiving message: {e}")


if __name__ == "__main__":
    # Define your channel_id, chat_id, and the query you want to send
    channel_id = 2  # Example channel_id
    chat_id = 1  # Example chat_id
    query = "what was said by senior israel official?"  # Example query

    # Run the WebSocket test
    asyncio.run(test_websocket(channel_id, chat_id, query))
