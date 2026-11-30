export const queryKeys = {
  projects: {
    all: ["projects"] as const,
    list: (filters?: Record<string, unknown>) => [...queryKeys.projects.all, "list", filters ?? {}] as const,
    detail: (projectId: string) => [...queryKeys.projects.all, "detail", projectId] as const,
  },
  papers: {
    all: ["papers"] as const,
    list: (projectId: string) => [...queryKeys.papers.all, "list", projectId] as const,
    detail: (paperId: string) => [...queryKeys.papers.all, "detail", paperId] as const,
  },
  matrices: {
    all: ["matrices"] as const,
    detail: (matrixId: string) => [...queryKeys.matrices.all, "detail", matrixId] as const,
  },
  reviews: {
    all: ["reviews"] as const,
    session: (sessionId: string) => [...queryKeys.reviews.all, "session", sessionId] as const,
    snapshot: (sessionId: string) => [...queryKeys.reviews.all, "snapshot", sessionId] as const,
    issues: (sessionId: string) => [...queryKeys.reviews.all, "issues", sessionId] as const,
    issue: (issueId: string) => [...queryKeys.reviews.all, "issue", issueId] as const,
    comments: (issueId: string) => [...queryKeys.reviews.all, "comments", issueId] as const,
  },
  tasks: { all: ["tasks"] as const, project: (projectId: string) => [...queryKeys.tasks.all, "project", projectId] as const },
  reports: { all: ["reports"] as const, project: (projectId: string) => [...queryKeys.reports.all, "project", projectId] as const, detail: (reportId: string) => [...queryKeys.reports.all, "detail", reportId] as const },
} as const;
