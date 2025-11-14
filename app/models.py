# app/models.py

from sqlalchemy import Column, Integer, String, Boolean, Enum, ForeignKey, Table
from sqlalchemy.orm import relationship
from app.database import Base

# Статус PR
PRStatus = Enum("OPEN", "MERGED", name="pr_status")

# Связь многие-ко-многим: Team <-> User
team_members = Table(
    "team_members",
    Base.metadata,
    Column("team_name", String, ForeignKey("teams.name"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
)

# Связь многие-ко-многим: PR <-> Reviewers
pr_reviewers = Table(
    "pr_reviewers",
    Base.metadata,
    Column("pr_id", Integer, ForeignKey("pull_requests.id"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    isActive = Column(Boolean, default=True)

    # Связи
    teams = relationship("Team", secondary=team_members, back_populates="members")
    reviewed_prs = relationship("PullRequest", secondary=pr_reviewers, back_populates="reviewers")

class Team(Base):
    __tablename__ = "teams"

    name = Column(String, primary_key=True, index=True)

    members = relationship("User", secondary=team_members, back_populates="teams")

class PullRequest(Base):
    __tablename__ = "pull_requests"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    author_id = Column(Integer, ForeignKey("users.id"))
    status = Column(PRStatus, default="OPEN")

    # Связи
    author = relationship("User", foreign_keys=[author_id])
    reviewers = relationship("User", secondary=pr_reviewers, back_populates="reviewed_prs")