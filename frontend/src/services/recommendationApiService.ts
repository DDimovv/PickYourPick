import {API_BASE_URL} from "../config/apiConfig";

import type {
    ApiErrorResponse,
    HeroRecommendationRequest,
    HeroRecommendationResponse,
    ItemRecommendationRequest,
    ItemRecommendationResponse,
    MetadataListResponse
} from "../types/recommendationTypes";

function isApiErrorResponse(data: unknown): data is ApiErrorResponse {
  return (
    typeof data === "object" &&
    data !== null &&
    "detail" in data &&
    typeof (data as ApiErrorResponse).detail === "string"
  );
}

async function handleApiResponse<TResponse>(response: Response): Promise<TResponse> {
  const responseText = await response.text();
  let data: unknown = null;

  if (responseText) {
    try {
      data = JSON.parse(responseText);
    } catch {
      const fallbackMessage = response.ok
        ? "API returned an invalid JSON response."
        : `Request failed with ${response.status} ${response.statusText}`;
      throw new Error(fallbackMessage);
    }
  }

  if (!response.ok) {
    const errorMessage = isApiErrorResponse(data)
      ? data.detail
      : `Request failed with ${response.status} ${response.statusText}`;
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
