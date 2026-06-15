import { useState } from "react";

import type { ItemRecommendationRequest } from "../types/recommendationTypes";


interface ItemRecommendationFormProps {
  onSubmit: (requestBody: ItemRecommendationRequest) => void;
  loading: boolean;
  heroOptions: string[];
  itemOptions: string[];
}


function ItemRecommendationForm({
  onSubmit,
  loading,
  heroOptions,
  itemOptions,
}: ItemRecommendationFormProps) {
  const [hero, setHero] = useState<string>("");
  const [currentItems, setCurrentItems] = useState<string>("");
  const [gold, setGold] = useState<string>("");
  const [minute, setMinute] = useState<string>("");
  const [enemyHeroes, setEnemyHeroes] = useState<string>("");

  function splitInput(value: string): string[] {
    return value
      .split(",")
      .map((item) => item.trim())
      .filter((item) => item.length > 0);
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const requestBody: ItemRecommendationRequest = {
      hero: hero.trim(),
      current_items: splitInput(currentItems),
      gold: Number(gold),
      minute: Number(minute),
      enemy_heroes: splitInput(enemyHeroes),
    };

    onSubmit(requestBody);
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <h2>Item Recommendation</h2>

      <label>
        Hero
        <input
          type="text"
          value={hero}
          onChange={(event) => setHero(event.target.value)}
          list="item-form-hero-options"
          placeholder="Sniper"
        />
      </label>

      <label>
        Current items
        <input
          type="text"
          value={currentItems}
          onChange={(event) => setCurrentItems(event.target.value)}
          list="item-options"
          placeholder="Power Treads, Dragon Lance"
        />
      </label>

      <label>
        Gold
        <input
          type="number"
          value={gold}
          onChange={(event) => setGold(event.target.value)}
          placeholder="4200"
          min="0"
        />
      </label>

      <label>
        Minute
        <input
          type="number"
          value={minute}
          onChange={(event) => setMinute(event.target.value)}
          placeholder="28"
          min="0"
        />
      </label>

      <label>
        Enemy heroes
        <input
          type="text"
          value={enemyHeroes}
          onChange={(event) => setEnemyHeroes(event.target.value)}
          list="item-form-hero-options"
          placeholder="Phantom Assassin, Storm Spirit"
        />
      </label>

      <datalist id="item-form-hero-options">
        {heroOptions.map((heroName) => (
          <option key={heroName} value={heroName} />
        ))}
      </datalist>

      <datalist id="item-options">
        {itemOptions.map((itemName) => (
          <option key={itemName} value={itemName} />
        ))}
      </datalist>

      <button type="submit" disabled={loading}>
        {loading ? "Loading..." : "Recommend item"}
      </button>
    </form>
  );
}


export default ItemRecommendationForm;
