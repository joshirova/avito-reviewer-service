# app/main.py

from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from app.database import Base, engine, SessionLocal
from fastapi.middleware.cors import CORSMiddleware
from app.schemas import UserCreate, UserResponse
from app.models import User
from app.models import User, Team
from fastapi import HTTPException
from app.schemas import (
    UserCreate,
    UserResponse,
    TeamCreate,
    TeamResponse,
    TeamMemberAdd,
    PullRequestCreate,
    PullRequestResponse,
    ReviewerReplaceRequest
)
from app.models import User, Team, PullRequest

# Создаём все таблицы при запуске (подходит для SQLite и тестового задания)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Avito Reviewer Assignment Service",
    description="Сервис автоматического назначения ревьюеров на Pull Request’ы",
    version="0.1.0"
)

# Разрешаем CORS (на всякий случай, не обязательно, но безвредно)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Зависимость для получения сессии БД
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Эндпоинт для проверки здоровья сервиса
@app.get("/health", summary="Проверка работоспособности")
def health_check():
    return {"status": "ok", "service": "reviewer-assignment"}

@app.post("/users/", response_model=UserResponse, summary="Создать пользователя")
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = User(name=user.name, isActive=user.isActive)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/teams/", response_model=TeamResponse, summary="Создать команду")
def create_team(team: TeamCreate, db: Session = Depends(get_db)):
    db_team = Team(name=team.name)
    db.add(db_team)
    db.commit()
    db.refresh(db_team)
    return db_team

@app.post("/teams/{team_name}/members", summary="Добавить пользователя в команду")
def add_member_to_team(team_name: str, member: TeamMemberAdd, db: Session = Depends(get_db)):
    # Проверяем, существует ли команда
    team = db.query(Team).filter(Team.name == team_name).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    
    # Проверяем, существует ли пользователь
    user = db.query(User).filter(User.id == member.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Добавляем в связь многие-ко-многим
    if user not in team.members:
        team.members.append(user)
        db.commit()
    
    return {"message": f"User {user.name} added to team {team_name}"}

import random
from typing import List

@app.post("/pull-requests/", response_model=PullRequestResponse, summary="Создать Pull Request с автоматическим назначением ревьюеров")
def create_pull_request(pr: PullRequestCreate, db: Session = Depends(get_db)):
    # 1. Проверяем, существует ли автор
    author = db.query(User).filter(User.id == pr.author_id).first()
    if not author:
        raise HTTPException(status_code=404, detail="Author not found")

    # 2. Находим все команды автора
    teams = db.query(Team).join(Team.members).filter(User.id == pr.author_id).all()

    # 3. Собираем всех активных участников из этих команд, кроме автора
    candidate_reviewers = set()
    for team in teams:
        for member in team.members:
            if member.id != author.id and member.isActive:
                candidate_reviewers.add(member)

    candidate_reviewers = list(candidate_reviewers)

    # 4. Выбираем до 2 случайных
    reviewers = random.sample(
        candidate_reviewers,
        min(2, len(candidate_reviewers))
    ) if candidate_reviewers else []

    # 5. Создаём PR
    db_pr = PullRequest(
        title=pr.title,
        author_id=pr.author_id,
        status="OPEN"
    )
    db.add(db_pr)
    db.commit()
    db.refresh(db_pr)

    # 6. Назначаем ревьюеров
    db_pr.reviewers = reviewers
    db.commit()

    return db_pr

@app.get("/pull-requests/reviewers/{reviewer_id}", response_model=List[PullRequestResponse])
def get_prs_by_reviewer(reviewer_id: int, db: Session = Depends(get_db)):
    prs = db.query(PullRequest).join(PullRequest.reviewers).filter(User.id == reviewer_id).all()
    return prs

@app.post("/pull-requests/{pr_id}/merge", response_model=PullRequestResponse)
def merge_pull_request(pr_id: int, db: Session = Depends(get_db)):
    pr = db.query(PullRequest).filter(PullRequest.id == pr_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")
    
    pr.status = "MERGED"
    db.commit()
    db.refresh(pr)
    return pr

@app.post("/pull-requests/{pr_id}/reviewers/replace", summary="Переназначить одного ревьюера")
def replace_reviewer(
    pr_id: int,
    request: ReviewerReplaceRequest,  # ← принимаем тело запроса
    db: Session = Depends(get_db)
):
    reviewer_id_to_replace = request.reviewer_id_to_replace  # ← берём из тела

    # 1. Найти PR
    pr = db.query(PullRequest).filter(PullRequest.id == pr_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")
    
    # 2. Нельзя менять ревьюеров у MERGED PR
    if pr.status == "MERGED":
        raise HTTPException(status_code=400, detail="Cannot change reviewers after merge")

    # 3. Убедиться, что reviewer_id_to_replace — текущий ревьюер
    current_reviewer_ids = [r.id for r in pr.reviewers]
    if reviewer_id_to_replace not in current_reviewer_ids:
        raise HTTPException(status_code=400, detail="Specified user is not a reviewer of this PR")

    # 4. Найти заменяемого ревьюера
    old_reviewer = db.query(User).filter(User.id == reviewer_id_to_replace).first()
    if not old_reviewer:
        raise HTTPException(status_code=404, detail="Reviewer not found")

    # 5. Найти все команды заменяемого ревьюера
    teams_of_old = db.query(Team).join(Team.members).filter(User.id == old_reviewer.id).all()

    # 6. Собрать кандидатов: активные участники этих команд, кроме:
    #    - самого заменяемого
    #    - автора PR
    candidates = set()
    for team in teams_of_old:
        for member in team.members:
            if member.id != old_reviewer.id and member.id != pr.author_id and member.isActive:
                candidates.add(member)
    candidates = list(candidates)

    # 7. Выбрать нового ревьюера (или никого)
    new_reviewer = None
    if candidates:
        new_reviewer = random.choice(candidates)

    # 8. Обновить список ревьюеров
    new_reviewer_list = [r for r in pr.reviewers if r.id != reviewer_id_to_replace]
    if new_reviewer:
        new_reviewer_list.append(new_reviewer)

    pr.reviewers = new_reviewer_list
    db.commit()

    return {
        "message": f"Reviewer {old_reviewer.name} replaced with {new_reviewer.name if new_reviewer else 'no one'}",
        "pr_id": pr_id,
        "reviewers": [{"id": r.id, "name": r.name} for r in pr.reviewers]
    }

@app.post("/pull-requests/{pr_id}/merge", response_model=PullRequestResponse, summary="Merge Pull Request (идемпотентный)")
def merge_pull_request(pr_id: int, db: Session = Depends(get_db)):
    pr = db.query(PullRequest).filter(PullRequest.id == pr_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="PR not found")
    
    # Идемпотентность: если уже MERGED — просто вернуть
    if pr.status != "MERGED":
        pr.status = "MERGED"
        db.commit()
    
    db.refresh(pr)
    return pr

@app.get("/reviewers/{reviewer_id}/pull-requests", response_model=List[PullRequestResponse], summary="Получить список PR, где пользователь — ревьюер")
def get_pull_requests_by_reviewer(reviewer_id: int, db: Session = Depends(get_db)):
    prs = (
        db.query(PullRequest)
        .join(PullRequest.reviewers)
        .filter(User.id == reviewer_id)
        .all()
    )
    return prs