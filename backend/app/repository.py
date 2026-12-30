"""The only module that reads or writes DynamoDB."""

import uuid
from datetime import UTC, datetime
from functools import reduce

from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

from . import aws, config


class Repository:
    def __init__(self, name: str) -> None:
        self._table = aws.dynamodb.Table(config.TABLE_PREFIX + name)

    def create(self, data: dict, id: str | None = None) -> dict | None:
        """Store a new item. Returns None if the given id is already taken."""
        item = {
            **data,
            "id": id or str(uuid.uuid4()),
            "created_at": datetime.now(UTC).isoformat(),
        }
        done = self._conditional(
            self._table.put_item, Item=item, ConditionExpression=Attr("id").not_exists()
        )
        return item if done else None

    def get(self, id: str) -> dict | None:
        return self._table.get_item(Key={"id": id}, ConsistentRead=True).get("Item")

    def find(self, field: str, value: str) -> list[dict]:
        return self._pages(
            self._table.query,
            IndexName=f"{field}-index",
            KeyConditionExpression=Key(field).eq(value),
        )

    def all(self) -> list[dict]:
        return self._pages(self._table.scan)

    def update(self, id: str, changes: dict, expect: dict | None = None) -> dict | None:
        """Update fields. Returns None if the item is gone or `expect` no longer holds.

        `expect` stops two people from acting on the same old state.
        """
        conditions = [Attr("id").exists()]
        conditions += [Attr(k).eq(v) for k, v in (expect or {}).items()]
        # Named "set" because boto3 already uses #n0 and :v0 for the conditions.
        names = {f"#set{i}": k for i, k in enumerate(changes)}
        result = self._conditional(
            self._table.update_item,
            Key={"id": id},
            UpdateExpression="SET " + ", ".join(f"#set{i} = :set{i}" for i in range(len(changes))),
            ExpressionAttributeNames=names,
            ExpressionAttributeValues={f":set{i}": v for i, v in enumerate(changes.values())},
            ConditionExpression=reduce(lambda a, b: a & b, conditions),
            ReturnValues="ALL_NEW",
        )
        return result and result["Attributes"]

    def delete(self, id: str) -> None:
        self._table.delete_item(Key={"id": id})

    @staticmethod
    def _conditional(call, **kwargs):
        try:
            return call(**kwargs)
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise

    @staticmethod
    def _pages(call, **kwargs) -> list[dict]:
        items = []
        while True:
            page = call(**kwargs)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                return items
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


users = Repository("users")
vehicles = Repository("vehicles")
garages = Repository("garages")
bookings = Repository("bookings")
jobs = Repository("jobs")
reviews = Repository("reviews")
recalls = Repository("recalls")
notifications = Repository("notifications")
# Records that belong to one vehicle.
records = {k: Repository(k) for k in ("services", "mileage", "fuel", "expenses", "documents")}
