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
<<<<<<< HEAD
=======

export interface MetadataListResponse {
  items: string[];
}
>>>>>>> 52ed8a37d166cf4cd1f29b255007e8714d4b18e5
