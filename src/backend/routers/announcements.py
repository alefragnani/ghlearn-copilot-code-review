"""
Announcement endpoints for the High School Management System API
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, Optional, List
from datetime import date, datetime, timezone
from bson import ObjectId

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


def serialize_announcement(announcement: dict) -> dict:
    """Convert MongoDB document to JSON-serializable dict"""
    result = {**announcement}
    result["id"] = str(result.pop("_id"))
    return result


def require_teacher(teacher_username: Optional[str]) -> dict:
    """Validate teacher authentication and return teacher document."""
    if not teacher_username:
        raise HTTPException(status_code=401, detail="Authentication required")
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Invalid teacher credentials")
    return teacher


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/", response_model=List[Dict[str, Any]])
def get_active_announcements() -> List[Dict[str, Any]]:
    """Get all currently active announcements (public endpoint)"""
    today = date.today().isoformat()

    query = {
        "expires_at": {"$gte": today},
        "$or": [
            {"start_date": None},
            {"start_date": ""},
            {"start_date": {"$lte": today}}
        ]
    }

    return [
        serialize_announcement(ann)
        for ann in announcements_collection.find(query).sort("created_at", -1)
    ]


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(
    teacher_username: Optional[str] = Query(None)
) -> List[Dict[str, Any]]:
    """Get all announcements including expired ones - requires teacher authentication"""
    require_teacher(teacher_username)

    return [
        serialize_announcement(ann)
        for ann in announcements_collection.find().sort("expires_at", -1)
    ]


@router.post("", response_model=Dict[str, Any])
def create_announcement(
    message: str,
    expires_at: str,
    teacher_username: Optional[str] = Query(None),
    start_date: Optional[str] = None
) -> Dict[str, Any]:
    """Create a new announcement - requires teacher authentication"""
    teacher = require_teacher(teacher_username)

    try:
        date.fromisoformat(expires_at)
        if start_date:
            date.fromisoformat(start_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    announcement = {
        "message": message,
        "start_date": start_date or None,
        "expires_at": expires_at,
        "created_by": teacher_username,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    result = announcements_collection.insert_one(announcement)
    announcement["id"] = str(result.inserted_id)
    announcement.pop("_id", None)
    return announcement


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    message: str,
    expires_at: str,
    teacher_username: Optional[str] = Query(None),
    start_date: Optional[str] = None
) -> Dict[str, Any]:
    """Update an existing announcement - requires teacher authentication"""
    require_teacher(teacher_username)

    try:
        obj_id = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    try:
        date.fromisoformat(expires_at)
        if start_date:
            date.fromisoformat(start_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    result = announcements_collection.update_one(
        {"_id": obj_id},
        {"$set": {
            "message": message,
            "start_date": start_date or None,
            "expires_at": expires_at
        }}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    updated = announcements_collection.find_one({"_id": obj_id})
    return serialize_announcement(updated)


@router.delete("/{announcement_id}", response_model=Dict[str, Any])
def delete_announcement(
    announcement_id: str,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """Delete an announcement - requires teacher authentication"""
    require_teacher(teacher_username)

    try:
        obj_id = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    result = announcements_collection.delete_one({"_id": obj_id})

    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted successfully"}
