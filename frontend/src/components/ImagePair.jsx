// Side-by-side input image (what the camera saw) and output image (what the system produced).
export default function ImagePair({ inputUrl, outputUrl, compact = false }) {
  return (
    <div className={`pair ${compact ? "compact" : ""}`}>
      <figure>
        <figcaption>Input image</figcaption>
        {inputUrl ? (
          <a href={inputUrl} target="_blank" rel="noreferrer"><img src={inputUrl} alt="Input frame" /></a>
        ) : <div className="noimg">not saved</div>}
      </figure>
      <figure>
        <figcaption>Output image</figcaption>
        {outputUrl ? (
          <a href={outputUrl} target="_blank" rel="noreferrer"><img src={outputUrl} alt="Annotated output" /></a>
        ) : <div className="noimg">not saved</div>}
      </figure>
    </div>
  );
}
