FROM eclipse-temurin:17-jre-jammy

RUN apt-get update && apt-get install -y --no-install-recommends curl netcat-traditional && rm -rf /var/lib/apt/lists/*

ENV DEBEZIUM_VERSION=2.5.4.Final \
    DEBEZIUM_HOME=/debezium

RUN mkdir -p $DEBEZIUM_HOME/relocation $DEBEZIUM_HOME/offsets

RUN curl -fSL -o $DEBEZIUM_HOME/debezium-connector-cassandra.jar \
    https://repo1.maven.org/maven2/io/debezium/debezium-connector-cassandra-4/${DEBEZIUM_VERSION}/debezium-connector-cassandra-4-${DEBEZIUM_VERSION}-jar-with-dependencies.jar

COPY config.properties $DEBEZIUM_HOME/config.properties
COPY run.sh $DEBEZIUM_HOME/run.sh
RUN chmod +x $DEBEZIUM_HOME/run.sh

CMD ["/debezium/run.sh"]
