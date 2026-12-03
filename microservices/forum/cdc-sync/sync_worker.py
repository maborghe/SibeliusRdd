import json
import logging
import os
import sys
import time
from datetime import datetime, timezone

from elasticsearch import Elasticsearch
from kafka import KafkaConsumer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("forum-cdc-sync")

KAFKA_BOOTSTRAP_SERVERS = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092").split(",")
KAFKA_TOPIC = os.environ.get("KAFKA_TOPIC", "forum.forum.messages")
KAFKA_GROUP_ID = os.environ.get("KAFKA_GROUP_ID", "forum-cdc-elasticsearch-sync")
ELASTICSEARCH_HOSTS = os.environ.get("ELASTICSEARCH_HOSTS", "http://elasticsearch:9200")
INDEX_NAME = os.environ.get("ELASTICSEARCH_INDEX", "forum_messages")


def wait_for_elasticsearch(es: Elasticsearch):
    logger.info("Connecting to Elasticsearch at %s...", ELASTICSEARCH_HOSTS)
    while True:
        try:
            if es.ping():
                logger.info("Connected to Elasticsearch.")
                break
        except Exception as e:
            logger.info("Waiting for Elasticsearch (%s)...", e)
        time.sleep(2)


def ensure_index(es: Elasticsearch):
    mapping = {
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "chat_id": {"type": "keyword"},
                "author": {
                    "type": "text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                },
                "message": {"type": "text"},
                "created_at": {"type": "date"},
            }
        }
    }
    try:
        if not es.indices.exists(index=INDEX_NAME):
            es.indices.create(index=INDEX_NAME, body=mapping)
            logger.info("Created Elasticsearch index '%s'.", INDEX_NAME)
        else:
            logger.info("Elasticsearch index '%s' already exists.", INDEX_NAME)
    except Exception as e:
        logger.warning("Error checking/creating index '%s': %s", INDEX_NAME, e)


def create_kafka_consumer() -> KafkaConsumer:
    logger.info("Connecting to Kafka at %s for topic '%s'...", KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC)
    while True:
        try:
            consumer = KafkaConsumer(
                KAFKA_TOPIC,
                bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                group_id=KAFKA_GROUP_ID,
                auto_offset_reset="earliest",
                enable_auto_commit=True,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            )
            logger.info("Kafka consumer subscribed to '%s'.", KAFKA_TOPIC)
            return consumer
        except Exception as e:
            logger.info("Waiting for Kafka (%s)...", e)
            time.sleep(2)


def format_created_at(raw_val):
    if raw_val is None:
        return datetime.now(timezone.utc).isoformat()
    if isinstance(raw_val, (int, float)):
        # Epoch timestamp (milliseconds or seconds)
        if raw_val > 1e11:
            return datetime.fromtimestamp(raw_val / 1000.0, tz=timezone.utc).isoformat()
        return datetime.fromtimestamp(raw_val, tz=timezone.utc).isoformat()
    if isinstance(raw_val, str):
        return raw_val
    return str(raw_val)


def unwrap(data: dict) -> dict:
    """Debezium's Cassandra connector wraps each column as {"value": ..., "deletion_ts": ..., "set": ...}."""
    return {
        k: (v["value"] if isinstance(v, dict) and "value" in v else v)
        for k, v in data.items()
    }


def process_cdc_event(es: Elasticsearch, record: dict):
    payload = record.get("payload", record)
    op = payload.get("op")
    after = payload.get("after")
    before = payload.get("before")

    # In Debezium:
    # 'c' = create, 'u' = update, 'r' = read/snapshot, 'd' = delete
    # (the Cassandra connector reports inserts as 'i')
    if op in ("c", "i", "u", "r") or (op is None and after):
        data = unwrap(after or payload)
        msg_id = data.get("message_id") or data.get("id")
        if not msg_id:
            logger.warning("Skipping event with no message_id: %s", payload)
            return

        doc = {
            "id": str(msg_id),
            "chat_id": str(data.get("chat_id", "")),
            "author": data.get("author", ""),
            "message": data.get("message", ""),
            "created_at": format_created_at(data.get("created_at")),
        }
        es.index(index=INDEX_NAME, id=str(msg_id), document=doc)
        logger.info("Indexed message id=%s author='%s' chat_id=%s", msg_id, doc["author"], doc["chat_id"])
    elif op == "d":
        data = unwrap(before or after or payload)
        msg_id = data.get("message_id") or data.get("id")
        if msg_id:
            try:
                es.delete(index=INDEX_NAME, id=str(msg_id))
                logger.info("Deleted message id=%s from index", msg_id)
            except Exception as e:
                logger.warning("Failed to delete message id=%s: %s", msg_id, e)


def main():
    es = Elasticsearch(ELASTICSEARCH_HOSTS)
    wait_for_elasticsearch(es)
    ensure_index(es)

    consumer = create_kafka_consumer()
    logger.info("Starting message consumption loop...")
    for msg in consumer:
        try:
            process_cdc_event(es, msg.value)
        except Exception as e:
            logger.exception("Error processing event: %s", e)


if __name__ == "__main__":
    main()
