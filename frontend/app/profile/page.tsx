"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent } from "react";
import { useAuth, useRegister } from "@/app/lib/hooks";
import { authApi, type UserResponse } from "@/app/lib/api";

type Tab = "basics" | "education" | "certifications" | "files" | "targeting";

interface UserProfileResponse {
  id: string;
  full_name: string;
  headline: string | null;
  summary: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  target_role: string | null;
  target_industries: string[];
  target_locations: string[];
  salary_min: number | null;
  salary_max: number | null;
  timezone: string;
  locale: string;
  visibility_opt_in: boolean;
  created_at: string;
  updated_at: string;
}

interface EducationResponse {
  id: string;
  profile_id: string;
  institution: string;
  degree: string;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  gpa: number | null;
  honors: string | null;
  activities: string | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

interface CertificationResponse {
  id: string;
  profile_id: string;
  name: string;
  issuer: string;
  credential_id: string | null;
  credential_url: string | null;
  issued_date: string | null;
  expires_date: string | null;
  skills: string[];
  created_at: string;
  updated_at: string;
}

interface ProfileFileResponse {
  id: string;
  profile_id: string;
  kind: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  storage_path: string;
  ocr_text: string | null;
  parsed_data: Record<string, unknown> | null;
  created_at: string;
}

type FileKind = "degree" | "certificate" | "resume" | "transcript" | "portfolio" | "other";

// Form state types (all strings for input handling)
interface EducationFormData {
  institution: string;
  degree: string;
  field_of_study: string;
  start_date: string;
  end_date: string;
  gpa: string;
  honors: string;
  activities: string;
  description: string;
}

interface CertificationFormData {
  name: string;
  issuer: string;
  credential_id: string;
  credential_url: string;
  issued_date: string;
  expires_date: string;
  skills: string; // comma-separated string for input
}

const FILE_KIND_LABELS: Record<FileKind, string> = {
  degree: "Degree",
  certificate: "Certificate",
  resume: "Resume",
  transcript: "Transcript",
  portfolio: "Portfolio",
  other: "Other",
};

const TAB_LABELS: Record<Tab, string> = {
  basics: "Basics",
  education: "Education",
  certifications: "Certifications",
  files: "Files",
  targeting: "Targeting",
};

export default function ProfilePage() {
  const [activeTab, setActiveTab] = useState<Tab>("basics");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [profile, setProfile] = useState<UserProfileResponse | null>(null);
  const [educations, setEducations] = useState<EducationResponse[]>([]);
  const [eduForm, setEduForm] = useState<EducationFormData>({
    institution: "",
    degree: "",
    field_of_study: "",
    start_date: "",
    end_date: "",
    gpa: "",
    honors: "",
    activities: "",
    description: "",
  });
  const [editingEduId, setEditingEduId] = useState<string | null>(null);
  const [eduLoading, setEduLoading] = useState(false);
  const [certifications, setCertifications] = useState<CertificationResponse[]>([]);
  const [certForm, setCertForm] = useState<CertificationFormData>({
    name: "",
    issuer: "",
    credential_id: "",
    credential_url: "",
    issued_date: "",
    expires_date: "",
    skills: "",
  });
  const [editingCertId, setEditingCertId] = useState<string | null>(null);
  const [certLoading, setCertLoading] = useState(false);
  const [files, setFiles] = useState<ProfileFileResponse[]>([]);
  const [fileUploading, setFileUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedFileKind, setSelectedFileKind] = useState<FileKind>("resume");

  // Onboarding wizard state (used only while the user has no profile)
  const [wizardStep, setWizardStep] = useState<"basics" | "details" | "review">("basics");
  const [wizardForm, setWizardForm] = useState({
    full_name: "",
    email: "",
    headline: "",
    summary: "",
    target_role: "",
    target_industries: "",
    target_locations: "",
  });

  const { data: user, isLoading: authLoading } = useAuth();
  const [viewer, setViewer] = useState<UserResponse | null>(user ?? null);
  const [regForm, setRegForm] = useState({
    email: "",
    password: "",
    role: "job_seeker",
  });
  const [verifyToken, setVerifyToken] = useState("");
  const registerMutation = useRegister();

  useEffect(() => {
    if (user) setViewer(user);
  }, [user]);

  const fetchAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [profileRes, eduRes, certRes, filesRes] = await Promise.all([
        fetch("/api/v1/profile", { credentials: "include" }),
        fetch("/api/v1/profile/education", { credentials: "include" }),
        fetch("/api/v1/profile/certifications", { credentials: "include" }),
        fetch("/api/v1/profile/files", { credentials: "include" }),
      ]);

      if (profileRes.ok) {
        const data = await profileRes.json();
        setProfile(data);
      }
      if (eduRes.ok) {
        const data = await eduRes.json();
        setEducations(data);
      }
      if (certRes.ok) {
        const data = await certRes.json();
        setCertifications(data);
      }
      if (filesRes.ok) {
        const data = await filesRes.json();
        setFiles(data);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load profile data");
    } finally {
      setLoading(false);
    }
  };

  const [initialized, setInitialized] = useState(false);

  useEffect(() => {
    if (viewer && viewer.email_verified) {
      fetchAll().then(() => setInitialized(true));
    }
  }, [viewer]);

  const handleProfileChange = (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name } = e.target;
    const value = e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value;
    setProfile((prev) => (prev ? { ...prev, [name]: value } : null));
  };

  const handleProfileArrayChange = (name: string, value: string[]) => {
    setProfile((prev) => (prev ? { ...prev, [name]: value } : null));
  };

  const handleProfileSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const { id: _id, created_at: _created_at, updated_at: _updated_at, ...updateData } = profile;
      const response = await fetch("/api/v1/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(updateData),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      setProfile(data);
      setSuccess("Profile saved successfully");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setLoading(false);
    }
  };

  const handleRegChange = (
    e: ChangeEvent<HTMLInputElement | HTMLSelectElement>
  ) => {
    const { name, value } = e.target;
    setRegForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data = await registerMutation.mutateAsync(regForm);
      setViewer(data);
      setSuccess("Account created. Please verify your email.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyEmail = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await authApi.verifyEmail(verifyToken);
      setViewer((prev) =>
        prev ? { ...prev, email_verified: true } : null
      );
      setSuccess("Email verified! You can now complete your profile.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  const handleEduChange = (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setEduForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleEduGpaChange = (value: string) => {
    setEduForm((prev) => ({ ...prev, gpa: value }));
  };

  const startEduEdit = (edu: EducationResponse) => {
    setEduForm({
      institution: edu.institution,
      degree: edu.degree,
      field_of_study: edu.field_of_study || "",
      start_date: edu.start_date || "",
      end_date: edu.end_date || "",
      gpa: edu.gpa?.toString() || "",
      honors: edu.honors || "",
      activities: edu.activities || "",
      description: edu.description || "",
    });
    setEditingEduId(edu.id);
  };

  const cancelEduEdit = () => {
    setEduForm({
      institution: "",
      degree: "",
      field_of_study: "",
      start_date: "",
      end_date: "",
      gpa: "",
      honors: "",
      activities: "",
      description: "",
    });
    setEditingEduId(null);
  };

  const handleEduSave = async (e: FormEvent) => {
    e.preventDefault();
    setEduLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data = {
        institution: eduForm.institution,
        degree: eduForm.degree,
        field_of_study: eduForm.field_of_study || null,
        start_date: eduForm.start_date || null,
        end_date: eduForm.end_date || null,
        gpa: eduForm.gpa ? parseFloat(eduForm.gpa as string) : null,
        honors: eduForm.honors || null,
        activities: eduForm.activities || null,
        description: eduForm.description || null,
      };

      let response: Response;
      if (editingEduId) {
        response = await fetch(`/api/v1/profile/education/${editingEduId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(data),
        });
      } else {
        response = await fetch("/api/v1/profile/education", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(data),
        });
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const saved = await response.json();
      setEducations((prev) =>
        editingEduId
          ? prev.map((e) => (e.id === editingEduId ? saved : e))
          : [...prev, saved]
      );
      cancelEduEdit();
      setSuccess(editingEduId ? "Education updated" : "Education added");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setEduLoading(false);
    }
  };

  const handleEduDelete = async (id: string) => {
    if (!confirm("Delete this education entry?")) return;
    setError(null);
    try {
      const response = await fetch(`/api/v1/profile/education/${id}`, {
        method: "DELETE",
        credentials: "include",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setEducations((prev) => prev.filter((e) => e.id !== id));
      setSuccess("Education deleted");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const handleCertChange = (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setCertForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleCertSkillsChange = (value: string) => {
    setCertForm((prev) => ({ ...prev, skills: value }));
  };

  const startCertEdit = (cert: CertificationResponse) => {
    setCertForm({
      name: cert.name,
      issuer: cert.issuer,
      credential_id: cert.credential_id || "",
      credential_url: cert.credential_url || "",
      issued_date: cert.issued_date || "",
      expires_date: cert.expires_date || "",
      skills: cert.skills.join(", "),
    });
    setEditingCertId(cert.id);
  };

  const cancelCertEdit = () => {
    setCertForm({
      name: "",
      issuer: "",
      credential_id: "",
      credential_url: "",
      issued_date: "",
      expires_date: "",
      skills: "",
    });
    setEditingCertId(null);
  };

  const handleCertSave = async (e: FormEvent) => {
    e.preventDefault();
    setCertLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const data = {
        name: certForm.name,
        issuer: certForm.issuer,
        credential_id: certForm.credential_id || null,
        credential_url: certForm.credential_url || null,
        issued_date: certForm.issued_date || null,
        expires_date: certForm.expires_date || null,
        skills: certForm.skills ? certForm.skills.split(",").map((s) => s.trim()).filter(Boolean) : [],
      };

      let response: Response;
      if (editingCertId) {
        response = await fetch(`/api/v1/profile/certifications/${editingCertId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(data),
        });
      } else {
        response = await fetch("/api/v1/profile/certifications", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(data),
        });
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const saved = await response.json();
      setCertifications((prev) =>
        editingCertId
          ? prev.map((c) => (c.id === editingCertId ? saved : c))
          : [...prev, saved]
      );
      cancelCertEdit();
      setSuccess(editingCertId ? "Certification updated" : "Certification added");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setCertLoading(false);
    }
  };

  const handleCertDelete = async (id: string) => {
    if (!confirm("Delete this certification?")) return;
    setError(null);
    try {
      const response = await fetch(`/api/v1/profile/certifications/${id}`, {
        method: "DELETE",
        credentials: "include",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setCertifications((prev) => prev.filter((c) => c.id !== id));
      setSuccess("Certification deleted");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setError(null);
    }
  };

  const handleFileUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Please select a file");
      return;
    }
    setFileUploading(true);
    setError(null);
    setSuccess(null);
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("kind", selectedFileKind);
      const response = await fetch("/api/v1/profile/files", {
        method: "POST",
        credentials: "include",
        body: formData,
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const saved = await response.json();
      setFiles((prev) => [...prev, saved]);
      setSelectedFile(null);
      setSuccess("File uploaded successfully");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setFileUploading(false);
    }
  };

  const handleFileDelete = async (id: string) => {
    if (!confirm("Delete this file?")) return;
    setError(null);
    try {
      const response = await fetch(`/api/v1/profile/files/${id}`, {
        method: "DELETE",
        credentials: "include",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setFiles((prev) => prev.filter((f) => f.id !== id));
      setSuccess("File deleted");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (dateStr: string) => new Date(dateStr).toLocaleDateString();

  if (authLoading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body empty-state">
              <div className="spinner" style={{ width: "2rem", height: "2rem", margin: "0 auto" }} />
              <p className="mt-4">Signing in…</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!viewer) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "42rem" }}>
          <header className="page-header text-center">
            <h1 className="page-title">Create Your Account</h1>
            <p className="page-subtitle">
              Join Career Vault to build your profile and apply to jobs.
            </p>
          </header>

          <div className="card">
            <div className="card-body">
              <form onSubmit={handleRegister} className="space-y-5">
                <div>
                  <label htmlFor="email" className="label">Email *</label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    placeholder="you@example.com"
                    value={regForm.email}
                    onChange={handleRegChange}
                    required
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="password" className="label">Password *</label>
                  <input
                    id="password"
                    name="password"
                    type="password"
                    placeholder="••••••••"
                    value={regForm.password}
                    onChange={handleRegChange}
                    required
                    minLength={8}
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="role" className="label">I am a *</label>
                  <select
                    id="role"
                    name="role"
                    value={regForm.role}
                    onChange={handleRegChange}
                    className="input"
                  >
                    <option value="job_seeker">Job Seeker</option>
                    <option value="recruiter">Recruiter</option>
                  </select>
                </div>

                {error && (
                  <div className="alert alert-error">
                    <strong>Error:</strong> {error}
                  </div>
                )}
                {success && <div className="alert alert-success">{success}</div>}

                <button
                  type="submit"
                  disabled={loading}
                  className="btn btn-primary w-full py-3"
                >
                  {loading ? "Creating account…" : "Create Account"}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!viewer.email_verified) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "42rem" }}>
          <header className="page-header text-center">
            <h1 className="page-title">Verify Your Email</h1>
            <p className="page-subtitle">
              A verification link was sent to your email. Enter the token below.
            </p>
          </header>

          <div className="card">
            <div className="card-body">
              <form onSubmit={handleVerifyEmail} className="space-y-5">
                <div>
                  <label htmlFor="token" className="label">Verification Token *</label>
                  <input
                    id="token"
                    name="token"
                    type="text"
                    placeholder="Enter verification token"
                    value={verifyToken}
                    onChange={(e) => setVerifyToken(e.target.value)}
                    required
                    className="input"
                  />
                  <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                    Check your console/terminal for the mock email link.
                  </p>
                </div>

                {error && (
                  <div className="alert alert-error">
                    <strong>Error:</strong> {error}
                  </div>
                )}
                {success && <div className="alert alert-success">{success}</div>}

                <button
                  type="submit"
                  disabled={loading}
                  className="btn btn-primary w-full py-3"
                >
                  {loading ? "Verifying…" : "Verify Email"}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!initialized || loading) {
    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
          <div className="card">
            <div className="card-body empty-state">
              <div className="spinner" style={{ width: "2rem", height: "2rem", margin: "0 auto" }} />
              <p className="mt-4">Loading profile...</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!profile) {
    const isRecruiter = viewer?.role === "recruiter";

    const handleWizardChange = (
      e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>
    ) => {
      const { name, value } = e.target;
      setWizardForm((prev) => ({ ...prev, [name]: value }));
    };

    const handleWizardSubmit = async (e: FormEvent) => {
      e.preventDefault();
      setLoading(true);
      setError(null);
      setSuccess(null);
      try {
        const data = {
          full_name: wizardForm.full_name,
          email: wizardForm.email,
          headline: wizardForm.headline || null,
          summary: wizardForm.summary || null,
          target_role: isRecruiter ? null : wizardForm.target_role || null,
          target_industries: isRecruiter
            ? []
            : wizardForm.target_industries.split(",").map((s) => s.trim()).filter(Boolean),
          target_locations: isRecruiter
            ? []
            : wizardForm.target_locations.split(",").map((s) => s.trim()).filter(Boolean),
          phone: null,
          location: null,
          linkedin_url: null,
          github_url: null,
          portfolio_url: null,
          salary_min: null,
          salary_max: null,
          timezone: "UTC",
          locale: "en-US",
        };
        const response = await fetch("/api/v1/profile", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(data),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const newProfile = await response.json();
        setProfile(newProfile);
        setWizardStep("basics");
        setSuccess("Profile created successfully");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Create failed");
      } finally {
        setLoading(false);
      }
    };

    const nextStep = () => {
      setWizardStep((prev) =>
        prev === "basics" ? (isRecruiter ? "review" : "details") : "review"
      );
    };
    const prevStep = () => {
      setWizardStep((prev) => {
        if (prev === "review") return isRecruiter ? "basics" : "details";
        if (prev === "details") return "basics";
        return prev;
      });
    };

    return (
      <div className="page-container">
        <div className="page-wrapper" style={{ maxWidth: "42rem" }}>
          <header className="page-header text-center">
            <h1 className="page-title">Create Your Profile</h1>
            <p className="page-subtitle">
              {wizardStep === "review" ? "Review your information before creating" : "Step 1 of 3 — Your details"}
            </p>
          </header>

          <div className="card">
            <div className="card-body">
              {wizardStep === "basics" && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    nextStep();
                  }}
                  className="space-y-5"
                >
                  <div>
                    <label htmlFor="full_name" className="label">Full Name *</label>
                    <input
                      id="full_name"
                      name="full_name"
                      type="text"
                      placeholder="Your full name"
                      required
                      value={wizardForm.full_name}
                      onChange={handleWizardChange}
                      className="input"
                    />
                  </div>
                  <div>
                    <label htmlFor="email" className="label">Email *</label>
                    <input
                      id="email"
                      name="email"
                      type="email"
                      placeholder="you@example.com"
                      required
                      value={wizardForm.email}
                      onChange={handleWizardChange}
                      className="input"
                    />
                  </div>

                  {error && (
                    <div className="alert alert-error"><strong>Error:</strong> {error}</div>
                  )}

                  <div className="flex gap-3">
                    <button type="submit" disabled={loading} className="btn btn-primary flex-1 py-3">
                      {loading ? "Continuing…" : "Continue"}
                    </button>
                  </div>
                </form>
              )}

              {wizardStep === "details" && !isRecruiter && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    nextStep();
                  }}
                  className="space-y-5"
                >
                  <div>
                    <label htmlFor="headline" className="label">Headline</label>
                    <input
                      id="headline"
                      name="headline"
                      type="text"
                      placeholder="Senior Software Engineer | AI Enthusiast"
                      maxLength={220}
                      value={wizardForm.headline}
                      onChange={handleWizardChange}
                      className="input"
                    />
                  </div>
                  <div>
                    <label htmlFor="summary" className="label">Professional Summary</label>
                    <textarea
                      id="summary"
                      name="summary"
                      placeholder="Brief overview of your experience and goals..."
                      rows={4}
                      value={wizardForm.summary}
                      onChange={handleWizardChange}
                      className="input textarea"
                    />
                  </div>
                  <div>
                    <label htmlFor="target_role" className="label">Target Role</label>
                    <input
                      id="target_role"
                      name="target_role"
                      type="text"
                      placeholder="Senior Software Engineer"
                      value={wizardForm.target_role}
                      onChange={handleWizardChange}
                      className="input"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="target_industries" className="label">Target Industries (comma-separated)</label>
                      <input
                        id="target_industries"
                        name="target_industries"
                        type="text"
                        placeholder="Technology, Finance, Healthcare"
                        value={wizardForm.target_industries}
                        onChange={handleWizardChange}
                        className="input"
                      />
                    </div>
                    <div>
                      <label htmlFor="target_locations" className="label">Target Locations (comma-separated)</label>
                      <input
                        id="target_locations"
                        name="target_locations"
                        type="text"
                        placeholder="San Francisco, New York, Remote"
                        value={wizardForm.target_locations}
                        onChange={handleWizardChange}
                        className="input"
                      />
                    </div>
                  </div>

                  {error && (
                    <div className="alert alert-error"><strong>Error:</strong> {error}</div>
                  )}

                  <div className="flex gap-3">
                    <button type="button" onClick={prevStep} disabled={loading} className="btn btn-secondary flex-1">
                      Back
                    </button>
                    <button type="submit" disabled={loading} className="btn btn-primary flex-1 py-3">
                      {loading ? "Continuing…" : "Continue"}
                    </button>
                  </div>
                </form>
              )}

              {wizardStep === "review" && (
                <form onSubmit={handleWizardSubmit} className="space-y-5">
                  <div>
                    <p className="font-medium" style={{ color: "var(--text-primary)" }}>Full Name</p>
                    <p className="text-sm" style={{ color: "var(--text-muted)" }}>{wizardForm.full_name}</p>
                  </div>
                  <div>
                    <p className="font-medium" style={{ color: "var(--text-primary)" }}>Email</p>
                    <p className="text-sm" style={{ color: "var(--text-muted)" }}>{wizardForm.email}</p>
                  </div>
                  {!isRecruiter && (
                    <>
                      <div>
                        <p className="font-medium" style={{ color: "var(--text-primary)" }}>Headline</p>
                        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                          {wizardForm.headline || "—"}
                        </p>
                      </div>
                      <div>
                        <p className="font-medium" style={{ color: "var(--text-primary)" }}>Target Role</p>
                        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                          {wizardForm.target_role || "—"}
                        </p>
                      </div>
                    </>
                  )}
                  {isRecruiter && (
                    <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                      Recruiter onboarding is short — confirm your details below.
                    </p>
                  )}

                  {error && (
                    <div className="alert alert-error"><strong>Error:</strong> {error}</div>
                  )}

                  <div className="flex gap-3">
                    {!isRecruiter && (
                      <button
                        type="button"
                        onClick={prevStep}
                        disabled={loading}
                        className="btn btn-secondary flex-1"
                      >
                        Back
                      </button>
                    )}
                    <button
                      type="submit"
                      disabled={loading}
                      className="btn btn-primary flex-1 py-3"
                    >
                      {loading ? "Creating…" : "Create Profile"}
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-wrapper" style={{ maxWidth: "56rem" }}>
        <header className="page-header flex items-center justify-between">
          <div>
            <h1 className="page-title" style={{ fontSize: "clamp(1.5rem, 3vw, 2rem)" }}>
              {profile.full_name}
            </h1>
            <p className="page-subtitle">{profile.headline || "Career Profile"}</p>
          </div>
        </header>

        <nav className="card mb-5" style={{ overflow: "hidden" }}>
          <ul className="flex" role="tablist" aria-label="Profile sections">
            {(Object.keys(TAB_LABELS) as Tab[]).map((tab) => (
              <li key={tab} role="presentation">
                <button
                  role="tab"
                  aria-selected={activeTab === tab}
                  aria-controls={`panel-${tab}`}
                  id={`tab-${tab}`}
                  onClick={() => setActiveTab(tab)}
                  className={`tab-btn ${activeTab === tab ? "tab-btn-active" : ""}`}
                  style={{
                    padding: "0.875rem 1.25rem",
                    border: "none",
                    background: "transparent",
                    cursor: "pointer",
                    fontSize: "0.875rem",
                    fontWeight: 500,
                    color: activeTab === tab ? "var(--accent-gold)" : "var(--text-muted)",
                    borderBottom: activeTab === tab ? "2px solid var(--accent-gold)" : "2px solid transparent",
                    transition: "all 0.2s ease",
                  }}
                >
                  {TAB_LABELS[tab]}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <div role="tabpanel" id="panel-basics" aria-labelledby="tab-basics" hidden={activeTab !== "basics"}>
          <form onSubmit={handleProfileSave} className="card space-y-5">
            <div className="card-header">
              <h2 className="card-title">Basic Information</h2>
            </div>
            <div className="card-body space-y-5">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="full_name" className="label">Full Name *</label>
                  <input
                    id="full_name"
                    name="full_name"
                    type="text"
                    value={profile.full_name}
                    onChange={handleProfileChange}
                    required
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="headline" className="label">Headline</label>
                  <input
                    id="headline"
                    name="headline"
                    type="text"
                    value={profile.headline || ""}
                    onChange={handleProfileChange}
                    maxLength={220}
                    className="input"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="summary" className="label">Professional Summary</label>
                <textarea
                  id="summary"
                  name="summary"
                  value={profile.summary || ""}
                  onChange={handleProfileChange}
                  placeholder="Brief overview of your experience and goals..."
                  rows={4}
                  className="input textarea"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="email" className="label">Email *</label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    value={profile.email || ""}
                    onChange={handleProfileChange}
                    required
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="phone" className="label">Phone</label>
                  <input
                    id="phone"
                    name="phone"
                    type="tel"
                    value={profile.phone || ""}
                    onChange={handleProfileChange}
                    className="input"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="location" className="label">Location</label>
                <input
                  id="location"
                  name="location"
                  type="text"
                  value={profile.location || ""}
                  onChange={handleProfileChange}
                  className="input"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="linkedin_url" className="label">LinkedIn</label>
                  <input
                    id="linkedin_url"
                    name="linkedin_url"
                    type="url"
                    value={profile.linkedin_url || ""}
                    onChange={handleProfileChange}
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="github_url" className="label">GitHub</label>
                  <input
                    id="github_url"
                    name="github_url"
                    type="url"
                    value={profile.github_url || ""}
                    onChange={handleProfileChange}
                    className="input"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="portfolio_url" className="label">Portfolio / Website</label>
                <input
                  id="portfolio_url"
                  name="portfolio_url"
                  type="url"
                  value={profile.portfolio_url || ""}
                  onChange={handleProfileChange}
                  className="input"
                />
              </div>

              <div className="flex items-start gap-3">
                <input
                  id="visibility_opt_in"
                  name="visibility_opt_in"
                  type="checkbox"
                  checked={profile.visibility_opt_in === true}
                  onChange={handleProfileChange}
                  className="mt-0.5 shrink-0"
                />
                <div>
                  <label htmlFor="visibility_opt_in" className="label text-sm leading-none">
                    Make my profile visible to recruiters
                  </label>
                  <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                    Recruiters can discover and contact you from the recruiter directory.
                  </p>
                </div>
              </div>

              {error && <div className="alert alert-error"><strong>Error:</strong> {error}</div>}
              {success && <div className="alert alert-success">{success}</div>}

              <div className="flex gap-3 pt-4 border-t" style={{ borderColor: "var(--border-subtle)" }}>
                <button type="submit" disabled={loading} className="btn btn-primary flex-1 py-3">
                  {loading ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </div>
          </form>
        </div>

        <div role="tabpanel" id="panel-education" aria-labelledby="tab-education" hidden={activeTab !== "education"}>
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="card-title">Education</h2>
              <button
                onClick={() => {
                  setEditingEduId("new");
                  setEduForm({
                    institution: "",
                    degree: "",
                    field_of_study: "",
                    start_date: "",
                    end_date: "",
                    gpa: "",
                    honors: "",
                    activities: "",
                    description: "",
                  });
                }}
                className="btn btn-primary"
              >
                + Add Education
              </button>
            </div>
            <div className="card-body">
              {(editingEduId !== null || educations.length === 0) && (
                <form onSubmit={handleEduSave} className="mb-6 p-4 border rounded-lg" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-secondary)" }}>
                  <h3 className="mb-4" style={{ color: "var(--text-primary)" }}>
                    {editingEduId ? "Edit Education" : "Add Education"}
                  </h3>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="institution" className="label">Institution *</label>
                      <input
                        id="institution"
                        name="institution"
                        type="text"
                        value={eduForm.institution || ""}
                        onChange={handleEduChange}
                        required
                        className="input"
                        placeholder="Stanford University"
                      />
                    </div>
                    <div>
                      <label htmlFor="degree" className="label">Degree *</label>
                      <input
                        id="degree"
                        name="degree"
                        type="text"
                        value={eduForm.degree || ""}
                        onChange={handleEduChange}
                        required
                        className="input"
                        placeholder="M.S. Computer Science"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="field_of_study" className="label">Field of Study</label>
                      <input
                        id="field_of_study"
                        name="field_of_study"
                        type="text"
                        value={eduForm.field_of_study || ""}
                        onChange={handleEduChange}
                        className="input"
                        placeholder="Machine Learning"
                      />
                    </div>
                    <div>
                      <label htmlFor="gpa" className="label">GPA</label>
                      <input
                        id="gpa"
                        name="gpa"
                        type="number"
                        step="0.01"
                        min="0"
                        max="4"
                        value={eduForm.gpa || ""}
                        onChange={(e) => handleEduGpaChange(e.target.value)}
                        className="input"
                        placeholder="3.8"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="start_date" className="label">Start Date</label>
                      <input
                        id="start_date"
                        name="start_date"
                        type="date"
                        value={eduForm.start_date || ""}
                        onChange={handleEduChange}
                        className="input"
                      />
                    </div>
                    <div>
                      <label htmlFor="end_date" className="label">End Date</label>
                      <input
                        id="end_date"
                        name="end_date"
                        type="date"
                        value={eduForm.end_date || ""}
                        onChange={handleEduChange}
                        className="input"
                      />
                    </div>
                  </div>
                  <div className="mb-4">
                    <label htmlFor="honors" className="label">Honors</label>
                    <input
                      id="honors"
                      name="honors"
                      type="text"
                      value={eduForm.honors || ""}
                      onChange={handleEduChange}
                      className="input"
                      placeholder="Summa Cum Laude, Dean's List"
                    />
                  </div>
                  <div className="mb-4">
                    <label htmlFor="activities" className="label">Activities</label>
                    <input
                      id="activities"
                      name="activities"
                      type="text"
                      value={eduForm.activities || ""}
                      onChange={handleEduChange}
                      className="input"
                      placeholder="Student Government, ACM Chapter President"
                    />
                  </div>
                  <div className="mb-4">
                    <label htmlFor="description" className="label">Description</label>
                    <textarea
                      id="description"
                      name="description"
                      value={eduForm.description || ""}
                      onChange={handleEduChange}
                      rows={3}
                      className="input textarea"
                      placeholder="Relevant coursework, thesis, projects..."
                    />
                  </div>
                  <div className="flex gap-3">
                    <button type="submit" disabled={eduLoading} className="btn btn-primary flex-1">
                      {eduLoading ? "Saving..." : (editingEduId ? "Update" : "Add")} Education
                    </button>
                    {editingEduId && (
                      <button type="button" onClick={cancelEduEdit} className="btn btn-secondary flex-1">
                        Cancel
                      </button>
                    )}
                  </div>
                </form>
              )}

              <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                {educations.length === 0 && !editingEduId && (
                  <div className="empty-state">
                    <p className="empty-state-title">No education entries yet</p>
                    <p>Click &quot;Add Education&quot; to get started.</p>
                  </div>
                )}
                {educations.map((edu) => (
                  <article key={edu.id} className="card-body flex items-center justify-between gap-4" style={{ border: "none" }}>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <h3 className="font-semibold" style={{ color: "var(--text-primary)" }}>{edu.degree}</h3>
                        <span className="text-sm" style={{ color: "var(--text-muted)" }}>in</span>
                        <span className="text-sm font-medium" style={{ color: "var(--text-secondary)" }}>{edu.field_of_study || ""}</span>
                      </div>
                      <p className="text-lg font-medium mb-1" style={{ color: "var(--text-primary)" }}>{edu.institution}</p>
                      <div className="flex flex-wrap items-center gap-3 text-sm" style={{ color: "var(--text-muted)" }}>
                        {edu.start_date && <span>{formatDate(edu.start_date)}</span>}
                        {edu.start_date && edu.end_date && <span>—</span>}
                        {edu.end_date && <span>{formatDate(edu.end_date)}</span>}
                        {!edu.end_date && <span className="badge badge-green">Current</span>}
                        {edu.gpa && <span>GPA: {edu.gpa}</span>}
                        {edu.honors && <span className="badge badge-yellow">{edu.honors}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => startEduEdit(edu)}
                        className="btn btn-secondary text-sm"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => handleEduDelete(edu.id)}
                        className="btn btn-danger text-sm"
                      >
                        Delete
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div role="tabpanel" id="panel-certifications" aria-labelledby="tab-certifications" hidden={activeTab !== "certifications"}>
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="card-title">Certifications</h2>
              <button
                onClick={() => {
                  setEditingCertId("new");
                  setCertForm({
                    name: "",
                    issuer: "",
                    credential_id: "",
                    credential_url: "",
                    issued_date: "",
                    expires_date: "",
                    skills: "",
                  });
                }}
                className="btn btn-primary"
              >
                + Add Certification
              </button>
            </div>
            <div className="card-body">
              {(editingCertId !== null || certifications.length === 0) && (
                <form onSubmit={handleCertSave} className="mb-6 p-4 border rounded-lg" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-secondary)" }}>
                  <h3 className="mb-4" style={{ color: "var(--text-primary)" }}>
                    {editingCertId ? "Edit Certification" : "Add Certification"}
                  </h3>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="cert_name" className="label">Name *</label>
                      <input
                        id="cert_name"
                        name="name"
                        type="text"
                        value={certForm.name || ""}
                        onChange={handleCertChange}
                        required
                        className="input"
                        placeholder="AWS Certified Solutions Architect"
                      />
                    </div>
                    <div>
                      <label htmlFor="cert_issuer" className="label">Issuer *</label>
                      <input
                        id="cert_issuer"
                        name="issuer"
                        type="text"
                        value={certForm.issuer || ""}
                        onChange={handleCertChange}
                        required
                        className="input"
                        placeholder="Amazon Web Services"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="credential_id" className="label">Credential ID</label>
                      <input
                        id="credential_id"
                        name="credential_id"
                        type="text"
                        value={certForm.credential_id || ""}
                        onChange={handleCertChange}
                        className="input"
                        placeholder="ABC123XYZ"
                      />
                    </div>
                    <div>
                      <label htmlFor="credential_url" className="label">Credential URL</label>
                      <input
                        id="credential_url"
                        name="credential_url"
                        type="url"
                        value={certForm.credential_url || ""}
                        onChange={handleCertChange}
                        className="input"
                        placeholder="https://aws.amazon.com/verification"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <label htmlFor="issued_date" className="label">Issued Date</label>
                      <input
                        id="issued_date"
                        name="issued_date"
                        type="date"
                        value={certForm.issued_date || ""}
                        onChange={handleCertChange}
                        className="input"
                      />
                    </div>
                    <div>
                      <label htmlFor="expires_date" className="label">Expires Date</label>
                      <input
                        id="expires_date"
                        name="expires_date"
                        type="date"
                        value={certForm.expires_date || ""}
                        onChange={handleCertChange}
                        className="input"
                      />
                    </div>
                  </div>
                  <div className="mb-4">
                    <label htmlFor="skills" className="label">Skills (comma-separated)</label>
                    <input
                      id="skills"
                      name="skills"
                      type="text"
                      value={Array.isArray(certForm.skills) ? certForm.skills.join(", ") : certForm.skills || ""}
                      onChange={(e) => handleCertSkillsChange(e.target.value)}
                      className="input"
                      placeholder="AWS, Cloud Architecture, Distributed Systems"
                    />
                  </div>
                  <div className="flex gap-3">
                    <button type="submit" disabled={certLoading} className="btn btn-primary flex-1">
                      {certLoading ? "Saving..." : (editingCertId ? "Update" : "Add")} Certification
                    </button>
                    {editingCertId && (
                      <button type="button" onClick={cancelCertEdit} className="btn btn-secondary flex-1">
                        Cancel
                      </button>
                    )}
                  </div>
                </form>
              )}

              <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                {certifications.length === 0 && !editingCertId && (
                  <div className="empty-state">
                    <p className="empty-state-title">No certifications yet</p>
                    <p>Click &quot;Add Certification&quot; to get started.</p>
                  </div>
                )}
                {certifications.map((cert) => (
                  <article key={cert.id} className="card-body flex items-center justify-between gap-4" style={{ border: "none" }}>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <h3 className="font-semibold" style={{ color: "var(--text-primary)" }}>{cert.name}</h3>
                        <span className="badge badge-blue">{cert.issuer}</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-3 text-sm" style={{ color: "var(--text-muted)" }}>
                        {cert.credential_id && <span>ID: {cert.credential_id}</span>}
                        {cert.issued_date && <span>Issued: {formatDate(cert.issued_date)}</span>}
                        {cert.expires_date && <span>Expires: {formatDate(cert.expires_date)}</span>}
                      </div>
                      {cert.skills.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2">
                          {cert.skills.map((skill, i) => (
                            <span key={i} className="badge badge-yellow">{skill}</span>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => startCertEdit(cert)}
                        className="btn btn-secondary text-sm"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => handleCertDelete(cert.id)}
                        className="btn btn-danger text-sm"
                      >
                        Delete
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div role="tabpanel" id="panel-files" aria-labelledby="tab-files" hidden={activeTab !== "files"}>
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="card-title">Files</h2>
            </div>
            <div className="card-body">
              <form onSubmit={handleFileUpload} className="mb-6 p-4 border rounded-lg" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-secondary)" }}>
                <h3 className="mb-4" style={{ color: "var(--text-primary)" }}>Upload File</h3>
                <div className="grid grid-cols-2 gap-4 mb-4">
                  <div>
                    <label className="label">File Type</label>
                    <select
                      name="kind"
                      value={selectedFileKind}
                      onChange={(e) => setSelectedFileKind(e.target.value as FileKind)}
                      className="input"
                    >
                      {Object.entries(FILE_KIND_LABELS).map(([value, label]) => (
                        <option key={value} value={value}>{label}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="label">Choose File</label>
                    <input
                      type="file"
                      accept=".pdf,.docx,.txt,.md,.png,.jpg,.jpeg"
                      onChange={handleFileChange}
                      className="input"
                      disabled={fileUploading}
                    />
                  </div>
                </div>
                {selectedFile && (
                  <p className="mb-4 text-sm" style={{ color: "var(--text-secondary)" }}>
                    Selected: {selectedFile.name} ({formatBytes(selectedFile.size)})
                  </p>
                )}
                <div className="flex gap-3">
                  <button type="submit" disabled={fileUploading || !selectedFile} className="btn btn-primary flex-1">
                    {fileUploading ? "Uploading..." : "Upload File"}
                  </button>
                </div>
              </form>

              <div className="divide-y" style={{ borderColor: "var(--border-subtle)" }}>
                {files.length === 0 && (
                  <div className="empty-state">
                    <p className="empty-state-title">No files uploaded</p>
                    <p>Upload degree certificates, transcripts, resumes, or portfolio pieces.</p>
                  </div>
                )}
                {files.map((file) => (
                  <article key={file.id} className="card-body flex items-center justify-between gap-4" style={{ border: "none" }}>
                    <div className="flex items-center gap-4 flex-1 min-w-0">
                      <div className="w-10 h-10 flex items-center justify-center rounded" style={{ backgroundColor: "rgba(212, 168, 67, 0.15)" }}>
                        <svg className="w-5 h-5" style={{ color: "var(--accent-gold)" }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                        </svg>
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <h3 className="font-medium truncate" style={{ color: "var(--text-primary)" }}>{file.filename}</h3>
                          <span className="badge badge-blue capitalize">{FILE_KIND_LABELS[file.kind as FileKind] || file.kind}</span>
                        </div>
                        <div className="flex items-center gap-3 text-sm" style={{ color: "var(--text-muted)" }}>
                          <span>{formatBytes(file.size_bytes)}</span>
                          <span>{formatDate(file.created_at)}</span>
                          {file.ocr_text && <span className="badge badge-green">OCR done</span>}
                          {file.parsed_data && <span className="badge badge-yellow">Parsed</span>}
                        </div>
                      </div>
                    </div>
                    <button
                      onClick={() => handleFileDelete(file.id)}
                      className="btn btn-danger text-sm"
                    >
                      Delete
                    </button>
                  </article>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div role="tabpanel" id="panel-targeting" aria-labelledby="tab-targeting" hidden={activeTab !== "targeting"}>
          <form onSubmit={handleProfileSave} className="card space-y-5">
            <div className="card-header">
              <h2 className="card-title">Job Targeting Preferences</h2>
              <p className="text-sm mt-1" style={{ color: "var(--text-muted)" }}>
                These preferences help tailor resume bullets and job search results.
              </p>
            </div>
            <div className="card-body space-y-5">
              <div>
                <label htmlFor="target_role" className="label">Target Role</label>
                <input
                  id="target_role"
                  name="target_role"
                  type="text"
                  value={profile.target_role || ""}
                  onChange={handleProfileChange}
                  placeholder="Senior Software Engineer"
                  className="input"
                />
              </div>
              <div>
                <label htmlFor="target_industries" className="label">Target Industries (comma-separated)</label>
                <input
                  id="target_industries"
                  name="target_industries"
                  type="text"
                  value={profile.target_industries.join(", ")}
                  onChange={(e) => handleProfileArrayChange("target_industries", e.target.value.split(",").map(s => s.trim()).filter(Boolean))}
                  placeholder="Technology, Finance, Healthcare"
                  className="input"
                />
              </div>
              <div>
                <label htmlFor="target_locations" className="label">Target Locations (comma-separated)</label>
                <input
                  id="target_locations"
                  name="target_locations"
                  type="text"
                  value={profile.target_locations.join(", ")}
                  onChange={(e) => handleProfileArrayChange("target_locations", e.target.value.split(",").map(s => s.trim()).filter(Boolean))}
                  placeholder="San Francisco, New York, Remote"
                  className="input"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="salary_min" className="label">Minimum Salary (USD/year)</label>
                  <input
                    id="salary_min"
                    name="salary_min"
                    type="number"
                    value={profile.salary_min || ""}
                    onChange={handleProfileChange}
                    min="0"
                    className="input"
                    placeholder="150000"
                  />
                </div>
                <div>
                  <label htmlFor="salary_max" className="label">Maximum Salary (USD/year)</label>
                  <input
                    id="salary_max"
                    name="salary_max"
                    type="number"
                    value={profile.salary_max || ""}
                    onChange={handleProfileChange}
                    min="0"
                    className="input"
                    placeholder="250000"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label htmlFor="timezone" className="label">Timezone</label>
                  <select
                    id="timezone"
                    name="timezone"
                    value={profile.timezone}
                    onChange={handleProfileChange}
                    className="input"
                  >
                    <option value="UTC">UTC</option>
                    <option value="America/Los_Angeles">Pacific Time</option>
                    <option value="America/Denver">Mountain Time</option>
                    <option value="America/Chicago">Central Time</option>
                    <option value="America/New_York">Eastern Time</option>
                    <option value="Europe/London">London</option>
                    <option value="Europe/Paris">Paris</option>
                    <option value="Asia/Tokyo">Tokyo</option>
                    <option value="Australia/Sydney">Sydney</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="locale" className="label">Locale</label>
                  <select
                    id="locale"
                    name="locale"
                    value={profile.locale}
                    onChange={handleProfileChange}
                    className="input"
                  >
                    <option value="en-US">English (US)</option>
                    <option value="en-GB">English (UK)</option>
                    <option value="es-ES">Spanish</option>
                    <option value="fr-FR">French</option>
                    <option value="de-DE">German</option>
                    <option value="zh-CN">Chinese (Simplified)</option>
                    <option value="ja-JP">Japanese</option>
                  </select>
                </div>
              </div>

              {error && <div className="alert alert-error"><strong>Error:</strong> {error}</div>}
              {success && <div className="alert alert-success">{success}</div>}

              <div className="flex gap-3 pt-4 border-t" style={{ borderColor: "var(--border-subtle)" }}>
                <button type="submit" disabled={loading} className="btn btn-primary flex-1 py-3">
                  {loading ? "Saving..." : "Save Targeting Preferences"}
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
