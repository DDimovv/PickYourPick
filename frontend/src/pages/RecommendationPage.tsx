import { useEffect, useState } from "react";

import HeroRecommendationForm from "../components/HeroRecommendationForm";
import ItemRecommendationForm from "../components/ItemRecommendationForm";
import RecommendationResult from "../components/RecommendationResult";
import ErrorMessage from "../components/ErrorMessage";

import {
  getHeroes,
  getHeroRecommendations,
  getItems,
  getItemRecommendation,
} from "../services/recommendationApiService";

import type {
  HeroRecommendationRequest,
  HeroRecommendationResponse,
  ItemRecommendationRequest,
  ItemRecommendationResponse,
} from "../types/recommendationTypes";

function RecommendationPage() {
  const [heroResult, setHeroResult] =
    useState<HeroRecommendationResponse | null>(null);

  const [itemResult, setItemResult] =
    useState<ItemRecommendationResponse | null>(null);

  const [heroError, setHeroError] = useState<string>("");
  const [itemError, setItemError] = useState<string>("");

  const [heroLoading, setHeroLoading] = useState<boolean>(false);
  const [itemLoading, setItemLoading] = useState<boolean>(false);

  const [heroOptions, setHeroOptions] = useState<string[]>([]);
  const [itemOptions, setItemOptions] = useState<string[]>([]);

  useEffect(() => {
    async function loadMetadata() {
      const [heroesResponse, itemsResponse] = await Promise.all([
        getHeroes(),
        getItems(),
      ]);

      setHeroOptions(heroesResponse.heroes.map((hero) => hero.name));
      setItemOptions(itemsResponse.items.map((item) => item.name));
    }

    loadMetadata().catch(() => {
      setHeroOptions([]);
      setItemOptions([]);
    });
  }, []);

  async function handleHeroRecommendation(
    requestBody: HeroRecommendationRequest,
  ) {
    setHeroLoading(true);
    setHeroError("");
    setHeroResult(null);

    try {
      const response = await getHeroRecommendations(requestBody);
      setHeroResult(response);
    } catch (error) {
      if (error instanceof Error) {
        setHeroError(error.message);
      } else {
        setHeroError("Unknown error occurred.");
      }
    } finally {
      setHeroLoading(false);
    }
  }

  async function handleItemRecommendation(
    requestBody: ItemRecommendationRequest,
  ) {
    setItemLoading(true);
    setItemError("");
    setItemResult(null);

    try {
      const response = await getItemRecommendation(requestBody);
      setItemResult(response);
    } catch (error) {
      if (error instanceof Error) {
        setItemError(error.message);
      } else {
        setItemError("Unknown error occurred.");
      }
    } finally {
      setItemLoading(false);
    }
  }

  return (
    <main className="page">
      <section className="hero-section">
        <h1>PickYourPick</h1>
        <p>
          Get hero and item recommendations based on the current match state.
        </p>
      </section>

      <section className="grid">
        <div>
          <HeroRecommendationForm
            onSubmit={handleHeroRecommendation}
            loading={heroLoading}
            heroOptions={heroOptions}
          />

          <ErrorMessage message={heroError} />

          <RecommendationResult
            title="Recommended Heroes"
            items={heroResult?.recommended_heroes ?? []}
            explanation={heroResult?.explanation}
          />
        </div>

        <div>
          <ItemRecommendationForm
            onSubmit={handleItemRecommendation}
            loading={itemLoading}
            heroOptions={heroOptions}
            itemOptions={itemOptions}
          />

          <ErrorMessage message={itemError} />

          <RecommendationResult
            title="Recommended Item"
            items={
              itemResult?.recommended_item
                ? [itemResult.recommended_item]
                : []
            }
            explanation={itemResult?.explanation}
          />
        </div>
      </section>
    </main>
  );
}

export default RecommendationPage;