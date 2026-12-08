from fastapi import APIRouter

router = APIRouter()


@router.get("/ping")
async def ping_exports() -> dict:
    return {"router": "exports", "status": "ok"}