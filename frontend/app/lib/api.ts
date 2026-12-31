const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchApi<T>(
  endpoint: string,
  options?: RequestInit,
  responseType: "json" | "blob" = "json"
): Promise<T> {
  const hasBody = options?.body &&
    ['POST', 'PUT', 'PATCH', 'DELETE'].includes(options.method?.toUpperCase() || '');

  const res = await fetch(`${API_BASE}${endpoint}`, {
    credentials: "include",
    headers: {
      ...(hasBody ? { "Content-Type": "application/json" } : {}),
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const error = responseType === "blob"
      ? await res.text().then(t => ({ detail: t || `HTTP error ${res.status}` }))
      : await res.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail || `HTTP error ${res.status}`);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  if (responseType === "blob") {
    return (await res.blob()) as unknown as T;
  }

  return res.json();
}

// Types
export interface JobCard {
  id: string;
  source: string;
  external_id: string;
  title: string;
  company: string;
  location: string;
  is_remote: boolean;
  description: string;
  description_text: string | null;
  requirements: string[];
  responsibilities: string[];
  benefits: string[];
  skills: string[];
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  salary_period: string;
  source_url: string;
  apply_url: string | null;
  posted_at: string | null;
  posted_date: string | null;
  expires_at: string | null;
  expires_date: string | null;
  raw_json: Record<string, unknown>;
  industry: string | null;
  company_slug: string | null;
  company_logo_url: string | null;
  company_website: string | null;
  tags: string[];
  search_vector: unknown;
  ingested_at: string;
  updated_at: string;
  is_active: boolean;
  match_score: number | null;
}

export interface JobCardCreate {
  source: string;
  source_job_id: string;
  title: string;
  company: string;
  location: string;
  is_remote: boolean;
  description: string;
  requirements: string[];
  skills: string[];
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  salary_interval: string;
  job_url: string;
  apply_url: string | null;
  posted_at: string | null;
  expires_at: string | null;
  raw_json: Record<string, unknown>;
  industry: string | null;
  company_slug: string | null;
  tags: string[];
}

export interface JobCardUpdate {
  title?: string;
  company?: string;
  location?: string;
  is_remote?: boolean;
  description?: string;
  requirements?: string[];
  skills?: string[];
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string;
  salary_interval?: string;
  job_url?: string;
  apply_url?: string | null;
  posted_at?: string | null;
  expires_at?: string | null;
  raw_json?: Record<string, unknown>;
  industry?: string | null;
  company_slug?: string | null;
  tags?: string[];
}

// ── Metric ──────────────────────────────────────────────────────────

export interface Metric {
  value: number;
  unit: string;
  description: string;
}

// ── Atom context variants ───────────────────────────────────────────

export interface ExperienceContext {
  kind: "experience";
  employer: string;
  role_title: string;
  start_date: string;
  end_date?: string | null;
  location?: string | null;
}

export interface EducationContext {
  kind: "education";
  institution: string;
  degree: string;
  field_of_study: string;
  start_date: string;
  end_date?: string | null;
  gpa?: number | null;
}

export interface ProjectContext {
  kind: "project";
  project_name: string;
  link?: string | null;
  start_date?: string | null;
  end_date?: string | null;
}

export type AtomContext = ExperienceContext | EducationContext | ProjectContext;

// ── Atom ────────────────────────────────────────────────────────────

export interface Atom {
  id: string;
  context: AtomContext;
  action: string;
  tools: string[];
  metrics: Metric[];
  detail: string | null;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface AtomCreate {
  context: AtomContext;
  action: string;
  tools?: string[];
  metrics?: Metric[];
  detail?: string | null;
  source?: string;
}

export interface AtomUpdate {
  context?: AtomContext;
  action?: string;
  tools?: string[];
  metrics?: Metric[];
  detail?: string | null;
  source?: string;
}

// ── Verify ──────────────────────────────────────────────────────────

export interface VerifyRequest {
  action: string;
  tools?: string[];
  metrics?: Metric[];
  detail?: string | null;
  top_k?: number;
}

export interface MatchedMetric {
  value: number;
  unit: string;
  description: string;
}

export interface VerifiedAtom {
  atom_id: string;
  score: number;
  exact_score: number;
  semantic_score: number;
  matched_metrics: MatchedMetric[];
  matched_tools: string[];
  context: AtomContext;
}

export interface VerifyResponse {
  matches: VerifiedAtom[];
  query_action: string;
  threshold: number;
}

// ── Export ──────────────────────────────────────────────────────────

export interface ExportRequest {
  atom_ids?: string[];
  format: "pdf" | "docx" | "md";
  title?: string;
  author?: string;
  role_target?: string;
}

// ── Job search response ─────────────────────────────────────────────

export interface JobSearchResponse {
  jobs: JobCard[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface MatchBreakdown {
  keyword_score: number;
  semantic_score: number;
  hard_filter_score: number;
  gaps: string[];
}

export interface MatchResponse {
  job_id: string;
  overall_score: number;
  breakdown: MatchBreakdown;
  matched_at: string;
}

export type UserJobActionEnum = "save" | "apply" | "dismiss" | "unsave";

export interface UserJobActionResponse {
  id: string;
  profile_id: string;
  job_id: string;
  action: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface IngestionRunResponse {
  id: string;
  started_at: string;
  completed_at: string | null;
  source: string;
  query: string | null;
  jobs_fetched: number;
  jobs_new: number;
  jobs_updated: number;
  jobs_failed: number;
  error_message: string | null;
}

export interface JobStatsResponse {
  total_jobs: number;
  jobs_today: number;
  jobs_this_week: number;
  by_source: Record<string, number>;
  by_remote_policy: Record<string, number>;
  by_experience_level: Record<string, number>;
  recent_ingestion_runs: IngestionRunResponse[];
}

export type JobSource = "jsearch" | "remoteok" | "manual" | "multi";

// Generate types
export interface GeneratedBullet {
  bullet: string;
  atom_ids: string[];
  confidence: number;
}

export interface GenerateResponse {
  bullets: GeneratedBullet[];
  job_description_summary: string;
  retrieved_atom_count: number;
}

export interface TailorResponse {
  tailored_output: string;
  document_id: string;
  actor: "user" | "guest";
}

export interface GeneratedDocument {
  id: string;
  job_card_id: string | null;
  verification_result_id: string;
  kind: "resume" | "cover_letter" | "combined";
  title: string;
  markdown_content: string;
  pdf_path: string | null;
  docx_path: string | null;
  atom_ids_used: string[];
  generation_params: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface VerificationResultResponse {
  id: string;
  job_card_id: string | null;
  jd_text: string;
  jd_hash: string;
  bullets: Array<{
    bullet: string;
    atom_ids: string[];
    confidence: number;
    verification: {
      matched_count: number;
      top_score: number;
    };
  }>;
  matched_atom_ids: string[];
  unmatched_bullets: string[];
  overall_score: number;
  threshold: number;
  created_at: string;
}

export interface VerifyAndGenerateRequest {
  job_card_id?: string;
  jd_text?: string;
  generate_resume: boolean;
  generate_cover_letter: boolean;
  template: "modern" | "classic" | "minimal";
  sections: Array<"summary" | "experience" | "skills" | "education" | "certifications" | "projects">;
  max_bullets_per_role: number;
}

export interface VerifyAndGenerateResponse {
  verification: VerificationResultResponse;
  documents: GeneratedDocument[];
}

// ─── Current user ─────────────────────────────────────────────

export interface UserResponse {
  id: string;
  email: string;
  role: string;
  email_verified: boolean;
  created_at: string;
}

export const authApi = {
  login: (data: { email: string; password: string }) =>
    fetchApi<UserResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  logout: () =>
    fetchApi<void>("/api/v1/auth/logout", {
      method: "POST",
    }),

  register: (data: { email: string; password: string; role?: string }) =>
    fetchApi<UserResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  verifyEmail: (token: string) =>
    fetchApi<{ email_verified: boolean; message: string }>("/api/v1/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),

  me: () => fetchApi<UserResponse>("/api/v1/auth/me"),
};

// API functions
export const profileApi = {
  get: () =>
    fetchApi<{
      id: string;
      full_name: string;
      headline: string | null;
      email: string | null;
      phone: string | null;
      location: string | null;
      linkedin_url: string | null;
      github_url: string | null;
      portfolio_url: string | null;
      target_role: string | null;
      target_industries: string[];
      summary: string | null;
    }>("/api/v1/profile"),

  listEducation: () => fetchApi<any[]>("/api/v1/profile/education"),
};

export const atomApi = {
  list: (params?: { source?: string; context_kind?: string }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
          searchParams.set(key, String(value));
        }
      });
    }
    return fetchApi<Atom[]>(`/api/v1/atoms?${searchParams.toString()}`);
  },

  get: (id: string) => fetchApi<Atom>(`/api/v1/atoms/${id}`),

  create: (data: AtomCreate) =>
    fetchApi<Atom>("/api/v1/atoms", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  update: (id: string, data: AtomUpdate) =>
    fetchApi<Atom>(`/api/v1/atoms/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  remove: (id: string) =>
    fetchApi<void>(`/api/v1/atoms/${id}`, {
      method: "DELETE",
    }),
};

export const generateApi = {
  bullets: (data: {
    job_description: string;
    max_bullets?: number;
    top_k_atoms?: number;
  }) => fetchApi<GenerateResponse>("/api/v1/generate/bullets", {
    method: "POST",
    body: JSON.stringify(data),
  }),

  verifyAndGenerate: (data: VerifyAndGenerateRequest) =>
    fetchApi<VerifyAndGenerateResponse>("/api/v1/verify/jd", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listDocuments: (params?: {
    job_card_id?: string;
    kind?: "resume" | "cover_letter" | "combined";
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
          searchParams.set(key, String(value));
        }
      });
    }
    return fetchApi<GeneratedDocument[]>(`/api/v1/documents?${searchParams.toString()}`);
  },

  getDocument: (id: string) => fetchApi<GeneratedDocument>(`/api/v1/documents/${id}`),
};

export const tailorApi = {
  tailor: (data: { job_description: string }) =>
    fetchApi<TailorResponse>("/api/v1/tailor", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

export const verifyApi = {
  verify: (data: VerifyRequest) =>
    fetchApi<VerifyResponse>("/api/v1/verify", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

export const exportApi = {
  export: (data: ExportRequest) =>
    fetchApi<Blob>("/api/v1/export", {
      method: "POST",
      body: JSON.stringify(data),
    }, "blob"),
};

// ── Recruiter directory ─────────────────────────────────────────

export interface PublicProfileResponse {
  id: string;
  user_id: string;
  full_name: string;
  headline: string | null;
  summary: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  target_role: string | null;
  target_industries: string[];
  target_locations: string[];
  salary_min: number | null;
  salary_max: number | null;
  visibility_opt_in: boolean;
  created_at: string;
  updated_at: string;
}

export const recruiterApi = {
  directory: () => fetchApi<PublicProfileResponse[]>("/api/v1/recruiters/directory"),
};

export const jobApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    query?: string;
    source?: JobSource;
    location?: string;
    is_remote?: boolean;
    industry?: string;
    salary_min?: number;
    sort_by?: "posted_date" | "salary_max" | "title" | "company" | "match";
    sort_order?: "asc" | "desc";
    min_match?: number;
  }) => {
    const searchParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
          searchParams.set(key, String(value));
        }
      });
    }
    return fetchApi<JobSearchResponse>(`/api/v1/jobs?${searchParams.toString()}`);
  },

  get: (id: string) => fetchApi<JobCard>(`/api/v1/jobs/${id}`),

  match: (id: string) => fetchApi<MatchResponse>(`/api/v1/jobs/${id}/match`),

  sync: (params?: {
    queries?: string[];
    sources?: JobSource[];
    limit_per_source?: number;
  }) => fetchApi<IngestionRunResponse>("/api/v1/jobs/sync", {
    method: "POST",
    body: JSON.stringify(params),
  }),

  stats: () => fetchApi<JobStatsResponse>("/api/v1/jobs/stats"),

  action: (jobId: string, action: UserJobActionEnum) =>
    fetchApi<UserJobActionResponse>(`/api/v1/jobs/${jobId}/action?action=${action}`, {
      method: "POST",
    }),

  listActions: (action?: UserJobActionEnum) => {
    const params = action ? `?action=${action}` : "";
    return fetchApi<UserJobActionResponse[]>(`/api/v1/jobs/actions${params}`);
  },
};
