"""The API of the members module: its endpoints under /api/members, and its page."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.members import storage
from splitpay.members.models import Member
from splitpay.members.schemas import MemberDays, MemberOut, NewMember

router = APIRouter(tags=["members"])

SessionDep = Annotated[Session, Depends(get_session)]

PAGE = Path(__file__).parent / "page.html"


def find_member(session: Session, member_id: int) -> Member:
    """The member with this id, or error 404 if there isn't one."""
    member = storage.get_member(session, member_id)
    if member is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no member {member_id}"
        )
    return member


@router.get("/api/members")
def list_members(session: SessionDep) -> list[MemberOut]:
    return storage.load_members(session)


@router.post("/api/members", status_code=status.HTTP_201_CREATED)
def create_member(new: NewMember, session: SessionDep) -> MemberOut:
    try:
        return storage.add_member(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


# This route goes before /api/members/{member_id}, so that "days" isn't read as an id.
@router.get("/api/members/days")
def days_per_member(
    session: SessionDep,
    month: Annotated[
        str, Query(description="The month, as YYYY-MM", examples=["2026-11"])
    ],
) -> list[MemberDays]:
    try:
        year, month_number = storage.parse_month(month)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return storage.days_per_member(session, year, month_number)


@router.get("/api/members/{member_id}")
def read_member(member_id: int, session: SessionDep) -> MemberOut:
    return find_member(session, member_id)


@router.put("/api/members/{member_id}")
def change_member(member_id: int, new: NewMember, session: SessionDep) -> MemberOut:
    member = find_member(session, member_id)
    try:
        return storage.update_member(session, member, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.delete("/api/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(member_id: int, session: SessionDep) -> None:
    member = find_member(session, member_id)
    try:
        storage.delete_member(session, member)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.get("/members", response_class=HTMLResponse, include_in_schema=False)
def members_page() -> str:
    """The web page of the members module."""
    return PAGE.read_text(encoding="utf-8")
