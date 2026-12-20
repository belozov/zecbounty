from sqlalchemy import (
    Column as C,
    String as Str,
    Integer as Int,
    BigInteger as Big,
    ForeignKey as FK,
    UniqueConstraint as U,
    create_engine,
    text,
    Index,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import DB, SCHEMA, now, uid

engine = create_engine(
    DB, connect_args={"options": f"-csearch_path={SCHEMA}"}, pool_pre_ping=True
)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def pk():
    return C(Str, primary_key=True, default=uid)


def string():
    return C(Str, nullable=False)


def clock():
    return C(Big, default=now, nullable=False)


def ref(name, optional=False):
    return C(Str, FK(name + ".id"), nullable=optional)


class Member(Base):
    __tablename__ = "members"
    id = pk()
    name = string()
    role = string()


class Login(Base):
    __tablename__ = "credentials"
    id = pk()
    user = ref("members")
    kind = string()
    expires = C(Big, nullable=False)


class Task(Base):
    __tablename__ = "tasks"
    id = pk()
    title = string()
    repo = string()
    issue = C(Str)
    description = string()
    criteria = C(JSONB, nullable=False)
    author = ref("members")
    council = C(JSONB, nullable=False)
    target = C(Big, nullable=False)
    fund_by = C(Big)
    work_by = C(Big)
    window = C(Int)
    created = clock()
    state = string()
    developer = ref("members", True)
    sub = C(Str)
    version = C(Int, default=1)
    icon = C(Int, default=0)
    sim_revision = C(Int, default=1)


class Application(Base):
    __tablename__ = "applications"
    id = pk()
    task = ref("tasks")
    user = ref("members")
    __table_args__ = (U("task", "user"),)


class Submission(Base):
    __tablename__ = "submissions"
    id = pk()
    task = ref("tasks")
    pr = string()
    base = string()
    head = string()
    recipient = string()
    snapshot = C(JSONB)
    created = clock()
    stale = C(Big)
    __table_args__ = (U("task", "pr", "base", "head"),)


class Round(Base):
    __tablename__ = "rounds"
    id = pk()
    task = ref("tasks")
    sub = ref("submissions", True)
    seats = C(JSONB)
    deadline = C(Big)
    created = clock()
    outcome = C(Str)
    result = C(JSONB)
    closed = C(Big)
    __table_args__ = (
        Index(
            "one_open_round",
            "task",
            unique=True,
            postgresql_where=text("closed IS NULL"),
        ),
    )


class Vote(Base):
    __tablename__ = "votes"
    id = pk()
    round = ref("rounds")
    user = ref("members")
    choice = string()
    __table_args__ = (U("round", "user"),)


class Invoice(Base):
    __tablename__ = "invoices"
    id = pk()
    task = ref("tasks")
    user = ref("members")
    purpose = string()
    sub = ref("submissions", True)
    address = C(Str, unique=True)
    amount = C(Big)
    seen = C(Big, default=0)
    confirmed = C(Big, default=0)
    credited = C(Big, default=0)
    expires = C(Big)
    created = clock()
    state = string()
    flag = C(Str)
    checked = C(Big, default=0)
    lease = C(Big, default=0)
    __table_args__ = (
        Index(
            "one_review_buyer",
            "sub",
            unique=True,
            postgresql_where=text("state IN ('pending','paid')"),
        ),
    )


class Job(Base):
    __tablename__ = "jobs"
    id = pk()
    invoice = C(Str, FK("invoices.id"), unique=True)
    sub = C(Str, FK("submissions.id"), unique=True)
    body = C(JSONB)
    order = C(Str, unique=True)
    status = string()
    result = C(JSONB)
    created = clock()
    lease = C(Big, default=0)
    attempts = C(Int, default=0)
    started = C(Big)


class Payout(Base):
    __tablename__ = "payouts"
    id = pk()
    task = ref("tasks")
    sub = ref("submissions")
    decision = ref("rounds")
    recipient = string()
    amount = C(Big)
    state = string()
    created = clock()
    height = C(Big)
    txid = C(Str, unique=True)
    checked = C(Big, default=0)
    __table_args__ = (
        Index(
            "one_payout", "task", unique=True, postgresql_where=text("state <> 'void'")
        ),
    )


class Event(Base):
    __tablename__ = "events"
    id = pk()
    task = ref("tasks")
    at = clock()
    message = string()
    feedback = ref("submissions", True)


class RequestKey(Base):
    __tablename__ = "requests"
    id = pk()
    fingerprint = string()
    resource = string()


class Meta(Base):
    __tablename__ = "metadata"
    id = pk()
    value = C(Big)
