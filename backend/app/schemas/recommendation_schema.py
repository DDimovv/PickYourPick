from typing import List

from pydantic import BaseModel, Field


class HeroRecommendationRequest(BaseModel):
    allied_heroes: List[str] = Field(
        ...,
        min_length=1,
        description="List of allied heroes",
    )
    enemy_heroes: List[str] = Field(
        ...,
        min_length=1,
        description="List of enemy heroes",
    )


class HeroRecommendationResponse(BaseModel):
    recommended_heroes: List[str]
    explanation: str
    source: str = "local_recommender"



class ItemRecommendationRequest(BaseModel):
    hero: str = Field(..., description="Current hero")
    current_items: List[str] = Field(..., description="Current items")
    gold: int = Field(..., ge=0, description="Current gold")
    minute: int = Field(..., description="Current minute in the game")
    enemy_heroes: List[str] = Field(..., description="List of enemy heroes")


class ItemRecommendationResponse(BaseModel):
    recommended_item: str
    explanation: str
    source: str = "local_recommender"
