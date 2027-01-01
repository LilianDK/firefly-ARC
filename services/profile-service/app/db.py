from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase


class Database:
    client: AsyncMongoClient | None = None  # Verbindung zum MongoDB-Server
    db: AsyncDatabase | None = None  # Datenbank, in der die Sammlungen liegen

    async def connect(self, uri: str, name: str) -> None:
        self.client = AsyncMongoClient(uri, serverSelectionTimeoutMS=10_000, tz_aware=True)
        self.db = self.client[name]
        await self.db.command("ping")
        # Ein Profil je Mitarbeiter
        await self.profiles.create_index(
            [("ownerId", ASCENDING)], unique=True, partialFilterExpression={"ownerId": {"$type": "string"}}
        )
        # Weitere Versionen des Profils: Name je Mitarbeiter eindeutig
        await self.versions.create_index([("ownerId", ASCENDING), ("nameKey", ASCENDING)], unique=True)
        # Projektreferenzen (hornet): Nummer eindeutig
        await self.references.create_index([("refnr", ASCENDING)], unique=True)
        await self.translation_log.create_index([("refId", ASCENDING)])
        # Übersetzungen von Lebensläufen: ein Eintrag je Klick auf „Übersetzen“
        await self.profile_translations.create_index([("ownerId", ASCENDING), ("run", ASCENDING)], unique=True)

    async def close(self) -> None:
        if self.client is not None:
            await self.client.close()
        self.client = None
        self.db = None

    def _collection(self, name: str) -> AsyncCollection:
        if self.db is None:
            raise RuntimeError("Datenbank ist nicht verbunden")
        return self.db[name]

    @property
    def profiles(self) -> AsyncCollection:
        return self._collection("profiles")

    @property
    def versions(self) -> AsyncCollection:
        return self._collection("profile_versions")

    @property
    def references(self) -> AsyncCollection:
        return self._collection("project_references")

    @property
    def reference_settings(self) -> AsyncCollection:
        """Bezeichnungen und Auswahllisten der Projektreferenzen, soweit Admins sie geändert haben."""
        return self._collection("reference_settings")

    @property
    def translation_log(self) -> AsyncCollection:
        """Herkunft der Übersetzungen von Projektreferenzen: Quelle, Übersetzung, Richtung, Zeit, Modell, Person."""
        return self._collection("translation_log")

    @property
    def profile_translations(self) -> AsyncCollection:
        """Herkunft der Übersetzungen eines Lebenslaufs: Richtung, Zeit, Modell, Person und Anzahl, nie die Texte."""
        return self._collection("profile_translations")

    @property
    def counters(self) -> AsyncCollection:
        """Letzte vergebene Referenznummer und der Vermerk über die Übernahme aus hornet."""
        return self._collection("counters")


database = Database()
