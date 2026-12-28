/** Current client accepts either version, while pinning money to the submitted cents. */
export function acceptsReceipt(
  status: number,
  data: Record<string, unknown>,
  submitted = 2500,
) {
  if (status === 409)
    return data.error === "INSUFFICIENT" || data.error === "LIMIT";
  return (
    status === 200 &&
    data.amount === submitted &&
    data.unit === "cent" &&
    (data.state === "settled" || data.state === "posted") &&
    (data.reference === undefined || typeof data.reference === "string")
  );
}
