import {API_BASE_URL} from "../config/apiConfig";

import type {
    ApiErrorResponse,
    HeroRecommendationRequest,
    HeroRecommendationResponse,
    ItemRecommendationRequest,
    ItemRecommendationResponse,
    MetadataListResponse
} from "../types/recommendationTypes";

async function handleApiResponse<TResponse>(response: Response): Promise<TResponse>{

const data = await response.json();

  if (!response.ok) {
    const errorData = data as ApiErrorResponse;
    const errorMessage = errorData.detail || "Something went wrong.";
    throw new Error(errorMessage);
  }
  return data as TResponse;
}
export async function getHeroRecommendations(
  requestBody: HeroRecommendationRequest,
): Promise<HeroRecommendationResponse> {
  const response = await fetch(`${API_BASE_URL}/recommendations/heroes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(requestBody),
  });

  return handleApiResponse<HeroRecommendationResponse>(response);
}


export async function getItemRecommendation(
  requestBody: ItemRecommendationRequest,
): Promise<ItemRecommendationResponse> {
  const response = await fetch(`${API_BASE_URL}/recommendations/items`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(requestBody),
  });

  return handleApiResponse<ItemRecommendationResponse>(response);
}

export async function getHeroes(): Promise<MetadataListResponse> {
  const response = await fetch(`${API_BASE_URL}/metadata/heroes`);

  return handleApiResponse<MetadataListResponse>(response);
}

export async function getItems(): Promise<MetadataListResponse> {
  const response = await fetch(`${API_BASE_URL}/metadata/items`);

  return handleApiResponse<MetadataListResponse>(response);
}
