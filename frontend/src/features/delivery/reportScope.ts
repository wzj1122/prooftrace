export function reportScope(claimId?: string): { claim_id?: string } {
  return claimId ? { claim_id: claimId } : {};
}
