"""个人资料接口。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_db, require_csrf
from app.schemas.auth import ProfileUpdateRequest, UserOut
from app.services.users import update_profile

router = APIRouter(prefix="/users", tags=["用户"])


@router.patch("/me", response_model=UserOut, summary="更新个人资料")
def patch_me(
    data: ProfileUpdateRequest,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> UserOut:
    user = update_profile(session, auth.user, data)
    return UserOut.model_validate(user)
