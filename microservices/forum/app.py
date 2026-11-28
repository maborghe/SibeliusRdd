import os
import threading
import uuid
from datetime import datetime, timezone

from cassandra.cluster import Cluster
from elasticsearch import Elasticsearch
from flask import Flask, jsonify, request

app = Flask(__name__)

CASSANDRA_HOSTS = os.environ.get("CASSANDRA_HOSTS", "cassandra").split(",")
CASSANDRA_PORT = int(os.environ.get("CASSANDRA_PORT", "9042"))
KEYSPACE = os.environ.get("CASSANDRA_KEYSPACE", "forum")
ELASTICSEARCH_HOSTS = os.environ.get("ELASTICSEARCH_HOSTS", "http://elasticsearch:9200")
ELASTICSEARCH_INDEX = os.environ.get("ELASTICSEARCH_INDEX", "forum_messages")

MAX_CHAT_NAME_LENGTH = 100
MAX_AUTHOR_LENGTH = 100
MAX_MESSAGE_LENGTH = 2000
DEFAULT_MESSAGES_LIMIT = 50
MAX_MESSAGES_LIMIT = 200

_session = None
_lock = threading.Lock()

_es_client = None
_es_lock = threading.Lock()


def get_es_client():
    """Connect lazily to Elasticsearch."""
    global _es_client
    with _es_lock:
        if _es_client is None:
            _es_client = Elasticsearch(ELASTICSEARCH_HOSTS)
        return _es_client


def get_session():
    """Connect lazily so the service can start before Cassandra is ready."""
    global _session
    with _lock:
        if _session is None:
            cluster = Cluster(CASSANDRA_HOSTS, port=CASSANDRA_PORT)
            session = cluster.connect()
            session.execute(
                f"CREATE KEYSPACE IF NOT EXISTS {KEYSPACE} "
                "WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1}"
            )
            session.set_keyspace(KEYSPACE)
            session.execute(
                "CREATE TABLE IF NOT EXISTS chats ("
                "chat_id uuid PRIMARY KEY, name text, created_at timestamp)"
            )
            # One partition per chat; messages are clustered by creation date
            # (newest first), with message_id breaking ties between messages
            # created at the same millisecond.
            session.execute(
                "CREATE TABLE IF NOT EXISTS messages ("
                "chat_id uuid, created_at timestamp, message_id uuid, author text, message text, "
                "PRIMARY KEY ((chat_id), created_at, message_id)) "
                "WITH CLUSTERING ORDER BY (created_at DESC, message_id ASC) "
                "AND cdc = true"
            )
            try:
                session.execute("ALTER TABLE messages WITH cdc = true")
            except Exception:
                pass
            _session = session
        return _session


def _chat_json(row):
    return {"id": str(row.chat_id), "name": row.name, "created_at": row.created_at.isoformat()}


def _message_json(row):
    return {
        "id": str(row.message_id),
        "chat_id": str(row.chat_id),
        "author": row.author,
        "message": row.message,
        "created_at": row.created_at.isoformat(),
    }


def _parse_chat_id(chat_id):
    try:
        return uuid.UUID(chat_id)
    except ValueError:
        return None


def _storage_error():
    app.logger.exception("forum storage error")
    return jsonify({"error": "storage unavailable"}), 503


@app.route("/forum/chats", methods=["POST"])
def create_chat():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "request body must be a JSON object"}), 400

    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "'name' is required"}), 400
    if len(name) > MAX_CHAT_NAME_LENGTH:
        return jsonify({"error": "'name' is too long"}), 400

    chat = {"id": uuid.uuid4(), "name": name.strip(), "created_at": datetime.now(timezone.utc)}
    try:
        get_session().execute(
            "INSERT INTO chats (chat_id, name, created_at) VALUES (%s, %s, %s)",
            (chat["id"], chat["name"], chat["created_at"]),
        )
    except Exception:
        return _storage_error()

    return jsonify({**chat, "id": str(chat["id"]), "created_at": chat["created_at"].isoformat()}), 201


@app.route("/forum/chats", methods=["GET"])
def list_chats():
    try:
        rows = get_session().execute("SELECT chat_id, name, created_at FROM chats")
        chats = sorted((_chat_json(r) for r in rows), key=lambda c: c["created_at"])
    except Exception:
        return _storage_error()
    return jsonify(chats)


@app.route("/forum/chats/<chat_id>/messages", methods=["POST"])
def insert_message(chat_id):
    chat_uuid = _parse_chat_id(chat_id)
    if chat_uuid is None:
        return jsonify({"error": "invalid chat id"}), 400

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "request body must be a JSON object"}), 400

    author = body.get("author")
    message = body.get("message")
    if not isinstance(author, str) or not author.strip():
        return jsonify({"error": "'author' is required"}), 400
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "'message' is required"}), 400
    if len(author) > MAX_AUTHOR_LENGTH or len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": "'author' or 'message' is too long"}), 400

    entry = {
        "id": uuid.uuid4(),
        "chat_id": chat_uuid,
        "author": author.strip(),
        "message": message.strip(),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        session = get_session()
        if session.execute("SELECT chat_id FROM chats WHERE chat_id = %s", (chat_uuid,)).one() is None:
            return jsonify({"error": "chat not found"}), 404
        session.execute(
            "INSERT INTO messages (chat_id, created_at, message_id, author, message) "
            "VALUES (%s, %s, %s, %s, %s)",
            (chat_uuid, entry["created_at"], entry["id"], entry["author"], entry["message"]),
        )
    except Exception:
        return _storage_error()

    return (
        jsonify(
            {
                **entry,
                "id": str(entry["id"]),
                "chat_id": str(chat_uuid),
                "created_at": entry["created_at"].isoformat(),
            }
        ),
        201,
    )


@app.route("/forum/chats/<chat_id>/messages", methods=["GET"])
def list_messages(chat_id):
    chat_uuid = _parse_chat_id(chat_id)
    if chat_uuid is None:
        return jsonify({"error": "invalid chat id"}), 400

    try:
        limit = int(request.args.get("limit", DEFAULT_MESSAGES_LIMIT))
    except ValueError:
        return jsonify({"error": "'limit' must be an integer"}), 400
    if not 1 <= limit <= MAX_MESSAGES_LIMIT:
        return jsonify({"error": f"'limit' must be between 1 and {MAX_MESSAGES_LIMIT}"}), 400

    try:
        session = get_session()
        if session.execute("SELECT chat_id FROM chats WHERE chat_id = %s", (chat_uuid,)).one() is None:
            return jsonify({"error": "chat not found"}), 404
        # Single-partition read; rows come back already sorted newest first.
        rows = session.execute(
            "SELECT chat_id, created_at, message_id, author, message FROM messages "
            "WHERE chat_id = %s LIMIT %s",
            (chat_uuid, limit),
        )
        messages = [_message_json(r) for r in rows]
    except Exception:
        return _storage_error()

    return jsonify(messages)


@app.route("/forum/messages/search", methods=["GET"])
def search_messages():
    query = request.args.get("q")
    if not query or not query.strip():
        return jsonify({"error": "'q' query parameter is required"}), 400

    query = query.strip()
    if len(query) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": "'q' is too long"}), 400

    try:
        limit = int(request.args.get("limit", DEFAULT_MESSAGES_LIMIT))
    except ValueError:
        return jsonify({"error": "'limit' must be an integer"}), 400
    if not 1 <= limit <= MAX_MESSAGES_LIMIT:
        return jsonify({"error": f"'limit' must be between 1 and {MAX_MESSAGES_LIMIT}"}), 400

    try:
        es = get_es_client()
        response = es.search(
            index=ELASTICSEARCH_INDEX,
            query={
                "multi_match": {
                    "query": query,
                    "fields": ["message^2", "author"],
                    "fuzziness": "AUTO",
                }
            },
            size=limit,
        )
        hits = response.get("hits", {}).get("hits", [])
        results = []
        for hit in hits:
            src = hit.get("_source", {})
            results.append(
                {
                    "id": src.get("id"),
                    "chat_id": src.get("chat_id"),
                    "author": src.get("author"),
                    "message": src.get("message"),
                    "created_at": src.get("created_at"),
                    "score": hit.get("_score"),
                }
            )
        return jsonify(results)
    except Exception:
        app.logger.exception("forum search error")
        return jsonify({"error": "search service unavailable"}), 503


@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
