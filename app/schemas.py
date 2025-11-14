# app/schemas.py

from pydantic import BaseModel
from typing import Optional, List

class UserCreate(BaseModel):
    name: str
    isActive: bool = True

class UserResponse(BaseModel):
    id: int
    name: str
    isActive: bool

    class Config:
        from_attributes = True

class TeamCreate(BaseModel):
    name: str

class TeamResponse(BaseModel):
    name: str

    class Config:
        from_attributes = True

class TeamMemberAdd(BaseModel):
    user_id: int

class PullRequestCreate(BaseModel):
    title: str
    author_id: int

class PullRequestResponse(BaseModel):
    id: int
    title: str
    author_id: int
    status: str
    reviewers: List[UserResponse]

    class Config:
        from_attributes = True

class ReviewerReplaceRequest(BaseModel):
    reviewer_id_to_replace: int