from pydantic import BaseModel


class MetadataListResponse(BaseModel):
    items: list[str]