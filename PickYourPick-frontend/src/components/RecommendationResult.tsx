interface RecommendationResultProps {
  title: string;
  items: string[];
  explanation?: string;
}


function RecommendationResult({
  title,
  items,
  explanation,
}: RecommendationResultProps) {
  if (items.length === 0 && !explanation) {
    return null;
  }

  return (
    <div className="result-card">
      <h3>{title}</h3>

      {items.length > 0 && (
        <ul>
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}

      {explanation && (
        <p className="result-explanation">
          {explanation}
        </p>
      )}
    </div>
  );
}


export default RecommendationResult;