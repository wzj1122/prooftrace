type QueryValue = string | number | undefined | null;
const withQuery = (route: string, params: Record<string, QueryValue>): string => {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  return `${route}${query.size ? `?${query.toString()}` : ""}`;
};

export const workspaceUrl = (params: { project: string; view?: string; paper?: string; page?: number; evidence?: string; modal?: string }) => withQuery("/workspace.html", params);
export const reviewUrl = (params: { project: string; session?: string; issue?: string }) => withQuery("/review.html", params);
export const deliveryUrl = (params: { project: string }) => withQuery("/delivery.html", params);
