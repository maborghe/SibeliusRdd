#!/usr/bin/env bash
set -e

echo "Waiting for Cassandra CQL on ${CASSANDRA_HOST:-127.0.0.1}:${CASSANDRA_PORT:-9042}..."
while ! nc -z "${CASSANDRA_HOST:-127.0.0.1}" "${CASSANDRA_PORT:-9042}"; do
  sleep 2
done
echo "Cassandra is reachable on CQL port."

echo "Waiting for Kafka on ${KAFKA_HOST:-kafka}:${KAFKA_PORT:-9092}..."
while ! nc -z "${KAFKA_HOST:-kafka}" "${KAFKA_PORT:-9092}"; do
  sleep 2
done
echo "Kafka is reachable."

CASS_CONF="${CASSANDRA_CONFIG:-/var/lib/cassandra/conf/cassandra.yaml}"
while [ ! -f "$CASS_CONF" ]; do
  echo "Waiting for $CASS_CONF to be available..."
  sleep 2
done

mkdir -p /var/lib/cassandra/cdc_relocation /var/lib/cassandra/debezium_offsets

echo "Starting Debezium Cassandra 4 connector..."
exec java \
  -Dcassandra.storagedir=/var/lib/cassandra \
  --add-exports java.base/jdk.internal.misc=ALL-UNNAMED \
  --add-exports java.base/jdk.internal.ref=ALL-UNNAMED \
  --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
  --add-exports java.management.rmi/com.sun.jmx.remote.internal.rmi=ALL-UNNAMED \
  --add-exports java.rmi/sun.rmi.registry=ALL-UNNAMED \
  --add-exports java.rmi/sun.rmi.server=ALL-UNNAMED \
  --add-exports java.sql/java.sql=ALL-UNNAMED \
  --add-opens java.base/java.lang.module=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.loader=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.ref=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.reflect=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.math=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.module=ALL-UNNAMED \
  --add-opens java.base/jdk.internal.util.jar=ALL-UNNAMED \
  --add-opens=java.base/sun.nio.ch=ALL-UNNAMED \
  --add-opens jdk.management/com.sun.management.internal=ALL-UNNAMED \
  --add-opens=java.base/java.io=ALL-UNNAMED \
  -jar /debezium/debezium-connector-cassandra.jar /debezium/config.properties
