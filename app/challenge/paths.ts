export const paths14 = [
  ["case-review", "Five-minute review"],
  ["proof-lab", "Remove evidence"],
  ["parcel", "Parcel pricing"],
  ["race", "Race the refunds"],
  ["model-test", "Fix an AI test"],
  ["second-opinion", "Second opinion"],
  ["model-study", "Confidence study"],
] as const;

export const workshopTerms: Record<(typeof paths14)[number][0], string> = {
  "case-review": "five minute challenge 5 minute review engineering report",
  "proof-lab": "proof failure report minimum support",
  parcel: "shipping Java parcel price delivery",
  race: "refunds PostgreSQL deadlock rollback transaction",
  "model-test": "repair test assertion billing",
  "second-opinion": "AI advice influence receipts",
  "model-study": "AI calibration Qwen confidence",
};
