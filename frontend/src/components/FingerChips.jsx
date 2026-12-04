const NAMES = ["Thumb", "Index", "Middle", "Ring", "Pinky"];

// Shows the 5 finger states, e.g. fingers="11000" -> Thumb, Index up.
export default function FingerChips({ fingers }) {
  return (
    <div className="chips">
      {NAMES.map((n, i) => (
        <span key={n} className={`chip ${fingers?.[i] === "1" ? "up" : ""}`} title={n}>
          {n[0]}
        </span>
      ))}
    </div>
  );
}
