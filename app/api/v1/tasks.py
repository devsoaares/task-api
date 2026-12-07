from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.task import Task
from app.models.user import User
from app.schemas.errors import ProblemDetail
from app.schemas.task import TaskCreate, TaskListResponse, TaskRead, TaskUpdate

router = APIRouter()


def _owned_task(db: Session, task_id: UUID, owner_id: UUID) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.owner_id == owner_id))
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")
    return task


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ProblemDetail, "description": "Não autenticado"},
        422: {"model": ProblemDetail, "description": "Dados inválidos"},
    },
    summary="Cria uma tarefa",
)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = Task(owner_id=current_user.id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get(
    "",
    response_model=TaskListResponse,
    responses={401: {"model": ProblemDetail, "description": "Não autenticado"}},
    summary="Lista tarefas da conta autenticada",
)
def list_tasks(
    completed: bool | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskListResponse:
    filters = [Task.owner_id == current_user.id]
    if completed is not None:
        filters.append(Task.completed.is_(completed))

    items = db.scalars(
        select(Task)
        .where(*filters)
        .order_by(Task.created_at.desc(), Task.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    total = db.scalar(select(func.count()).select_from(Task).where(*filters)) or 0
    return TaskListResponse(items=list(items), total=total, limit=limit, offset=offset)


@router.get(
    "/{task_id}",
    response_model=TaskRead,
    responses={
        401: {"model": ProblemDetail, "description": "Não autenticado"},
        404: {"model": ProblemDetail, "description": "Tarefa não encontrada"},
    },
    summary="Busca uma tarefa",
)
def read_task(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    return _owned_task(db, task_id, current_user.id)


@router.patch(
    "/{task_id}",
    response_model=TaskRead,
    responses={
        401: {"model": ProblemDetail, "description": "Não autenticado"},
        404: {"model": ProblemDetail, "description": "Tarefa não encontrada"},
        422: {"model": ProblemDetail, "description": "Dados inválidos"},
    },
    summary="Atualiza parcialmente uma tarefa",
)
def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = _owned_task(db, task_id, current_user.id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ProblemDetail, "description": "Não autenticado"},
        404: {"model": ProblemDetail, "description": "Tarefa não encontrada"},
    },
    summary="Remove uma tarefa",
)
def delete_task(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    task = _owned_task(db, task_id, current_user.id)
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
