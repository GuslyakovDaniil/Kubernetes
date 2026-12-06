FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml .
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp package -DskipTests
FROM eclipse-temurin:21-jdk-alpine AS runtime
RUN jlink --add-modules java.base,java.desktop,java.logging,java.naming,java.management,java.instrument,java.security.jgss,java.sql,java.net.http,jdk.unsupported,jdk.crypto.ec,jdk.management \
    --strip-debug --no-man-pages --no-header-files --compress=2 --output /opt/jre
FROM alpine:3.22
RUN apk add --no-cache libstdc++ && addgroup -S -g 10001 app && adduser -S -u 10001 -G app app
COPY --from=runtime /opt/jre /opt/jre
WORKDIR /app
COPY --from=build --chown=app:app /build/target/sentiment-api-1.0.0.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["/opt/jre/bin/java","-Xms64m","-Xmx192m","-XX:+UseSerialGC","-jar","/app/app.jar"]
