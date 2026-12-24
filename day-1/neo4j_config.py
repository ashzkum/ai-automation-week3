
import os
import ssl
import certifi

from pathlib import Path
from dotenv import load_dotenv
from neo4j import GraphDatabase


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(
    BASE_DIR / ".env",
    override=True,
    interpolate=False
)


def get_driver():

    uri = os.getenv("NEO4J_URI", "")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")

    if not all([uri, username, password]):
        raise ValueError("Neo4j credentials missing")

    if not uri.startswith("neo4j+s://"):
        raise ValueError("Expected Neo4j AuraDB URI")

    ssl_context = ssl.create_default_context(
        cafile=certifi.where()
    )

    uri = uri.replace(
        "neo4j+s://",
        "neo4j://",
        1
    )

    driver = GraphDatabase.driver(
        uri,
        auth=(username, password),
        ssl_context=ssl_context,
        encrypted=True
    )

    return driver


def get_database():

    return os.getenv(
        "NEO4J_DATABASE",
        "neo4j"
    )
