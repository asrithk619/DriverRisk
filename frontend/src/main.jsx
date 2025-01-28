import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import crossingVideo from "../../samples/crossing.mp4?url";
import crossingEvents from "../../samples/crossing-results.json?url";

const recordings = [
  {
    name: "Dresden crossing",
    url: crossingVideo,
    events: crossingEvents,
    credit: "ListDB crossing",
    doi: "10.25532/OPARA-211",
  },
  {
    name: "Dresden intersection",
    url: "/api/demo/video",
    events: "/api/demo/events",
    credit: "ListDB RepOne",
    doi: "10.25532/OPARA-229",
  },
];
const demo = recordings[0];
const clock = (seconds) =>
  new Date(Math.max(0, seconds) * 1000).toISOString().slice(14, 19);
async function get(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw Error(
      typeof error.detail === "string"
        ? error.detail
        : "Request failed (" + response.status + ")",
    );
  }
  return response.json();
}

function Review({ source, result }) {
  const video = useRef(null);
  const [selection, setSelection] = useState(result.events[0] ?? null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [duration, setDuration] = useState(result.seconds);
  const [overlays, setOverlays] = useState(true);
  const frame =
    result.frames.findLast((f) => f.time <= time) ?? result.frames[0];
  useEffect(() => {
    if (!playing) return;
    let handle;
    function tick() {
      if (video.current) setTime(video.current.currentTime);
      handle = requestAnimationFrame(tick);
    }
    handle = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(handle);
  }, [playing]);
  function seek(t) {
    video.current.currentTime = t;
    setTime(t);
  }
  function inspect(event) {
    setSelection(event);
    seek(Math.max(0, event.time - 1.3));
    video.current.play().catch(() => {});
  }
  return (
    <>
      <div className="heading">
        <div>
          <p className="eyebrow">Recording review</p>
          <h1>{source.name}</h1>
        </div>
        <span className="ready">● Analysis complete</span>
      </div>
      <div className="layout">
        <section className="player">
          <div
            className="screen"
            style={{ aspectRatio: result.width + "/" + result.height }}
          >
            <video
              ref={video}
              src={source.url}
              playsInline
              preload="auto"
              onLoadedMetadata={(e) => {
                setDuration(e.target.duration);
                seek(selection?.time ?? 0);
              }}
              onTimeUpdate={(e) => setTime(e.target.currentTime)}
              onPlay={() => setPlaying(true)}
              onPause={() => setPlaying(false)}
            />
            {overlays && (
              <svg
                viewBox={"0 0 " + result.width + " " + result.height}
                aria-hidden="true"
              >
                {frame?.objects.map((o) => {
                  const [x, y, w, h] = o.box;
                  const color =
                    o.track === selection?.track ? "#ffbb66" : "#88f1e6";
                  return (
                    <g key={o.track}>
                      <rect
                        x={x}
                        y={y}
                        width={w}
                        height={h}
                        stroke={color}
                        fill="none"
                        strokeWidth="2"
                      />
                      <text
                        x={x}
                        y={Math.max(12, y - 4)}
                        fill={color}
                        stroke="#162324"
                        paintOrder="stroke"
                        strokeWidth="2"
                        fontSize="12"
                      >
                        ID {o.track}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>
          <div className="transport">
            <button
              onClick={() =>
                playing
                  ? video.current.pause()
                  : video.current.play().catch(() => {})
              }
            >
              {playing ? "Pause" : "Play"}
            </button>
            <span>{clock(time)}</span>
            <input
              type="range"
              aria-label="Playback position"
              min="0"
              max={duration}
              step=".05"
              value={Math.min(time, duration)}
              onChange={(e) => seek(+e.target.value)}
            />
            <span>{clock(duration)}</span>
          </div>
          <div className="playerFoot">
            <label>
              <input
                type="checkbox"
                checked={overlays}
                onChange={(e) => setOverlays(e.target.checked)}
              />{" "}
              Vehicle tracks
            </label>
            <span>
              {result.width} × {result.height} · 8 samples/s
            </span>
          </div>
        </section>
        <aside>
          <div className="asideHead">
            <h2>Braking candidates</h2>
            <b>{result.events.length}</b>
          </div>
          {result.events.map((event, i) => (
            <button
              key={i}
              className={"alert " + (event === selection ? "active" : "")}
              onClick={() => inspect(event)}
            >
              <span className="alertTop">
                <strong>Vehicle {event.track}</strong>
                <time>{clock(event.time)}</time>
              </span>
              <span className="alertBottom">
                {event.severity} severity{" "}
                <b>{event.acceleration.toFixed(1)} m/s²</b>
              </span>
            </button>
          ))}
          {!result.events.length && <p>No sustained hard braking detected.</p>}
        </aside>
      </div>
      {selection && (
        <section className="detail">
          <div>
            <p className="eyebrow">Selected alert</p>
            <h2>Vehicle {selection.track} · Possible hard braking</h2>
            <p>Estimated from motion in the overhead view.</p>
          </div>
          <dl>
            <div>
              <dt>Speed before</dt>
              <dd>
                {selection.speed_before} <small>km/h</small>
              </dd>
            </div>
            <div>
              <dt>Speed after</dt>
              <dd>
                {selection.speed_after} <small>km/h</small>
              </dd>
            </div>
            <div>
              <dt>Deceleration</dt>
              <dd>
                {Math.abs(selection.acceleration)} <small>m/s²</small>
              </dd>
            </div>
          </dl>
        </section>
      )}
      <footer>
        <span>
          Scale estimate · {result.meters_per_pixel} m/px at {result.width}px
          width
        </span>
        {source.doi && (
          <a href={"https://doi.org/" + source.doi}>
            Footage by TU Dresden · {source.credit}
          </a>
        )}
      </footer>
    </>
  );
}

function App() {
  const [source, setSource] = useState(demo),
    [result, setResult] = useState(null),
    [error, setError] = useState("");
  const [upload, setUpload] = useState(false),
    [status, setStatus] = useState("");
  useEffect(() => {
    const c = new AbortController();
    get(source.events, { signal: c.signal })
      .then((r) => {
        if (!c.signal.aborted) setResult(r);
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [source]);
  async function submit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setError("");
    setStatus("Uploading…");
    try {
      const job = await get("/api/jobs", { method: "POST", body: form });
      const url = "/api/jobs/" + job.id;
      let state;
      do {
        state = await get(url);
        setStatus(state.status);
        if (state.status === "failed")
          throw Error(state.error || "Analysis failed");
        if (state.status !== "complete")
          await new Promise((r) => setTimeout(r, 900));
      } while (state.status !== "complete");
      setResult(null);
      setSource({
        name: state.name,
        url: url + "/video",
        events: url + "/events",
      });
      setUpload(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setStatus("");
    }
  }
  return (
    <>
      <header>
        <div className="brand">
          <span className="mark">◩</span> Driver Risk
        </div>
        <button onClick={() => setUpload(!upload)} disabled={!!status}>
          {upload ? "Close" : "Analyze recording"}
        </button>
      </header>
      <main>
        <label className="library">
          Recording{" "}
          <select
            aria-label="Choose recording"
            value={source.url}
            disabled={!!status}
            onChange={(e) => {
              setResult(null);
              setError("");
              setSource(recordings.find((r) => r.url === e.target.value));
            }}
          >
            {recordings.map((r) => (
              <option key={r.url} value={r.url}>
                {r.name}
              </option>
            ))}
            {!source.doi && <option value={source.url}>{source.name}</option>}
          </select>
        </label>
        {upload && (
          <form onSubmit={submit}>
            <h2>Analyze a recording</h2>
            <label>
              Overhead MP4 · up to 64 MiB
              <input required name="video" type="file" accept="video/mp4" />
            </label>
            <label>
              Metres per pixel at 960px width
              <input
                required
                name="meters_per_pixel"
                type="number"
                min=".001"
                max="10"
                step="any"
                placeholder="e.g. 0.11"
              />
            </label>
            <button disabled={!!status}>{status || "Start analysis"}</button>
          </form>
        )}
        {error && <p role="alert">{error}</p>}
        {result ? (
          <Review key={source.url} source={source} result={result} />
        ) : (
          !error && <p>Loading recording…</p>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
