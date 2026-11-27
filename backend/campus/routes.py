from fastapi import APIRouter, Request

from backend.campus.config import CampusSettings


router = APIRouter(prefix="/api/campus", tags=["Campus"])


@router.get("/info")
def campus_info(request: Request) -> dict[str, str]:
    """Return the identity of this campus API instance."""
    settings: CampusSettings = request.app.state.settings

    return {
        "campus_id": settings.campus_id,
        "service": settings.service_name,
    }
