"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  jobApi,
  atomApi,
  verifyApi,
  exportApi,
  authApi,
  recruiterApi,
  tailorApi,
  type TailorResponse,
  type JobCard,
  type UserJobActionEnum,
  type JobSource,
  type Atom,
  type AtomCreate,
  type AtomUpdate,
  type VerifyRequest,
  type ExportRequest,
} from "./api";

// Job list hooks
export function useJobs(params?: {
  skip?: number;
  limit?: number;
  search?: string;
  source?: JobSource;
  location?: string;
  is_remote?: boolean;
  industry?: string;
  min_salary?: number;
  posted_after?: string;
  sort_by?: "posted_date" | "salary_max" | "title" | "company" | "match";
  sort_order?: "asc" | "desc";
  min_match?: number;
}) {
  return useQuery({
    queryKey: ["jobs", params],
    queryFn: () => jobApi.list(params),
    staleTime: 5 * 60 * 1000, // 5 minutes
    gcTime: 10 * 60 * 1000, // 10 minutes
  });
}

export function useJob(id: string | null) {
  return useQuery({
    queryKey: ["job", id],
    queryFn: () => jobApi.get(id!),
    enabled: !!id,
  });
}

export function useJobMatch(id: string | null) {
  return useQuery({
    queryKey: ["jobMatch", id],
    queryFn: () => jobApi.match(id!),
    enabled: !!id,
  });
}

export function useJobStats() {
  return useQuery({
    queryKey: ["jobStats"],
    queryFn: jobApi.stats,
  });
}

export function useJobActions(action?: UserJobActionEnum) {
  return useQuery({
    queryKey: ["jobActions", action],
    queryFn: () => jobApi.listActions(action),
  });
}

// Mutations
export function useJobSync() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (params?: {
      queries?: string[];
      sources?: JobSource[];
      limit_per_source?: number;
    }) => jobApi.sync(params),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["jobStats"] });
    },
  });
}

export function useJobAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ jobId, action }: { jobId: string; action: UserJobActionEnum }) =>
      jobApi.action(jobId, action),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobActions"] });
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

// Atom hooks
export function useAtoms(params?: { source?: string; context_kind?: string }) {
  return useQuery({
    queryKey: ["atoms", params],
    queryFn: () => atomApi.list(params),
    staleTime: 5 * 60 * 1000,
    gcTime: 10 * 60 * 1000,
  });
}

export function useAtom(id: string | null) {
  return useQuery({
    queryKey: ["atom", id],
    queryFn: () => atomApi.get(id!),
    enabled: !!id,
  });
}

export function useAtomCreate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: AtomCreate) => atomApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["atoms"] });
    },
  });
}

export function useAtomUpdate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: AtomUpdate }) =>
      atomApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["atoms"] });
    },
  });
}

export function useAtomDelete() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => atomApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["atoms"] });
    },
  });
}

// Verify hook
export function useVerify() {
  return useMutation({
    mutationFn: (data: VerifyRequest) => verifyApi.verify(data),
  });
}

export function useTailor() {
  return useMutation({
    mutationFn: (data: { job_description: string }) => tailorApi.tailor(data),
  });
}

// Export hook
export function useExport() {
  return useMutation({
    mutationFn: (data: ExportRequest) => exportApi.export(data),
  });
}

// Auth hooks
export function useAuth() {
  return useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => authApi.me(),
    staleTime: 5 * 60 * 1000,
  });
}

export function useLogin() {
  return useMutation({
    mutationFn: (data: { email: string; password: string }) => authApi.login(data),
  });
}

export function useRegister() {
  return useMutation({
    mutationFn: (data: { email: string; password: string; role?: string }) =>
      authApi.register(data),
  });
}

export function useLogout() {
  return useMutation({
    mutationFn: () => authApi.logout(),
  });
}

// Recruiter directory hook
export function useRecruiters(enabled = true) {
  return useQuery({
    queryKey: ["recruiters"],
    queryFn: () => recruiterApi.directory(),
    enabled,
    staleTime: 5 * 60 * 1000, // 5 minutes
    gcTime: 10 * 60 * 1000, // 10 minutes
  });
}

// Utility function to format salary
export function formatSalary(job: JobCard): string {
  if (!job.salary_min && !job.salary_max) return "Salary not specified";

  const currency = job.salary_currency || "USD";
  const interval = job.salary_period || "yearly";

  if (job.salary_min && job.salary_max) {
    return `${currency} ${job.salary_min.toLocaleString()} - ${job.salary_max.toLocaleString()} / ${interval}`;
  }
  if (job.salary_min) {
    return `${currency} ${job.salary_min.toLocaleString()}+ / ${interval}`;
  }
  if (job.salary_max) {
    return `Up to ${currency} ${job.salary_max.toLocaleString()} / ${interval}`;
  }
  return "Salary not specified";
}

// Utility function to format date
export function formatDate(dateString: string | null): string {
  if (!dateString) return "Unknown date";
  try {
    return new Date(dateString).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return "Invalid date";
  }
}

// Utility function to get match score color
export function getMatchScoreColor(score: number): string {
  if (score >= 80) return "text-green-600 bg-green-100";
  if (score >= 60) return "text-yellow-600 bg-yellow-100";
  if (score >= 40) return "text-orange-600 bg-orange-100";
  return "text-red-600 bg-red-100";
}

// Utility function to get match score label
export function getMatchScoreLabel(score: number): string {
  if (score >= 80) return "Excellent match";
  if (score >= 60) return "Good match";
  if (score >= 40) return "Fair match";
  return "Poor match";
}
