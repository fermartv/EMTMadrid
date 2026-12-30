import asyncio
import os

import aiohttp
from dotenv import load_dotenv

from emt_madrid import EMTAccountClient

# Load environment variables from .env file
load_dotenv()

STOP = 72
LINES = ["27", "150"]


if __name__ == "__main__":

    async def main():
        # Get required environment variables
        email = os.getenv("EMT_API_EMAIL")
        password = os.getenv("EMT_API_PASSWORD")
        if not email or not password:
            raise ValueError(
                "EMT_API_EMAIL and EMT_API_PASSWORD environment variables must be set"
            )

        # One client serves every stop with a single login
        async with aiohttp.ClientSession() as session:
            account = EMTAccountClient(email, password, session)

            print(await account.get_arrivals(STOP, LINES))

            for incident in await account.get_incidents(LINES):
                print(incident.title)

    asyncio.run(main())
