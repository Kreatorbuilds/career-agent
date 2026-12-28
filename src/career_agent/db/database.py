"""The private database, with every kind of record."""

from career_agent.db.agents import AgentRecords
from career_agent.db.changes import ChangeRecords
from career_agent.db.topics import TopicRecords


class Database(AgentRecords, ChangeRecords, TopicRecords):
    pass
