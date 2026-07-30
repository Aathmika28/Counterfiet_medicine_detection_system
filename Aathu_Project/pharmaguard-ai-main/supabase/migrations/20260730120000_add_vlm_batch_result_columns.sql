-- Ollama VLM extraction + batch-registry cross-check results, stored
-- alongside the other per-stage JSONB columns on verification_history.
ALTER TABLE public.verification_history
  ADD COLUMN IF NOT EXISTS vlm_result JSONB,
  ADD COLUMN IF NOT EXISTS batch_result JSONB;
