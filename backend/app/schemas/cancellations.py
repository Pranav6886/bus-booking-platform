from pydantic import BaseModel, ConfigDict


class CancellationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = None
    guest_access_token: str | None = None
