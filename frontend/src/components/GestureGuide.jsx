const GESTURES = [
  ["🖐", "Open palm", "Hold still ~0.5 s", "Play / Pause", "All 5 fingers extended"],
  ["👉", "Swipe right", "Move hand quickly right", "Next track", "Wrist moves > 15 % of frame width in 0.5 s"],
  ["👈", "Swipe left", "Move hand quickly left", "Previous track", "Same, opposite direction"],
  ["✌️", "Two fingers (V)", "Hold still ~0.5 s; drop hand to repeat", "Next track", "Index + middle extended, ring + pinky folded"],
  ["🤟", "Three fingers", "Hold still", "Previous track", "Index + middle + ring extended"],
  ["✊", "Fist", "Hold still", "Mute toggle", "Index, middle, ring and pinky folded"],
  ["🤏", "Pinch (thumb + index)", "Spread or close the gap", "Volume 0–100 %", "Gap ÷ hand size, smoothed"],
];

export default function GestureGuide() {
  return (
    <div className="stack">
      <section className="card">
        <h2>Gestures</h2>
        <table className="guide">
          <thead>
            <tr><th></th><th>Gesture</th><th>How</th><th>Action</th><th>Detection rule</th></tr>
          </thead>
          <tbody>
            {GESTURES.map(([icon, name, how, action, rule]) => (
              <tr key={name}>
                <td className="icon">{icon}</td><td><b>{name}</b></td><td>{how}</td><td>{action}</td>
                <td className="muted">{rule}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="card">
        <h2>Tips for reliable detection</h2>
        <ul className="tips">
          <li>Sit 40–80 cm from the webcam with your whole hand inside the frame.</li>
          <li>Use even, front-facing light; avoid a bright window behind you.</li>
          <li>Hold static gestures still. The ring around your wrist fills up before the command fires.</li>
          <li>Media keys work without focusing Spotify or the YouTube tab, but only one player should be active.</li>
          <li>Adjust thresholds in Settings if gestures fire too easily or not at all.</li>
        </ul>
      </section>
    </div>
  );
}
