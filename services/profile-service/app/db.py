from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase


class Database:
    client: AsyncMongoClient | None = None
    db: AsyncDatabase | None = None

    async def connect(self, uri: str, name: str) -> None:
        self.client = AsyncMongoClient(uri, serverSelectionTimeoutMS=10_000, tz_aware=True)
        self.db = self.client[name]
        await self.db.command("ping")
        # Ein Profil je Mitarbeiter
        await self.profiles.create_index(
            [("ownerId", ASCENDING)], unique=True, partialFilterExpression={"ownerId": {"$type": "string"}}
        )

    async def close(self) -> None:
        if self.client is not None:
            await self.client.close()
        self.client = None
        self.db = None

    @property
    def profiles(self) -> AsyncCollection:
        if self.db is None:
            raise RuntimeError("Datenbank ist nicht verbunden")
        return self.db["profiles"]

    @property
    def settings(self) -> AsyncCollection:
        if self.db is None:
            raise RuntimeError("Datenbank ist nicht verbunden")
        return self.db["settings"]


database = Database()
