"""Read-only verification for the disposable Postman stack."""
import json
from collections import Counter
from importlib.metadata import version
from platform import python_version

from sqlalchemy import select, text

from backend.app.core.config import settings
from backend.app.database.mongodb import get_mongo_db
from backend.app.database.mysql import SessionLocal
from backend.app.models import Decision, Operation, Session, SystemEvent, Task
from simulator.generators.data_generator import SimulationGenerator


def verify():
    if settings.ENVIRONMENT != "testing":
        raise RuntimeError("Requires isolated test services")
    expected = SimulationGenerator(seed=42, scale="small").generate()
    counts = {}
    with SessionLocal() as sql:
        mysql_version = sql.scalar(text("SELECT VERSION()"))
        for key, model, column in (
            ("sessions", Session, Session.session_id),
            ("tasks", Task, Task.task_id),
            ("operations", Operation, Operation.operation_id),
            ("decisions", Decision, Decision.decision_id),
            ("system_events", SystemEvent, SystemEvent.event_id),
        ):
            rows = sql.execute(select(column, model.provenance)).all()
            wanted = {(r[column.key], "SIMULATED") for r in getattr(expected, key)}
            if set(rows) != wanted:
                raise ValueError(f"Unexpected {key} after CRUD")
            counts[key] = len(rows)

    mongo = get_mongo_db()
    for name, field in (("detections", "detection_id"), ("telemetry_logs", "telemetry_id")):
        docs = mongo[name].find({}, {field: 1, "session_id": 1, "provenance": 1})
        actual = Counter((r[field], r["session_id"], r["provenance"]) for r in docs)
        wanted = Counter((r[field], r["session_id"], "SIMULATED") for r in getattr(expected, name))
        if actual != wanted:
            raise ValueError(f"Unexpected {name} after CRUD")
        counts[name] = sum(actual.values())

    return {
        "seed": expected.seed, "scale": expected.scale, "provenance": "SIMULATED",
        "counts": counts, "mysql": mysql_version,
        "mongodb": mongo.client.server_info()["version"],
        "python": python_version(), "fastapi": version("fastapi"),
    }


if __name__ == "__main__":
    print(json.dumps(verify()))
