from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from w40k.db.session import Database


def get_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency: a read-only session on the current unit database."""
    db: Database = request.app.state.db
    if not db.ready:
        raise HTTPException(503, "Unit data is still loading, try again shortly")
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
