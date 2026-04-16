"""MongoDB (port of Data/Database.go)."""

from __future__ import annotations

import binascii
import logging
from typing import TYPE_CHECKING, Any, Optional

from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

if TYPE_CHECKING:
    pass

log = logging.getLogger(__name__)

_client: Optional[MongoClient] = None
_session: Any = None
db: Optional[Database] = None
users_collection: Optional[Collection] = None
players_collection: Optional[Collection] = None


def initialize_database(uri: str = "mongodb://localhost:27017/") -> None:
    global _client, _session, db
    log.info("Connecting to MongoDB...")
    _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    _client.admin.command("ping")
    _session = _client
    log.info("Connected!")
    db = _client["SGEmu"]


def create_database() -> None:
    global users_collection, players_collection
    if db is None:
        raise RuntimeError("initialize_database first")
    users_collection = db["Users"]
    players_collection = db["Players"]
    users_collection.create_index("user", unique=True, background=True)
    users_collection.create_index("email", unique=True, background=True)
    players_collection.create_index("userid", unique=True, background=True)
    n = users_collection.count_documents({})
    log.info("%d Users found!", n)


def clear_database() -> None:
    if users_collection is not None:
        users_collection.delete_many({})
    if players_collection is not None:
        players_collection.delete_many({})


def new_id() -> str:
    """Hex string of ObjectId bytes (matches Go hex.EncodeToString)."""
    oid = ObjectId()
    return binascii.hexlify(bytes(oid)).decode("ascii")


def new_iid(collection: Collection) -> int:
    """Auto-increment counter in collection (matches Go NewIID intent)."""
    doc = collection.find_one_and_update(
        {"_id": "users"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=True,
    )
    if doc is None:
        return 0
    return int(doc.get("seq", 0))


def add_auto_incrementing_field(collection: Collection) -> None:
    if collection.count_documents({"_id": "users"}) > 0:
        return
    collection.insert_one({"_id": "users", "seq": 0})
