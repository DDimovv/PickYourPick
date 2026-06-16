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

export interface HeroMetadata {
  id: number;
  name: string;
  opendota_hero_id?: number | null;
  primary_attribute?: string | null;
  attack_type?: string | null;
  roles?: string | null;
}

export interface ItemMetadata {
  id: number;
  name: string;
  opendota_item_id?: number | null;
  cost?: number | null;
  price?: number | null;
}

export interface MetadataListResponse {
  heroes: HeroMetadata[];
  items: ItemMetadata[];
}