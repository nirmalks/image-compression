import type {
  CompressionJobConfig,
  JobStatusResponse,
  MediaType,
  RenamePreviewItem,
  ScanResponse,
} from "./types";

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

export async function pickFolder(): Promise<string | null> {
  const data = await postJson<{ path: string | null }>("/api/pick-folder", {});
  return data.path;
}

export async function pickFiles(): Promise<string[]> {
  const data = await postJson<{ paths: string[] }>("/api/pick-files", {});
  return data.paths;
}

export async function fetchPresets(): Promise<
  Record<string, { description: string; config: CompressionJobConfig }>
> {
  const res = await fetch("/api/presets");
  return res.json();
}

export async function scanPaths(
  paths: string[],
  recursive: boolean,
  mediaFilter: MediaType | null
): Promise<ScanResponse> {
  return postJson<ScanResponse>("/api/scan", {
    paths,
    recursive,
    media_filter: mediaFilter,
  });
}

export async function previewRename(
  paths: string[],
  recursive: boolean,
  mediaFilter: MediaType | null,
  config: CompressionJobConfig
): Promise<RenamePreviewItem[]> {
  return postJson<RenamePreviewItem[]>("/api/preview-rename", {
    paths,
    recursive,
    media_filter: mediaFilter,
    config,
  });
}

export async function startJob(
  paths: string[],
  recursive: boolean,
  mediaFilter: MediaType | null,
  config: CompressionJobConfig
): Promise<JobStatusResponse> {
  return postJson<JobStatusResponse>("/api/jobs", {
    paths,
    recursive,
    media_filter: mediaFilter,
    config,
  });
}

export async function cancelJob(jobId: string): Promise<JobStatusResponse> {
  return postJson<JobStatusResponse>(`/api/jobs/${jobId}/cancel`, {});
}
