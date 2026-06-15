import { useState } from "react";

import type { HeroRecommendationRequest } from "../types/recommendationTypes";


interface HeroRecommendationFormProps {
  onSubmit: (requestBody: HeroRecommendationRequest) => void;
  loading: boolean;
}


function HeroRecommendationForm({
  onSubmit,
  loading,
}: HeroRecommendationFormProps) {
  const [alliedHeroes, setAlliedHeroes] = useState<string>("");
  const [enemyHeroes, setEnemyHeroes] = useState<string>("");

  function splitHeroInput(value: string): string[] {
    return value
      .split(",")
      .map((hero) => hero.trim())
      .filter((hero) => hero.length > 0);
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const requestBody: HeroRecommendationRequest = {
      allied_heroes: splitHeroInput(alliedHeroes),
      enemy_heroes: splitHeroInput(enemyHeroes),
    };

    onSubmit(requestBody);
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <h2>Hero Recommendation</h2>

      <label>
        Allied heroes
        <input
          type="text"
          value={alliedHeroes}
          onChange={(event) => setAlliedHeroes(event.target.value)}
          placeholder="Juggernaut, Crystal Maiden"
        />
      </label>

      <label>
        Enemy heroes
        <input
          type="text"
          value={enemyHeroes}
          onChange={(event) => setEnemyHeroes(event.target.value)}
          placeholder="Phantom Assassin, Pudge"
        />
      </label>

      <button type="submit" disabled={loading}>
        {loading ? "Loading..." : "Recommend heroes"}
      </button>
    </form>
  );
}


export default HeroRecommendationForm;