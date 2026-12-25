import { useEffect, useMemo, useState } from "react";
import {
  FileImage,
  FolderOpen,
  Play,
  Sliders,
  Square,
  Tag,
  Terminal,
} from "lucide-react";
import {
  cancelJob,
  fetchPresets,
  pickFiles,
  pickFolder,
  previewRename,
  scanPaths,
  startJob,
} from "./api";
import type {
  CompressionJobConfig,
  FileResult,
  MediaType,
  RenamePreviewItem,
  ScanResponse,
} from "./types";

const DEFAULT_CONFIG: CompressionJobConfig = {
  image: {
    format: "webp",
    quality: 80,
    lossless: false,
    max_width: 2048,
    max_height: null,
    strip_metadata: true,
  },
  video: {
    codec: "libx264",
    crf: 24,
    preset: "medium",
    max_width: 1920,
    max_height: null,
    audio_mode: "aac",
    audio_bitrate: "128k",
    output_format: "mp4",
  },
  rename: {
    output_mode: "sibling",
    output_dir: null,
    sibling_folder_name: "compressed",
    preserve_structure: true,
    template: "{name}_web.{ext}",
    collision: "increment",
    allow_overwrite_source: false,
  },
  workers: 2,
  dry_run: false,
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  const mb = kb / 1024;
  if (mb < 1024) return `${mb.toFixed(1)} MB`;
  return `${(mb / 1024).toFixed(2)} GB`;
}

const TOKENS = ["{name}", "{ext}", "{quality}", "{resolution}", "{date}", "{index}"];

export function App() {
  const [paths, setPaths] = useState<string[]>([]);
  const [manualPath, setManualPath] = useState("");
  const [recursive, setRecursive] = useState(true);
  const [mediaFilter, setMediaFilter] = useState<MediaType | null>(null);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);

  const [presets, setPresets] = useState<
    Record<string, { description: string; config: CompressionJobConfig }>
  >({});
  const [selectedPreset, setSelectedPreset] = useState<string>("web");
  const [config, setConfig] = useState<CompressionJobConfig>(DEFAULT_CONFIG);
  const [previews, setPreviews] = useState<RenamePreviewItem[]>([]);

  const [jobId, setJobId] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState({ completed: 0, total: 0 });
  const [results, setResults] = useState<FileResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPresets()
      .then(setPresets)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (paths.length === 0) {
      setScanResult(null);
      setPreviews([]);
      return;
    }
    scanPaths(paths, recursive, mediaFilter)
      .then((res) => {
        setScanResult(res);
        setError(null);
      })
      .catch((err) => setError(err.message));
  }, [paths, recursive, mediaFilter]);

  useEffect(() => {
    if (paths.length === 0) return;
    const timer = setTimeout(() => {
      previewRename(paths, recursive, mediaFilter, config)
        .then(setPreviews)
        .catch(() => {});
    }, 200);
    return () => clearTimeout(timer);
  }, [paths, recursive, mediaFilter, config]);

  const handlePickFolder = async () => {
    const folder = await pickFolder();
    if (folder) setPaths([folder]);
  };

  const handlePickFiles = async () => {
    const chosen = await pickFiles();
    if (chosen.length > 0) setPaths(chosen);
  };

  const handleAddManualPath = () => {
    const trimmed = manualPath.trim();
    if (!trimmed) return;
    setPaths((prev) => (prev.includes(trimmed) ? prev : [...prev, trimmed]));
    setManualPath("");
  };

  const handlePresetChange = (name: string) => {
    setSelectedPreset(name);
    if (name !== "custom" && presets[name]) {
      setConfig(presets[name].config);
    }
  };

  const handleRun = async (dryRun: boolean) => {
    if (paths.length === 0) return;
    setError(null);
    setResults([]);
    setRunning(true);
    setProgress({ completed: 0, total: scanResult?.total_files ?? 0 });

    try {
      const job = await startJob(paths, recursive, mediaFilter, {
        ...config,
        dry_run: dryRun,
      });
      setJobId(job.job_id);
      const es = new EventSource(`/api/jobs/${job.job_id}/events`);
      es.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "started") {
          setProgress({ completed: 0, total: msg.total_files });
        } else if (msg.type === "progress") {
          setProgress({ completed: msg.completed, total: msg.total });
          setResults((prev) => [...prev, msg.result]);
        } else if (msg.type === "done") {
          setRunning(false);
          es.close();
        } else if (msg.type === "error") {
          setError(msg.error);
          setRunning(false);
          es.close();
        }
      };
      es.onerror = () => {
        setRunning(false);
        es.close();
      };
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to start job");
      setRunning(false);
    }
  };

  const handleCancel = async () => {
    if (jobId) await cancelJob(jobId);
  };

  const totalSaved = useMemo(() => {
    let orig = 0;
    let comp = 0;
    for (const r of results) {
      if (r.status === "compressed") {
        orig += r.original_bytes;
        comp += r.compressed_bytes;
      }
    }
    return { orig, comp, saved: Math.max(0, orig - comp) };
  }, [results]);

  const pct = progress.total > 0 ? Math.round((progress.completed / progress.total) * 100) : 0;

  return (
    <div className="app">
      <div className="header">
        <div>
          <h1>
            <FileImage size={24} /> MediaCompress Studio
          </h1>
          <div className="subtitle">
            Local image &amp; video compression powered by Pillow + FFmpeg
          </div>
        </div>
        <div className="row">
          <button onClick={() => handleRun(true)} disabled={running || paths.length === 0}>
            <Terminal size={15} /> Dry Run
          </button>
          {running ? (
            <button className="danger" onClick={handleCancel}>
              <Square size={15} /> Cancel
            </button>
          ) : (
            <button
              className="primary"
              onClick={() => handleRun(false)}
              disabled={paths.length === 0}
            >
              <Play size={15} /> Start Compression
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="card" style={{ borderColor: "var(--red)", marginBottom: 16 }}>
          <span className="badge-err">{error}</span>
        </div>
      )}

      <div className="grid">
        {/* Source Selection */}
        <div className="card stack">
          <h2>
            <FolderOpen size={18} /> Source Files &amp; Folders
          </h2>
          <div className="row">
            <button onClick={handlePickFolder}>Choose Folder</button>
            <button onClick={handlePickFiles}>Choose Files</button>
            <label className="row" style={{ fontSize: "0.85rem", color: "var(--muted)" }}>
              <input
                type="checkbox"
                checked={recursive}
                onChange={(e) => setRecursive(e.target.checked)}
              />
              Recursive
            </label>
            <select
              style={{ width: "auto" }}
              value={mediaFilter ?? ""}
              onChange={(e) =>
                setMediaFilter((e.target.value || null) as MediaType | null)
              }
            >
              <option value="">Images &amp; Videos</option>
              <option value="image">Images Only</option>
              <option value="video">Videos Only</option>
            </select>
          </div>

          <div className="row">
            <input
              type="text"
              placeholder="Or paste local folder/file path..."
              value={manualPath}
              onChange={(e) => setManualPath(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleAddManualPath()}
            />
            <button onClick={handleAddManualPath}>Add</button>
          </div>

          {scanResult && (
            <>
              <div className="row">
                <span className="pill">{scanResult.total_files} files</span>
                <span className="pill">{scanResult.image_count} images</span>
                <span className="pill">{scanResult.video_count} videos</span>
                <span className="pill">{formatBytes(scanResult.total_bytes)}</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Type</th>
                      <th>Dimensions</th>
                      <th>Size</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scanResult.items.slice(0, 100).map((item) => (
                      <tr key={item.source_path}>
                        <td>{item.relative_path}</td>
                        <td>{item.media_type}</td>
                        <td>
                          {item.width && item.height ? `${item.width}×${item.height}` : "-"}
                        </td>
                        <td>{formatBytes(item.size_bytes)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>

        {/* Compression Settings */}
        <div className="card stack">
          <h2>
            <Sliders size={18} /> Compression Settings
          </h2>
          <div className="field">
            <label>Preset</label>
            <select value={selectedPreset} onChange={(e) => handlePresetChange(e.target.value)}>
              {Object.keys(presets).length > 0 ? (
                Object.entries(presets).map(([name, info]) => (
                  <option key={name} value={name}>
                    {name} — {info.description}
                  </option>
                ))
              ) : (
                <>
                  <option value="web">web — Balanced (WebP q80 / H.264 CRF 24)</option>
                  <option value="photos">photos — Personal photos (WebP q80, keep EXIF)</option>
                  <option value="photos-compat">photos-compat — Universal JPEG q84</option>
                  <option value="videos">videos — H.264 CRF 23</option>
                  <option value="videos-compact">videos-compact — H.265 1080p CRF 26</option>
                  <option value="social">social — JPEG q78 / 1080p CRF 26</option>
                  <option value="archive">archive — AVIF q85 / HEVC CRF 20</option>
                </>
              )}
              <option value="custom">Custom</option>
            </select>
          </div>

          <div className="row">
            <div className="field">
              <label>Image Format</label>
              <select
                value={config.image.format ?? "original"}
                onChange={(e) => {
                  setSelectedPreset("custom");
                  const val = e.target.value === "original" ? null : e.target.value;
                  setConfig({
                    ...config,
                    image: { ...config.image, format: val as CompressionJobConfig["image"]["format"] },
                  });
                }}
              >
                <option value="original">Keep Original</option>
                <option value="webp">WebP</option>
                <option value="jpeg">JPEG</option>
                <option value="png">PNG (lossless opt)</option>
                <option value="avif">AVIF</option>
              </select>
            </div>
            <div className="field">
              <label>Image Quality: {config.image.quality}</label>
              <input
                type="range"
                min={1}
                max={100}
                value={config.image.quality}
                onChange={(e) => {
                  setSelectedPreset("custom");
                  setConfig({
                    ...config,
                    image: { ...config.image, quality: Number(e.target.value) },
                  });
                }}
              />
            </div>
          </div>

          <div className="row">
            <div className="field">
              <label>Video Codec</label>
              <select
                value={config.video.codec}
                onChange={(e) => {
                  setSelectedPreset("custom");
                  setConfig({
                    ...config,
                    video: {
                      ...config.video,
                      codec: e.target.value as CompressionJobConfig["video"]["codec"],
                    },
                  });
                }}
              >
                <option value="libx264">H.264 (Best compatibility)</option>
                <option value="libx265">H.265 / HEVC</option>
                <option value="libvpx-vp9">VP9 (WebM)</option>
                <option value="libaom-av1">AV1 (Slowest, smallest)</option>
              </select>
            </div>
            <div className="field">
              <label>Video CRF: {config.video.crf} (lower = better)</label>
              <input
                type="range"
                min={14}
                max={38}
                value={config.video.crf}
                onChange={(e) => {
                  setSelectedPreset("custom");
                  setConfig({
                    ...config,
                    video: { ...config.video, crf: Number(e.target.value) },
                  });
                }}
              />
            </div>
          </div>

          <div className="row">
            <div className="field">
              <label>Max Width (px, optional)</label>
              <input
                type="number"
                placeholder="e.g. 1920"
                value={config.image.max_width ?? ""}
                onChange={(e) => {
                  const val = e.target.value ? Number(e.target.value) : null;
                  setConfig({
                    ...config,
                    image: { ...config.image, max_width: val },
                    video: { ...config.video, max_width: val },
                  });
                }}
              />
            </div>
            <label className="row" style={{ fontSize: "0.85rem", color: "var(--muted)", marginTop: 18 }}>
              <input
                type="checkbox"
                checked={config.image.strip_metadata}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    image: { ...config.image, strip_metadata: e.target.checked },
                  })
                }
              />
              Strip EXIF Metadata
            </label>
          </div>
        </div>

        {/* Renaming & Output Strategy */}
        <div className="card stack">
          <h2>
            <Tag size={18} /> Renaming &amp; Output Strategy
          </h2>
          <div className="row">
            <div className="field">
              <label>Output Location</label>
              <select
                value={config.rename.output_mode}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    rename: {
                      ...config.rename,
                      output_mode: e.target.value as CompressionJobConfig["rename"]["output_mode"],
                    },
                  })
                }
              >
                <option value="sibling">Sibling &quot;compressed/&quot; folder (Safe default)</option>
                <option value="custom">Custom folder</option>
                <option value="inplace">In-place (alongside originals)</option>
              </select>
            </div>
            <div className="field">
              <label>On Conflict</label>
              <select
                value={config.rename.collision}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    rename: {
                      ...config.rename,
                      collision: e.target.value as CompressionJobConfig["rename"]["collision"],
                    },
                  })
                }
              >
                <option value="increment">Auto-increment (_1, _2)</option>
                <option value="skip">Skip existing</option>
                <option value="overwrite">Overwrite existing</option>
              </select>
            </div>
          </div>

          {config.rename.output_mode === "custom" && (
            <div className="row">
              <input
                type="text"
                placeholder="Custom output directory..."
                value={config.rename.output_dir ?? ""}
                onChange={(e) =>
                  setConfig({
                    ...config,
                    rename: { ...config.rename, output_dir: e.target.value || null },
                  })
                }
              />
              <button
                onClick={async () => {
                  const dir = await pickFolder();
                  if (dir) {
                    setConfig({
                      ...config,
                      rename: { ...config.rename, output_dir: dir },
                    });
                  }
                }}
              >
                Browse
              </button>
            </div>
          )}

          <div className="field">
            <label>Filename Template</label>
            <input
              type="text"
              value={config.rename.template}
              onChange={(e) =>
                setConfig({
                  ...config,
                  rename: { ...config.rename, template: e.target.value },
                })
              }
            />
            <div className="row" style={{ marginTop: 4 }}>
              {TOKENS.map((tok) => (
                <span
                  key={tok}
                  className="pill clickable"
                  onClick={() =>
                    setConfig({
                      ...config,
                      rename: {
                        ...config.rename,
                        template: `${config.rename.template}${tok}`,
                      },
                    })
                  }
                >
                  +{tok}
                </span>
              ))}
            </div>
          </div>

          {previews.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Original</th>
                    <th>New Filename</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {previews.slice(0, 20).map((p) => (
                    <tr key={p.source_path}>
                      <td>{p.source_name}</td>
                      <td>{p.output_name ?? "(skipped)"}</td>
                      <td className={p.conflict_action === "ok" ? "badge-ok" : "badge-warn"}>
                        {p.conflict_action}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Execution & Results */}
        <div className="card stack">
          <h2>Execution &amp; Savings</h2>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${pct}%` }} />
          </div>
          <div className="row" style={{ justifyContent: "space-between", fontSize: "0.86rem" }}>
            <span>
              {progress.completed} / {progress.total} processed ({pct}%)
            </span>
            {totalSaved.orig > 0 && (
              <span className="badge-ok">
                Saved {formatBytes(totalSaved.saved)} (
                {Math.round((totalSaved.saved / totalSaved.orig) * 100)}%)
              </span>
            )}
          </div>

          {results.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>File</th>
                    <th>Status</th>
                    <th>Before → After</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((r, i) => (
                    <tr key={`${r.source_path}-${i}`}>
                      <td>{r.source_path.split(/[\\/]/).pop()}</td>
                      <td
                        className={
                          r.status === "compressed"
                            ? "badge-ok"
                            : r.status === "error"
                              ? "badge-err"
                              : "badge-warn"
                        }
                      >
                        {r.status}
                      </td>
                      <td>
                        {r.status === "compressed"
                          ? `${formatBytes(r.original_bytes)} → ${formatBytes(r.compressed_bytes)}`
                          : r.error || "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
