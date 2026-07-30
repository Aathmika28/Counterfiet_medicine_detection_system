/**
 * Demo pipeline — activates ONLY when the FastAPI backend is unreachable
 * AND `VITE_ENABLE_DEMO_MODE` is not "false".
 *
 * Rules (enforced by callers):
 *   1. Every payload is stamped { demo: true }.
 *   2. verification_history writes are skipped when demo === true.
 *   3. The UI shows a persistent "Demo Mode" banner while active.
 *   4. As soon as the backend comes back online, real calls resume.
 */

export type DemoVerificationResult = {
  demo: true;
  verification_id: string;
  decision: "genuine" | "suspicious" | "counterfeit" | "inconclusive";
  risk_score: number;
  ocr_text: string;
  qr_result: { format: string; value: string; verified: boolean };
  explanation: { summary: string; reasons: string[] };
  pipeline_stage: string;
  pdf_url: null;
};

export const DEMO_MODE_ENABLED: boolean =
  ((import.meta.env.VITE_ENABLE_DEMO_MODE as string | undefined) ?? "true")
    .toLowerCase() !== "false";

/**
 * Simulate the full pipeline with realistic timing so the UI's per-stage
 * indicators animate the same way they would with the real backend.
 */
export async function runDemoPipeline(): Promise<DemoVerificationResult> {
  // Simulate ~5 s of end-to-end work spread across the 11 stages.
  await new Promise((r) => setTimeout(r, 4800));

  return {
    demo: true,
    verification_id: `demo-${Date.now()}`,
    decision: "inconclusive",
    risk_score: 0.42,
    ocr_text:
      "PARACETAMOL 500 mg\nBatch: DEMO-0001\nMfg: 01/2026  Exp: 01/2028\n(demo response — no AI inference was run)",
    qr_result: { format: "demo", value: "demo-batch-0001", verified: false },
    explanation: {
      summary:
        "Demo Mode is active. This is a canned response used because the AI backend is offline.",
      reasons: [
        "The FastAPI backend at VITE_API_BASE_URL did not respond.",
        "No trained model was consulted; do not treat this as a real verification.",
        "Start the backend (see backend/README.md) to run the real pipeline.",
      ],
    },
    pipeline_stage: "explain",
    pdf_url: null,
  };
}
