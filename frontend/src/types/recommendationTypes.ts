export interface HeroRecommendationRequest {
    allied_heroes: string[];
    enemy_heroes: string[];
}

export interface HeroRecommendationResponse {
  recommended_heroes: string[];
  explanation: string;
  source?: "sagemaker" | "fallback";
}

export interface ItemRecommendationRequest {
    hero: string;
    current_items: string[];
    gold: number;
    minute: number;
    enemy_heroes: string[];
}

export interface ItemRecommendationResponse {
    recommended_item: string;
    explanation: string;
    source?: "sagemaker" | "fallback";
}

export interface ApiErrorResponse {
  detail: string;
}

export interface MetadataListResponse {
  items: string[];
}
